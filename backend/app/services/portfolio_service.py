from app import db
from app.models import User, Portfolio, Holding, StockMaster
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import and_

from app import db
from app.models import User, Portfolio, Holding, StockMaster
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime
import uuid

class PortfolioService:
    def get_portfolio(self, user_id, portfolio_id=None):
        if portfolio_id:
            return Portfolio.query.filter_by(user_id=user_id, id=portfolio_id).first()
        p = Portfolio.query.filter_by(user_id=user_id, portfolio_name='Main Portfolio').first()
        if p:
            return p
        try:
            u = User.query.get(user_id)
            sb = float(getattr(u, 'starting_balance', 100000.0) or 100000.0)
            p = Portfolio(
                id=str(uuid.uuid4()),
                user_id=user_id,
                portfolio_name='Main Portfolio',
                cash_balance=sb,
                total_invested=0.0,
                total_value=sb,
                total_pnl=0.0,
                today_pnl=0.0,
            )
            db.session.add(p)
            db.session.commit()
            return p
        except Exception:
            db.session.rollback()
            return None

    def get_summary(self, user_id, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return {
                'totalValue': 0.0,
                'totalCost': 0.0,
                'totalGainLoss': 0.0,
                'totalGainLossPercent': 0.0,
                'cash': 0.0,
                'holdingsCount': 0,
            }
        
        # 1. Cash Component
        cash = float(portfolio.cash_balance or 0.0)
        
        # 2. Holdings Component (Delivery Equity)
        holdings_val = sum(float(h.current_value or 0) for h in (portfolio.holdings or []))
        holdings_cost = sum(float(h.invested_value or 0) for h in (portfolio.holdings or []))
        
        # 3. Positions Component (F&O / Intraday)
        # We need to sum the market value of all open positions.
        # Long Pos Value = Qty * Price (Positive)
        # Short Pos Value = Qty * Price (Negative liability)
        # Net Qty has the sign.
        positions_val = 0.0
        positions_cost = 0.0 # This is harder to track for short positions (margin?)
        
        # Ensure we access positions (might need eager load or just access property)
        # Note: portfolio.positions is a relationship
        for pos in (portfolio.positions or []):
            if pos.get_net_quantity() != 0:
                # Use current price to determine liquidation value
                p_val = float(pos.get_net_quantity()) * float(pos.current_price or 0)
                positions_val += p_val
        
        # Total Account Value = Cash + Liquidation Value of Assets
        # (For shorts, p_val is negative, correctly reducing account value vs cash received)
        total_account_value = cash + holdings_val + positions_val
        
        # Total Cost? 
        # For P&L, best to compare against Starting Balance if available
        user = User.query.get(user_id)
        starting_balance = float(getattr(user, 'starting_balance', 0) or 0)
        
        # If starting balance is 0 or messed up, fallback to standard:
        if starting_balance <= 0 and portfolio.portfolio_name == 'Main Portfolio':
             # Maybe use total_invested logic if starting balance isn't tracked well?
             # But user explicitly shows Starting Balance card.
             pass

        total_pnl = total_account_value - starting_balance
        
        # Percent
        pnl_percent = (total_pnl / starting_balance * 100.0) if starting_balance > 0 else 0.0

        return {
            'totalValue': total_account_value,
            'totalCost': starting_balance, # Use Starting Balance as "Cost" for whole account view
            'totalGainLoss': total_pnl,
            'totalGainLossPercent': pnl_percent,
            'cash': cash,
            'holdingsCount': len(portfolio.holdings or []),
        }

    def update_portfolio_values(self, user_id, prices, portfolio_id=None):
        try:
            portfolio = self.get_portfolio(user_id, portfolio_id)
            if not portfolio:
                return False, "Portfolio not found"

            total_current_value = 0.0
            total_pnl = 0.0

            for holding in portfolio.holdings:
                current_price = prices.get(holding.symbol)
                if current_price is not None:
                    holding.current_price = current_price
                    holding.current_value = holding.quantity * current_price
                    holding.pnl = holding.current_value - (holding.quantity * holding.avg_buy_price)
                    total_current_value += holding.current_value
                    total_pnl += holding.pnl

            portfolio.total_value = total_current_value + portfolio.cash_balance
            portfolio.total_pnl = total_pnl
            portfolio.updated_at = datetime.utcnow()

            db.session.commit()
            return True, "Portfolio values updated successfully"
        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Database error: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"An unexpected error occurred: {str(e)}"

    def calculate_allocation(self, user_id, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio or not portfolio.holdings:
            return {"stock_allocation": [], "sector_allocation": []}

        total_portfolio_value = sum(h.current_value for h in portfolio.holdings) + portfolio.cash_balance
        if total_portfolio_value == 0:
            return {"stock_allocation": [], "sector_allocation": []}

        stock_allocation = []
        sector_allocation = {}

        for holding in portfolio.holdings:
            stock_percent = (holding.current_value / total_portfolio_value) * 100
            stock_allocation.append({
                "symbol": holding.symbol,
                "company_name": holding.company_name,
                "allocation_percent": round(stock_percent, 2)
            })

            if holding.sector:
                sector_allocation[holding.sector] = sector_allocation.get(holding.sector, 0) + holding.current_value

        final_sector_allocation = []
        for sector, value in sector_allocation.items():
            sector_percent = (value / total_portfolio_value) * 100
            final_sector_allocation.append({
                "sector": sector,
                "allocation_percent": round(sector_percent, 2)
            })

        return {
            "stock_allocation": sorted(stock_allocation, key=lambda x: x["allocation_percent"], reverse=True),
            "sector_allocation": sorted(final_sector_allocation, key=lambda x: x["allocation_percent"], reverse=True)
        }

    def validate_sufficient_funds(self, user_id, amount, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return False, "Portfolio not found"
        if portfolio.cash_balance >= amount:
            return True, "Sufficient funds available"
        else:
            return False, "Insufficient funds"


    def validate_sufficient_quantity(self, user_id, symbol, qty, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return False, "Portfolio not found"
        holding = next((h for h in portfolio.holdings if h.symbol == symbol), None)
        if not holding:
            return False, f"No holdings found for symbol {symbol}"
        if holding.quantity >= qty:
            return True, "Sufficient quantity available"
        else:
            return False, "Insufficient quantity"


    def execute_buy(self, user_id, symbol, qty, price, portfolio_id=None, product_type='DELIVERY', instrument_type='EQUITY'):
        try:
            portfolio = self.get_portfolio(user_id, portfolio_id)
            if not portfolio:
                return False, "Portfolio not found"

            total_cost = qty * price
            has_funds, msg = self.validate_sufficient_funds(user_id, total_cost, portfolio_id)
            if not has_funds:
                return False, msg

            # Deduct Cash
            portfolio.cash_balance -= total_cost
            
            # For Equity Delivery, we increase 'total_invested'. 
            # For Options/Intraday, it's debatable. Usually 'total_invested' tracks long-term holdings.
            # We'll add it for now to keep 'Total Value' approx correct if it includes Open Position value.
            # But typically Position P&L + Cash = Total Value. 
            if instrument_type == 'EQUITY' and product_type == 'DELIVERY':
                portfolio.total_invested += total_cost

            portfolio.updated_at = datetime.utcnow()

            # Record Transaction
            try:
                from app.models import Transaction
                transaction = Transaction(
                    user_id=user_id,
                    portfolio_id=portfolio.id,
                    transaction_date=datetime.utcnow(),
                    transaction_type='BUY',
                    symbol=symbol,
                    quantity=qty,
                    price=price,
                    total_value=total_cost,
                    commission=0.0
                )
                db.session.add(transaction)
            except Exception as e:
                print(f"Error creating transaction: {e}")

            # Handle Holdings (Only for Delivery Equity)
            if instrument_type == 'EQUITY' and product_type == 'DELIVERY':
                stock = StockMaster.query.filter_by(symbol=symbol).first()
                # If stock not found but we are in 'EQUITY' mode, we might want to auto-create it or fail?
                # For now, let's proceed but warn if missing
                sector = stock.sector if stock else ''
                company_name = stock.company_name if stock else symbol
                exchange = stock.exchange if stock else 'NSE'

                holding = next((h for h in portfolio.holdings if h.symbol == symbol), None)
                if holding:
                    # Update existing holding
                    holding.average_buy_price = ((holding.quantity * holding.average_buy_price) + total_cost) / (holding.quantity + qty)
                    holding.quantity += qty
                    holding.invested_value += total_cost
                    holding.updated_at = datetime.utcnow()
                else:
                    # Create new holding
                    new_holding = Holding(
                        portfolio_id=portfolio.id,
                        symbol=symbol,
                        exchange=exchange,
                        company_name=company_name,
                        quantity=qty,
                        average_buy_price=price,
                        current_price=price,
                        invested_value=total_cost,
                        current_value=total_cost,
                        pnl=0.0,
                        sector=sector
                    )
                    db.session.add(new_holding)
            
            db.session.commit()
            return True, "Buy order executed successfully"
        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Database error: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"An unexpected error occurred: {str(e)}"


    def execute_sell(self, user_id, symbol, qty, price, portfolio_id=None, product_type='DELIVERY', instrument_type='EQUITY'):
        try:
            portfolio = self.get_portfolio(user_id, portfolio_id)
            if not portfolio:
                return False, "Portfolio not found"

            # For Equity Delivery, validate quantity
            if instrument_type == 'EQUITY' and product_type == 'DELIVERY':
                has_quantity, msg = self.validate_sufficient_quantity(user_id, symbol, qty, portfolio_id)
                if not has_quantity:
                    return False, msg

            sale_value = qty * price

            portfolio.cash_balance += sale_value
            # portfolio.total_invested reduction logic is complicated for Options/Intraday as we didn't track it cleanly.
            # For now, only reduce for Delivery
            
            portfolio.updated_at = datetime.utcnow()

            # Record Transaction
            try:
                from app.models import Transaction
                transaction = Transaction(
                    user_id=user_id,
                    portfolio_id=portfolio.id,
                    transaction_date=datetime.utcnow(),
                    transaction_type='SELL',
                    symbol=symbol,
                    quantity=qty,
                    price=price,
                    total_value=sale_value,
                    commission=0.0
                )
                db.session.add(transaction)
            except Exception as e:
                print(f"Error creating transaction: {e}")

            if instrument_type == 'EQUITY' and product_type == 'DELIVERY':
                holding = next((h for h in portfolio.holdings if h.symbol == symbol), None)
                if holding:
                    portfolio.total_invested -= (holding.average_buy_price * qty) # Reduce invested value by COST of shares
                    
                    holding.quantity -= qty
                    holding.invested_value -= (holding.average_buy_price * qty)
                    holding.updated_at = datetime.utcnow()

                    if holding.quantity <= 0:
                        db.session.delete(holding)

            db.session.commit()
            return True, "Sell order executed successfully"
        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Database error: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"An unexpected error occurred: {str(e)}"

    def create_portfolio(self, user_id, portfolio_name):
        try:
            # Check if a portfolio with the same name already exists for the user
            existing_portfolio = Portfolio.query.filter_by(user_id=user_id, portfolio_name=portfolio_name).first()
            if existing_portfolio:
                return False, "Portfolio with this name already exists for the user."

            new_portfolio = Portfolio(user_id=user_id, portfolio_name=portfolio_name)
            db.session.add(new_portfolio)
            db.session.commit()
            return True, new_portfolio
        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Database error: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"An unexpected error occurred: {str(e)}"

    def get_all_portfolios(self, user_id):
        from sqlalchemy.orm import joinedload
        # FIX #1: Eager load holdings to prevent N+1 queries
        return Portfolio.query.filter_by(user_id=user_id).options(
            joinedload(Portfolio.holdings).joinedload('*')
        ).all()

    def delete_portfolio(self, user_id, portfolio_id):
        try:
            portfolio = Portfolio.query.filter_by(user_id=user_id, id=portfolio_id).first()
            if not portfolio:
                return False, "Portfolio not found."
            
            if portfolio.portfolio_name == 'Main Portfolio':
                return False, "Cannot delete the Main Portfolio."

            db.session.delete(portfolio)
            db.session.commit()
            return True, "Portfolio deleted successfully."
        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Database error: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"An unexpected error occurred: {str(e)}"


    def calculate_average_price(self, existing_qty, existing_avg, new_qty, new_price):
        if existing_qty + new_qty == 0:
            return 0.0
        return ((existing_qty * existing_avg) + (new_qty * new_price)) / (existing_qty + new_qty)



    def get_holdings(self, user_id, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return []
        from app.models import Holding
        from sqlalchemy.orm import joinedload
        # FIX #1: Use eager loading to prevent N+1 queries
        holdings = Holding.query.filter_by(portfolio_id=portfolio.id).options(
            joinedload(Holding.stock_master)
        ).all()
        result = []
        for h in holdings:
            avg = h.average_buy_price or 0.0
            total_value = h.current_value or (h.current_price or 0.0) * (h.quantity or 0.0)
            gain_loss = h.pnl if h.pnl is not None else (total_value - (h.quantity or 0.0) * avg)
            if h.quantity and avg:
                gain_loss_percent = (gain_loss / (h.quantity * avg)) * 100.0
            else:
                gain_loss_percent = 0.0
            result.append({
                'symbol': h.symbol,
                'companyName': h.company_name or '',
                'quantity': float(h.quantity or 0),
                'avgBuyPrice': float(avg),
                'currentPrice': float(h.current_price or 0.0),
                'currentValue': float(total_value),
                'pnl': float(gain_loss),
                'pnlPercent': float(gain_loss_percent),
                'sector': h.sector or '',
            })
        return result

    def get_holding(self, user_id, symbol, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return {
                'symbol': symbol,
                'companyName': '',
                'quantity': 0,
                'avgBuyPrice': 0.0,
                'currentPrice': 0.0,
                'currentValue': 0.0,
                'pnl': 0.0,
                'pnlPercent': 0.0,
                'sector': '',
            }
        from app.models import Holding
        h = Holding.query.filter_by(portfolio_id=portfolio.id, symbol=symbol).first()
        if not h:
            return {
                'symbol': symbol,
                'companyName': '',
                'quantity': 0,
                'avgBuyPrice': 0.0,
                'currentPrice': 0.0,
                'currentValue': 0.0,
                'pnl': 0.0,
                'pnlPercent': 0.0,
                'sector': '',
            }
        avg = h.average_buy_price or 0.0
        total_value = h.current_value or (h.current_price or 0.0) * (h.quantity or 0.0)
        gain_loss = h.pnl if h.pnl is not None else (total_value - (h.quantity or 0.0) * avg)
        if h.quantity and avg:
            gain_loss_percent = (gain_loss / (h.quantity * avg)) * 100.0
        else:
            gain_loss_percent = 0.0
        return {
            'symbol': h.symbol,
            'companyName': h.company_name or '',
            'quantity': float(h.quantity or 0),
            'avgBuyPrice': float(avg),
            'currentPrice': float(h.current_price or 0.0),
            'currentValue': float(total_value),
            'pnl': float(gain_loss),
            'pnlPercent': float(gain_loss_percent),
            'sector': h.sector or '',
        }

    def get_allocation(self, user_id, portfolio_id=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio or not portfolio.holdings:
            return []
        total_portfolio_value = sum(h.current_value for h in portfolio.holdings) + (portfolio.cash_balance or 0.0)
        if total_portfolio_value <= 0:
            return []
        allocation = []
        for h in portfolio.holdings:
            percent = (h.current_value / total_portfolio_value * 100.0) if h.current_value else 0.0
            allocation.append({
                'symbol': h.symbol,
                'allocation': round(percent, 2),
                'value': float(h.current_value or 0.0)
            })
        return allocation

    def get_transactions(self, user_id, portfolio_id=None, start_date=None, end_date=None):
        from app.models import Transaction
        from datetime import datetime
        query = Transaction.query.filter_by(user_id=user_id).order_by(Transaction.transaction_date.desc())
        if start_date:
            query = query.filter(Transaction.transaction_date >= datetime.fromisoformat(start_date))
        if end_date:
            dt_end = datetime.fromisoformat(end_date)
            dt_end = dt_end.replace(hour=23, minute=59, second=59, microsecond=999999)
            query = query.filter(Transaction.transaction_date <= dt_end)
        return query.limit(100).all()

    def _holding_to_dict(self, holding):
        return {
            'symbol': holding.symbol,
            'company_name': getattr(holding, 'company_name', ''),
            'quantity': holding.quantity,
            'avg_buy_price': holding.average_buy_price,
            'current_price': holding.current_price,
            'current_value': holding.current_value,
            'pnl': holding.pnl,
            'pnl_percent': getattr(holding, 'pnl_percent', 0),
            'sector': getattr(holding, 'sector', ''),
        }

    def _transaction_to_dict(self, transaction):
        return {
            'date': transaction.transaction_date.isoformat() if transaction.transaction_date else '',
            'type': transaction.transaction_type,
            'symbol': transaction.symbol,
            'quantity': transaction.quantity,
            'price': transaction.price,
            'total_value': transaction.total_value,
            'commission': transaction.commission,
            'realized_pnl': transaction.realized_pnl,
        }

    def get_top_holdings(self, holdings):
        gainers = sorted(holdings, key=lambda h: h.pnl or 0, reverse=True)[:5]
        losers = sorted(holdings, key=lambda h: h.pnl or 0)[:5]
        return {'gainers': [self._holding_to_dict(h) for h in gainers], 'losers': [self._holding_to_dict(h) for h in losers]}

    def get_risk_metrics(self, portfolio_id=None):
        return {}

    def get_performance(self, user_id, portfolio_id=None, days=30):
        return {'performance': []}

    def get_analytics(self, user_id, portfolio_id=None):
        return {}

    def get_report_data(self, user_id, portfolio_id=None, start_date=None, end_date=None):
        portfolio = self.get_portfolio(user_id, portfolio_id)
        if not portfolio:
            return None
        summary = self.get_summary(user_id, portfolio_id) or {}
        holdings = self.get_holdings(user_id, portfolio_id)
        transactions = self.get_transactions(user_id, portfolio_id, start_date, end_date)
        allocation = self.calculate_allocation(user_id, portfolio_id)
        top = self.get_top_holdings(holdings)
        risk = self.get_risk_metrics(portfolio_id)
        performance = self.get_performance(user_id, portfolio_id)
        return {
            'summary': summary,
            'holdings': [self._holding_to_dict(h) for h in holdings],
            'transactions': [self._transaction_to_dict(t) for t in transactions],
            'sector_allocation': allocation.get('sector_allocation', []),
            'top_gainers': top['gainers'],
            'top_losers': top['losers'],
            'performance_data': performance,
            'risk_metrics': risk,
            'generated_date': datetime.utcnow().isoformat(),
        }

    def reset_portfolio(self, user_id, portfolio_id=None, start_balance=None):
        from app.models import Holding, User, Portfolio, Transaction, Order
        from app.models.position_trade import PositionTrade
        from app.models.position import Position
        from app.models.order_history import OrderHistory
        from app.models.tradenote import TradeNote
        from app.utils.logger import get_logger
        
        logger = get_logger('portfolio_service')
        
        try:
            logger.info(f"Starting portfolio reset for user {user_id} with start_balance={start_balance}")
            
            portfolio = self.get_portfolio(user_id, portfolio_id)
            if not portfolio:
                logger.warning(f"Portfolio not found for user {user_id}, creating new one.")
                user = User.query.get(user_id)
                sb = float(start_balance) if start_balance is not None else (user.starting_balance or 0.0)
                p = Portfolio(
                    user_id=user_id,
                    portfolio_name='Main Portfolio',
                    cash_balance=float(sb),
                    total_invested=0.0,
                    total_value=float(sb),
                    total_pnl=0.0,
                    today_pnl=0.0,
                )
                db.session.add(p)
                db.session.commit()
                if start_balance is not None:
                     user.starting_balance = float(sb)
                     user.current_balance = float(sb)
                     db.session.commit()
                return True
            
            # --- Deletion Phase ---
            # 1. Dependent Tables (Foreign Keys to Orders/Positions)
            try:
                # TradeNote -> Order
                TradeNote.query.filter_by(user_id=user_id).delete()
                # OrderHistory -> Order
                OrderHistory.query.filter_by(user_id=user_id).delete()
                # PositionTrade -> Position AND Order
                PositionTrade.query.filter_by(user_id=user_id).delete()
                db.session.flush() # Ensure flush
            except Exception as e:
                logger.error(f"Error deleting dependent tables (TradeNote/History/PositionTrade): {e}")
                raise e

            # 2. Main Transactional Tables
            try:
                # Transactions -> Order
                Transaction.query.filter_by(user_id=user_id).delete()
                db.session.flush()
            except Exception as e:
                logger.error(f"Error deleting transactions: {e}")
                raise e

            # 3. Core Tables
            try:
                # Orders -> User (Referenced by above)
                Order.query.filter_by(user_id=user_id).delete()
                # Positions -> Portfolio (Referenced by PositionTrade - deleted above)
                Position.query.filter_by(portfolio_id=portfolio.id).delete()
                # Holdings -> Portfolio
                Holding.query.filter_by(portfolio_id=portfolio.id).delete()
                db.session.flush()
            except Exception as e:
                logger.error(f"Error deleting core tables (Orders/Positions/Holdings): {e}")
                raise e

            # 4. Creating/Optional Tables
            try:
                from app.models.option import OptionHolding
                from app.models.option_order import OptionOrder
                OptionHolding.query.filter_by(portfolio_id=portfolio.id).delete()
                OptionOrder.query.filter_by(portfolio_id=portfolio.id).delete()
                db.session.flush()
            except Exception as e:
                logger.warning(f"Error/Skip deleting options tables: {e}")

            # --- Update Phase ---
            user = User.query.get(user_id)
            
            # Determine new starting balance
            if start_balance is not None:
                new_balance = float(start_balance)
                user.starting_balance = new_balance
                user.current_balance = new_balance
            else:
                new_balance = float(user.starting_balance or 100000.0)

            # Update Portfolio
            portfolio.cash_balance = new_balance
            portfolio.total_invested = 0.0
            portfolio.total_value = new_balance
            portfolio.total_pnl = 0.0
            portfolio.today_pnl = 0.0
            portfolio.updated_at = datetime.utcnow()
            
            logger.info(f"Finalizing reset for user {user_id}. New Balance: {new_balance}")
            
            db.session.commit()
            return True
        except Exception as e:
            logger.error(f"CRITICAL Error resetting portfolio: {str(e)}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

    def update_balance(self, user_id, portfolio_id, new_balance):
        from app.models import User
        try:
            portfolio = self.get_portfolio(user_id, portfolio_id)
            if not portfolio:
                return self.reset_portfolio(user_id, portfolio_id, new_balance)

            user = User.query.get(user_id)
            nb = float(new_balance)
            
            # Update User preferences
            user.starting_balance = nb
            user.current_balance = nb # Reset current balance tracking to new baseline
            
            # Update Portfolio Cash
            portfolio.cash_balance = nb
            # Total Value = New Cash + Existing Invested
            portfolio.total_value = nb + portfolio.total_invested
            
            # Note: We do NOT reset total_pnl or today_pnl completely, 
            # but relying on recalculate_portfolio would be safer? 
            # For now, we assume P&L carries over from open positions.
            
            db.session.commit()
            return True
        except Exception as e:
            logger.error(f"Error updating balance: {str(e)}")
            db.session.rollback()
            return False


portfolio_service = PortfolioService()
