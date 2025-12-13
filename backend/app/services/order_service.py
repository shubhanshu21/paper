from app import db
from app.models import Order, Portfolio, Holding, StockMaster, Transaction, OrderHistory, Position, PositionTrade
from app.services.portfolio_service import PortfolioService
from app.utils.calculations import get_order_cost_breakdown, calculate_net_amount
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import desc
from datetime import datetime, date, timedelta
import random
import json
import csv
from io import StringIO
import uuid

class OrderService:
    DEFAULT_PAGE_SIZE = 20

    def __init__(self):
        self.portfolio_service = PortfolioService()

    def place_order(self, user_id, order_data):
        try:
            self.validate_order_data(order_data)

            symbol = order_data['symbol']
            quantity = order_data['quantity']
            price = order_data.get('price')
            order_type = (order_data.get('order_type') or 'MARKET').upper()
            order_mode = (order_data.get('order_mode') or 'BUY').upper()

            if order_type == 'MARKET' and (price is None or float(price) <= 0):
                price = self._resolve_market_price(symbol)
                if price is None or price <= 0:
                    raise ValueError('Live price unavailable for market order')

            order_value = self.calculate_order_value(quantity, price)

            if order_mode == 'BUY':
                self.portfolio_service.validate_sufficient_funds(user_id, order_value)
            elif order_mode == 'SELL':
                self.portfolio_service.validate_sufficient_quantity(user_id, symbol, quantity)

            # Extract option details if present
            strike_price = order_data.get('strike_price')
            option_type = order_data.get('option_type')
            expiry_date = order_data.get('expiry_date')
            
            # Format expiry date object if string
            # Handle multiple formats: 'YYYY-MM-DD' (standard) and 'DD-MMM-YYYY' (frontend)
            if expiry_date and isinstance(expiry_date, str):
                try:
                    # Try ISO format first: 2025-12-16
                    expiry_date = datetime.strptime(expiry_date, '%Y-%m-%d').date()
                except ValueError:
                    try:
                        # Try Frontend format: 16-Dec-2025
                        expiry_date = datetime.strptime(expiry_date, '%d-%b-%Y').date()
                    except ValueError:
                        print(f"Error parsing expiry date: {expiry_date}")
                        # Keep as string or set to None if strictly required, but let's try to proceed
                        pass

            new_order = Order(
                user_id=user_id,
                symbol=symbol,
                quantity=quantity,
                price=price,
                order_type=order_type,
                order_mode=order_mode,
                placed_at=datetime.utcnow(),
                status='NEW',
                # Add Option Fields
                strike_price=strike_price,
                option_type=option_type,
                expiry_date=expiry_date
            )
            db.session.add(new_order)
            db.session.commit()

            # **PAPER TRADING FIX**: Execute ALL orders immediately (MARKET and LIMIT)
            # This ensures positions are created for every order
            print(f"[ORDER SERVICE] Executing order {new_order.id} - Type: {order_type}, Symbol: {symbol}, Qty: {quantity}")
            self.execute_order(new_order.id)
            
            return self.get_order_with_charges(user_id, new_order.id)

        except ValueError as e:
            db.session.rollback()
            raise e
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    def execute_order(self, order_id):
        try:
            order = Order.query.options(
                db.joinedload(Order.user)
            ).get(order_id)
            if not order:
                raise ValueError(f"Order with ID {order_id} not found.")

            if order.status not in ['NEW', 'PENDING']:
                raise ValueError(f"Order {order_id} is already {order.status}.")

            # Validate Price before execution
            if float(order.price or 0) <= 0:
                print(f"[ORDER EXEC] Order {order.id} has invalid price {order.price}. Attempting to resolve...")
                resolved_price = self._resolve_market_price(order.symbol)
                if resolved_price and resolved_price > 0:
                    order.price = resolved_price
                    print(f"[ORDER EXEC] Resolved price to {order.price}")
                else:
                    msg = f"Cannot execute order {order.id}: Price is 0 and live price unavailable."
                    print(f"[ORDER EXEC] {msg}")
                    order.status = 'FAILED'
                    order.reject_reason = msg
                    db.session.commit()
                    return order

            # Determine types
            is_option = bool(order.strike_price and order.option_type)
            # Ensure instrument_type/product_type are set on the order object for persistence if missing
            if is_option and not getattr(order, 'instrument_type', None):
                order.instrument_type = 'OPTIONS'
            
            instrument_type = 'OPTIONS' if is_option else getattr(order, 'instrument_type', 'EQUITY')
            product_type = getattr(order, 'product_type', 'DELIVERY')
            
            # Execute buy/sell in portfolio
            if order.order_mode == 'BUY':
                success, msg = self.portfolio_service.execute_buy(
                    order.user_id, 
                    order.symbol, 
                    order.quantity, 
                    order.price,
                    product_type=product_type,
                    instrument_type=instrument_type
                )
            elif order.order_mode == 'SELL':
                success, msg = self.portfolio_service.execute_sell(
                    order.user_id, 
                    order.symbol, 
                    order.quantity, 
                    order.price,
                    product_type=product_type,
                    instrument_type=instrument_type
                )
            else:
                success, msg = False, "Invalid order mode."

            if not success:
                print(f"[ORDER EXEC] Portfolio execution failed: {msg}")
                order.status = 'FAILED'
                order.reject_reason = msg
                db.session.commit()
                return order

            # Update order status
            order.status = 'EXECUTED'
            order.executed_at = datetime.utcnow()
            order.executed_price = order.price
            order.executed_quantity = order.quantity
            
            db.session.flush()  # Flush to get order ID for position trade
            
            # ===== CRITICAL: CREATE/UPDATE POSITION =====
            # This ensures every executed order creates a position entry
            try:
                portfolio = self.portfolio_service.get_portfolio(order.user_id)
                if not portfolio:
                    print(f"WARNING: No portfolio found for user {order.user_id}")
                    db.session.commit()
                    return order
                
                # For options, use strike + option_type to create separate positions
                # For equities, use symbol only
                strike = getattr(order, 'strike_price', None)
                opt_type = getattr(order, 'option_type', None)
                
                # Build position lookup query
                position_query = Position.query.filter_by(
                    user_id=order.user_id,
                    portfolio_id=portfolio.id,
                    symbol=order.symbol
                )
                
                # For options, also match strike and option type
                if strike is not None and opt_type:
                    position_query = position_query.filter_by(
                        strike_price=float(strike),
                        option_type=opt_type
                    )
                    print(f"[ORDER EXEC] Looking for OPTION position: {order.symbol} {strike} {opt_type}")
                else:
                    # For equities, ensure no strike/option_type set
                    position_query = position_query.filter(
                        Position.strike_price.is_(None),
                        Position.option_type.is_(None)
                    )
                    print(f"[ORDER EXEC] Looking for EQUITY position: {order.symbol}")
                
                position = position_query.first()
                
                side = 'BUY' if order.order_mode == 'BUY' else 'SELL'
                
                if not position:
                    # Create display symbol for position
                    if strike and opt_type:
                        # Format: "NIFTY 26 MAR 25000 CE"
                        expiry = getattr(order, 'expiry_date', None)
                        if expiry:
                            if isinstance(expiry, str):
                                try:
                                    expiry = datetime.strptime(expiry, '%Y-%m-%d').date()
                                except:
                                    pass
                            
                            day = f"{expiry.day:02d}" if hasattr(expiry, 'day') else ""
                            month = expiry.strftime('%b').upper()[:3] if hasattr(expiry, 'strftime') else ""
                            strike_v = float(strike)
                            strike_str = str(int(strike_v)) if strike_v.is_integer() else str(strike_v).replace('.', '')
                            
                            display_symbol = f"{order.symbol} {day} {month} {strike_str} {opt_type}"
                        else:
                            display_symbol = f"{order.symbol} {strike} {opt_type}"
                            
                        contract_sym = getattr(order, 'contract_symbol', display_symbol)
                    else:
                        display_symbol = order.symbol
                        contract_sym = order.symbol
                    
                    # Create new position
                    position = Position(
                        id=str(uuid.uuid4()),
                        user_id=order.user_id,
                        portfolio_id=portfolio.id,
                        symbol=order.symbol,
                        exchange=getattr(order, 'exchange', 'NSE'),
                        product_type='OPTIONS' if (strike and opt_type) else getattr(order, 'product_type', 'INTRADAY'),
                        position_type=('LONG' if side == 'BUY' else 'SHORT'),
                        opened_at=datetime.utcnow(),
                        buy_quantity=0,
                        sell_quantity=0,
                        average_buy_price=0,
                        average_sell_price=0,
                        quantity=0,
                        strike_price=float(strike) if strike else None,
                        option_type=opt_type if opt_type else None,
                        expiry_date=getattr(order, 'expiry_date', None),
                        contract_symbol=contract_sym or display_symbol,
                    )
                    db.session.add(position)
                    db.session.flush()  # Get position ID
                    print(f"Created new position {position.id} for {display_symbol}")
                
                # Add trade to position
                pre_net_qty = position.get_net_quantity()
                position.add_trade(int(order.quantity or 0), float(order.price or 0), side)
                
                # Update live P&L with current price
                position.update_live_pnl(float(order.price or 0))
                position.last_trade_price = float(order.price or 0)
                
                # Determine if this is a square-off trade
                is_square_off = (pre_net_qty > 0 and side == 'SELL') or (pre_net_qty < 0 and side == 'BUY')
                
                # Create position trade record
                trade = PositionTrade(
                    id=str(uuid.uuid4()),
                    position_id=position.id,
                    user_id=order.user_id,
                    order_id=order.id,
                    symbol=order.symbol,
                    side=side,
                    quantity=int(order.quantity or 0),
                    price=float(order.price or 0),
                    trade_value=float(order.quantity or 0) * float(order.price or 0),
                    timestamp=datetime.utcnow(),
                    is_square_off=bool(is_square_off),
                )
                db.session.add(trade)
                
                print(f"Added trade to position: {side} {order.quantity} @ {order.price}")
                print(f"Position net qty: {position.get_net_quantity()}, P&L: {position.total_pnl}")
                
            except Exception as e:
                print(f"ERROR creating position for order {order_id}: {str(e)}")
                import traceback
                traceback.print_exc()
                # Don't fail the order execution, but log the error
            
            db.session.commit()
            
            # Emit websocket event
            try:
                from app.services.websocket_service import socketio
                payload = self._order_to_dict(order)
                if payload.get('executedPrice') is None:
                    payload['executedPrice'] = float(order.price or 0)
                if payload.get('executionPrice') is None:
                    payload['executionPrice'] = float(order.price or 0)
                socketio.emit('order_executed', {'order': payload}, room=str(order.user_id))
            except Exception as e:
                print(f"Websocket emit failed: {e}")
            
            return order
            
        except ValueError as e:
            db.session.rollback()
            raise e
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    def get_user_orders(self, user_id, page=1, limit=None, status=None):
        if limit is None:
            limit = OrderService.DEFAULT_PAGE_SIZE
        query = Order.query.filter_by(user_id=user_id).options(
            db.load_only(Order.id, Order.symbol, Order.quantity, Order.price, 
                        Order.status, Order.placed_at, Order.executed_at)
        )
        if status:
            query = query.filter_by(status=status)
        query = query.order_by(desc(Order.placed_at))
        total = query.count()
        items = query.limit(limit).offset((page - 1) * limit).all()
        return items, total, page, limit

    def cancel_order(self, order_id, user_id):
        try:
            order = Order.query.filter_by(id=order_id, user_id=user_id).first()
            if not order:
                raise ValueError(f"Order with ID {order_id} not found for user {user_id}.")

            if order.status not in ['NEW', 'PENDING']:
                raise ValueError(f"Order {order_id} cannot be cancelled as it is {order.status}.")

            order.status = 'CANCELLED'
            db.session.commit()
            return order
        except ValueError as e:
            db.session.rollback()
            raise e
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    def modify_order(self, user_id, order_id, modification_data):
        try:
            order = Order.query.filter_by(id=order_id, user_id=user_id).first()
            if not order:
                raise ValueError(f"Order with ID {order_id} not found for user {user_id}.")

            if order.status != 'PENDING':
                raise ValueError(f"Order {order_id} cannot be modified as it is {order.status}. Only PENDING orders can be modified.")
            
            if order.order_type != 'LIMIT':
                raise ValueError(f"Order {order_id} cannot be modified as it is a {order.order_type} order. Only LIMIT orders can be modified.")

            # Prevent modification of symbol and order_type
            if 'symbol' in modification_data and modification_data['symbol'] != order.symbol:
                raise ValueError("Cannot modify order symbol.")
            if 'order_type' in modification_data and modification_data['order_type'] != order.order_type:
                raise ValueError("Cannot modify order type.")

            # Store original values for logging
            original_quantity = order.quantity
            original_limit_price = order.price
            original_validity = getattr(order, 'validity', None)

            # Update quantity
            if 'quantity' in modification_data:
                new_quantity = modification_data['quantity']
                if not isinstance(new_quantity, int) or new_quantity <= 0:
                    raise ValueError("New quantity must be a positive integer.")
                
                # Validate sufficient funds/holdings for new quantity
                if order.order_mode == 'BUY':
                    new_order_value = self.calculate_order_value(new_quantity, order.price)
                    self.portfolio_service.validate_sufficient_funds(user_id, new_order_value)
                elif order.order_mode == 'SELL':
                    self.portfolio_service.validate_sufficient_quantity(user_id, order.symbol, new_quantity)
                
                order.quantity = new_quantity

            # Update limit_price
            if 'limit_price' in modification_data:
                new_limit_price = modification_data['limit_price']
                if not isinstance(new_limit_price, (int, float)) or new_limit_price <= 0:
                    raise ValueError("New limit price must be a positive number.")
                order.price = new_limit_price

            # Validity is not persisted in the Order model; ignore if provided

            order.updated_at = datetime.utcnow()
            db.session.commit()

            # Log modification in OrderHistory
            OrderHistory.add_entry(order_id, user_id, "MODIFIED", 
                                   f"Quantity: {original_quantity}->{order.quantity}, "
                                   f"Limit Price: {original_limit_price}->{order.price}, "
                                   f"Validity: {original_validity}->{getattr(order, 'validity', None)}")

            return self.get_order_with_charges(user_id, order.id)

        except ValueError as e:
            db.session.rollback()
            raise e
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    @staticmethod
    def check_limit_orders():
        try:
            pending_limit_orders = Order.query.filter_by(order_type='LIMIT', status='PENDING').all()
            try:
                from app.services.nse_service import NseService
                svc = NseService()
            except Exception:
                svc = None
            for order in pending_limit_orders:
                cp = None
                if svc:
                    try:
                        q = svc.get_quote(order.symbol) or {}
                        v = q.get('lastPrice') or q.get('value')
                        cp = float(v) if v is not None else None
                    except Exception:
                        cp = None
                if cp is None or cp <= 0:
                    continue
                if order.order_mode == 'BUY' and cp <= float(order.price or 0):
                    OrderService().execute_order(order.id)
                elif order.order_mode == 'SELL' and cp >= float(order.price or 0):
                    OrderService().execute_order(order.id)
            db.session.commit()
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    def _get_simulated_current_prices(self, symbols):
        prices = {}
        for symbol in symbols:
            # Simulate price fluctuation around a base price
            base_price = 100.0 # This should ideally come from StockMaster or a real-time feed
            fluctuation = random.uniform(-5.0, 5.0)
            prices[symbol] = round(base_price + fluctuation, 2)
        return prices

    @staticmethod
    def expire_day_orders():
        try:
            # For simulation, let's assume market closes at 15:30 (3:30 PM)
            market_close_time = datetime.now().replace(hour=15, minute=30, second=0, microsecond=0)

            if datetime.now() > market_close_time:
                day_orders_to_expire = Order.query.filter(
                    Order.order_type == 'DAY',
                    Order.status.in_(['NEW', 'PENDING'])
                ).all()

                for order in day_orders_to_expire:
                    order.status = 'EXPIRED'
                db.session.commit()
        except SQLAlchemyError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

    def validate_order_data(self, order_data):
        required_fields = ['symbol', 'quantity', 'price', 'order_type', 'order_mode']
        for field in required_fields:
            if field not in order_data or not order_data[field]:
                # Allow price to be missing/zero for MARKET orders; resolve server-side
                if field == 'price':
                    t = (order_data.get('order_type') or 'MARKET').upper()
                    if t == 'MARKET':
                        continue
                raise ValueError(f"Missing or empty field: {field}")

        # Validate data types
        if not isinstance(order_data['symbol'], str):
            raise ValueError("symbol must be a string.")
        if not isinstance(order_data['quantity'], int) or order_data['quantity'] <= 0:
            raise ValueError("quantity must be a positive integer.")
        if not isinstance(order_data['price'], (int, float)):
            t = (order_data.get('order_type') or 'MARKET').upper()
            if t != 'MARKET':
                raise ValueError("price must be a positive number.")
        else:
            if float(order_data['price']) <= 0:
                t = (order_data.get('order_type') or 'MARKET').upper()
                if t != 'MARKET':
                    raise ValueError("price must be a positive number.")
        if order_data['order_type'] not in ['MARKET', 'LIMIT']:
            raise ValueError("order_type must be 'MARKET' or 'LIMIT'.")
        if order_data['order_mode'] not in ['BUY', 'SELL']:
            raise ValueError("order_mode must be 'BUY' or 'SELL'.")

        return True

    def _resolve_market_price(self, symbol):
        try:
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            price = None
            if svc:
                try:
                    q = svc.get_quote(symbol) or {}
                    # Try various keys from NSE output
                    v = q.get('lastPrice')
                    if v is None:
                        v = q.get('value')
                    price = float(v) if v is not None else None
                except Exception:
                    price = None
            return price if (price is not None and price > 0) else None
        except Exception:
            return None

    def calculate_order_value(self, qty, price):
        return qty * price

    def get_orders(self, user_id, status=None, limit=None, page=1):
        """Optimized order retrieval - fast query without count()"""
        if limit is None:
            limit = 100  # Reasonable default
        try:
            query = Order.query.filter_by(user_id=user_id)
            if status:
                query = query.filter_by(status=status)
            
            # ✅ OPTIMIZED: Single query, no count(), list comprehension
            orders = query.order_by(desc(Order.placed_at))\
                         .limit(limit)\
                         .offset((page - 1) * limit)\
                         .all()
            
            # Process in batch with list comprehension
            return [self._order_to_dict(order) for order in orders]
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")


    def get_order(self, user_id, order_id):
        try:
            order = Order.query.filter_by(id=order_id, user_id=user_id).options(
                db.joinedload(Order.user)
            ).first()
            if not order:
                return None
            return self.get_order_with_charges(user_id, order_id)
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")

    def get_order_with_charges(self, user_id, order_id):
        try:
            order = Order.query.filter_by(id=order_id, user_id=user_id).first()
            if not order:
                return None
            
            order_dict = self._order_to_dict(order)
            
            try:
                charges = get_order_cost_breakdown(
                    quantity=order.quantity,
                    price=order.price,
                    transaction_type=order.order_mode.lower(),
                    order_type=order.order_type.lower()
                )
                order_dict['charges_breakdown'] = charges
            except Exception:
                order_dict['charges_breakdown'] = None
            
            return order_dict
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")

    def _order_to_dict(self, order):
        # ✅ FORMAT OPTIONS LIKE BROKERS: NIFTY 26 MAR 25000 CE
        display_symbol = order.symbol
        is_option = hasattr(order, 'option_type') and order.option_type and hasattr(order, 'strike_price') and order.strike_price
        
        if is_option and hasattr(order, 'expiry_date') and order.expiry_date:
            # Format: "NIFTY 26 MAR 25000 CE"
            from datetime import datetime
            
            if isinstance(order.expiry_date, str):
                exp_date = datetime.strptime(order.expiry_date, '%Y-%m-%d').date()
            else:
                exp_date = order.expiry_date
            
            # Expiry: 26 MAR
            day = f"{exp_date.day:02d}"
            month = exp_date.strftime('%b').upper()[:3]
            
            # Strike: no decimals
            strike = float(order.strike_price)
            strike_str = str(int(strike)) if strike.is_integer() else str(strike).replace('.', '')
            
            # Combined: "NIFTY 26 MAR 25000 CE"
            display_symbol = f"{order.symbol} {day} {month} {strike_str} {order.option_type}"
        
        result = {
            'id': order.id, # Ensure id is present for frontend
            'order_id': order.id,
            'symbol': order.symbol,
            'display_symbol': display_symbol,  # ✅ Professional broker format
            'quantity': order.quantity,
            'order_type': order.order_type,
            'order_mode': order.order_mode,
            'order_side': order.order_mode, # Frontend uses order_side
            'price': order.price,
            'limit_price': getattr(order, 'limit_price', None),
            'status': order.status,
            'placed_at': order.placed_at.isoformat() if order.placed_at else None,
            'executed_at': order.executed_at.isoformat() if order.executed_at else None,
            'exchange': getattr(order, 'exchange', 'NSE'),
            'segment': 'NFO' if is_option else 'EQ',
            'instrument_type': 'OPTIONS' if is_option else 'EQUITY',
            'product_type': getattr(order, 'product_type', 'DELIVERY'),
            
            # Keep camelCase for legacy compatibility if needed
            'instrumentType': 'OPTIONS' if is_option else 'EQUITY',
            'productType': getattr(order, 'product_type', 'DELIVERY'),
        }
        
        # ✅ ADD OPTION FIELDS
        if is_option:
            result.update({
                'strike_price': float(order.strike_price) if order.strike_price else None,
                'option_type': order.option_type,
                'expiry_date': order.expiry_date.isoformat() if hasattr(order.expiry_date, 'isoformat') else str(order.expiry_date),
                'contract_symbol': getattr(order, 'contract_symbol', display_symbol),
            })
        
        return result

    def get_active_orders(self, user_id):
        try:
            active_statuses = ['NEW', 'PENDING', 'PARTIALLY_FILLED']
            orders = Order.query.filter_by(user_id=user_id).filter(
                Order.status.in_(active_statuses)
            ).order_by(desc(Order.placed_at)).all()
            
            result = []
            for order in orders:
                result.append(self._order_to_dict(order))
            return result
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")

    def validate_order(self, user_id, order_data):
        try:
            self.validate_order_data(order_data)
            
            symbol = order_data.get('symbol')
            quantity = order_data.get('quantity')
            price = order_data.get('price')
            transaction_type = order_data.get('order_mode', 'BUY').upper()
            
            order_value = self.calculate_order_value(quantity, price)
            
            if transaction_type == 'BUY':
                portfolio = Portfolio.query.filter_by(user_id=user_id).first()
                if not portfolio or portfolio.cash_balance < order_value:
                    return {
                        'valid': False,
                        'message': 'Insufficient funds',
                        'estimatedCost': order_value
                    }
            elif transaction_type == 'SELL':
                holding = Holding.query.filter_by(symbol=symbol).filter(
                    Holding.portfolio.has(user_id=user_id)
                ).first()
                if not holding or holding.quantity < quantity:
                    return {
                        'valid': False,
                        'message': 'Insufficient quantity',
                        'estimatedCost': order_value
                    }
            
            return {
                'valid': True,
                'message': 'Order is valid',
                'estimatedCost': order_value
            }
        except Exception as e:
            return {
                'valid': False,
                'message': str(e),
                'estimatedCost': 0
            }

    def get_trade_history(self, user_id, days=30):
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            trades = Order.query.filter_by(user_id=user_id).filter(
                Order.executed_at >= start_date,
                Order.status == 'EXECUTED'
            ).order_by(desc(Order.executed_at)).all()
            
            result = []
            for trade in trades:
                result.append({
                    'tradeId': trade.id,
                    'symbol': trade.symbol,
                    'quantity': trade.quantity,
                    'price': trade.price,
                    'side': trade.order_mode,
                    'executedAt': trade.executed_at.isoformat() if trade.executed_at else None,
                    'commission': 0.0
                })
            return result
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")

    def export_trade_history(self, user_id, format='json', days=30):
        try:
            trades = self.get_trade_history(user_id, days=days)
            
            if format.lower() == 'csv':
                output = StringIO()
                if trades:
                    writer = csv.DictWriter(output, fieldnames=trades[0].keys())
                    writer.writeheader()
                    writer.writerows(trades)
                return output.getvalue()
            else:
                return json.dumps(trades, indent=2)
        except Exception as e:
            raise ValueError(f"Export error: {str(e)}")

    def get_statistics(self, user_id):
        try:
            all_orders = Order.query.filter_by(user_id=user_id).all()
            executed_orders = [o for o in all_orders if o.status == 'EXECUTED']
            buy_orders = [o for o in all_orders if o.order_mode == 'BUY']
            sell_orders = [o for o in all_orders if o.order_mode == 'SELL']
            
            total_value = sum(o.quantity * o.price for o in all_orders)
            total_executed = sum(o.quantity * o.price for o in executed_orders)
            
            success_rate = (len(executed_orders) / len(all_orders) * 100) if all_orders else 0
            avg_order_size = total_value / len(all_orders) if all_orders else 0
            
            return {
                'totalOrders': len(all_orders),
                'totalValue': total_value,
                'averageOrderSize': avg_order_size,
                'successRate': success_rate,
                'buyOrders': len(buy_orders),
                'sellOrders': len(sell_orders)
            }
        except SQLAlchemyError as e:
            raise ValueError(f"Database error: {str(e)}")


order_service = OrderService()
