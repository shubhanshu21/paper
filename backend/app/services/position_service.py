from app import db
from app.models import Position, Portfolio, Holding, MarketPrice
from datetime import datetime, date


class PositionService:
    def _get_position(self, user_id, portfolio_id, symbol):
        return Position.query.filter_by(user_id=user_id, portfolio_id=portfolio_id, symbol=symbol).first()

    def create_or_update_position(self, user_id, trade_data):
        portfolio_id = trade_data.get('portfolio_id')
        symbol = str(trade_data.get('symbol') or '').upper()
        exchange = trade_data.get('exchange')
        product_type = trade_data.get('product_type') or 'INTRADAY'
        side = str(trade_data.get('side') or '').upper()  # 'BUY' or 'SELL'
        quantity = int(trade_data.get('quantity') or 0)
        price = float(trade_data.get('price') or 0)

        if not user_id or not portfolio_id or not symbol or quantity <= 0 or price <= 0 or side not in ('BUY', 'SELL'):
            return False, 'Invalid trade data'

        try:
            pos = self._get_position(user_id, portfolio_id, symbol)
            if not pos:
                pos = Position(
                    user_id=user_id,
                    portfolio_id=portfolio_id,
                    symbol=symbol,
                    exchange=exchange,
                    product_type=product_type,
                    position_type='LONG' if side == 'BUY' else 'SHORT',
                    opened_at=datetime.utcnow(),
                )
                db.session.add(pos)

            pos.add_trade(quantity, price, side)
            net = pos.get_net_quantity()
            pos.position_type = 'LONG' if net > 0 else ('SHORT' if net < 0 else pos.position_type)

            try:
                from app.services.nse_service import NseService
                svc = NseService()
            except Exception:
                svc = None
            live = None
            if svc:
                try:
                    q = svc.get_quote(symbol) or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice') or q.get('ltp')
                    live = float(v) if v is not None else None
                except Exception:
                    live = None
            if live is None:
                mp = MarketPrice.query.filter_by(symbol=symbol).first()
                live = mp.ltp if mp else price
            pos.update_live_pnl(live)

            db.session.commit()
            return True, pos.to_dict()
        except Exception as e:
            db.session.rollback()
            return False, f'Failed to update position: {e}'

    def calculate_live_pnl(self, position, current_price):
        try:
            pos = position if isinstance(position, Position) else Position.query.get(position)
            if not pos:
                return False, 'Position not found'
            pos.update_live_pnl(current_price)
            db.session.commit()
            return True, {
                'symbol': pos.symbol,
                'net_quantity': pos.get_net_quantity(),
                'average_buy_price': float(pos.average_buy_price or 0),
                'average_sell_price': float(pos.average_sell_price or 0),
                'current_price': float(pos.current_price or 0),
                'realized_pnl': float(pos.realized_pnl or 0),
                'unrealized_pnl': float(pos.unrealized_pnl or 0),
                'total_pnl': float(pos.total_pnl or 0),
            }
        except Exception as e:
            db.session.rollback()
            return False, f'Failed to calculate P&L: {e}'

    def get_all_open_positions(self, user_id):
        """✅ SUPER OPTIMIZED: No NSE calls, use cached prices only for instant response"""
        try:
            print(f"\n[POSITION SERVICE] Getting open positions for user: {user_id}")
            
            # ✅ OPTIMIZATION 1: Filter directly in database query  
            from sqlalchemy import or_
            q = Position.query.filter_by(user_id=user_id).filter(
                or_(
                    Position.buy_quantity > Position.sell_quantity,
                    Position.sell_quantity > Position.buy_quantity
                )
            ).limit(100)
            
            items = q.all()
            print(f"[POSITION SERVICE] Found {len(items)} open positions")
            
            if not items:
                return True, []
            
            # ✅ OPTIMIZATION 2: Batch fetch cached prices (NO NSE CALLS - instant!)
            symbols = list(set([pos.symbol for pos in items]))
            live_prices = {}
            
            # Get all prices from cache in single query
            from app.models.market_price import MarketPrice
            cached_prices = MarketPrice.query.filter(MarketPrice.symbol.in_(symbols)).all()
            for mp in cached_prices:
                live_prices[mp.symbol] = float(mp.ltp or mp.close or 0)
            
            print(f"[POSITION SERVICE] Fetched {len(live_prices)} cached prices")
            
            # ✅ OPTIMIZATION 3: Process positions with pre-fetched prices
            out = []
            for pos in items:
                net_qty = pos.get_net_quantity()
                if net_qty == 0:
                    continue
                
                # Use cached price or fallback to last known price
                live = live_prices.get(pos.symbol, float(pos.current_price or 0))
                pos.update_live_pnl(live)
                out.append(pos)
                
            db.session.commit()
            out.sort(key=lambda p: abs(float(p.current_price or 0)) * abs(p.get_net_quantity()), reverse=True)
            
            print(f"[POSITION SERVICE DEBUG] Final count after filtering: {len(out)} positions")
            result = [p.to_dict() for p in out]
            print(f"[POSITION SERVICE DEBUG] Returning {len(result)} positions\n")
            return True, result
        except Exception as e:
            print(f"[POSITION SERVICE DEBUG] ERROR: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False, f'Failed to fetch open positions: {e}'

    def get_closed_positions(self, user_id, day=None):
        try:
            day = day or date.today()
            items = Position.query.filter_by(user_id=user_id).all()
            closed = [p for p in items if p.get_net_quantity() == 0 and p.closed_at and p.closed_at.date() == day]
            return True, [p.to_dict() for p in closed]
        except Exception as e:
            return False, f'Failed to fetch closed positions: {e}'

    def square_off_position(self, position_id, current_price):
        try:
            pos = Position.query.get(position_id)
            if not pos:
                return False, 'Position not found'
            net = pos.get_net_quantity()
            if net == 0:
                return True, pos.to_dict()
            side = 'SELL' if net > 0 else 'BUY'
            qty = abs(net)
            pos.add_trade(qty, float(current_price or 0), side)
            pos.update_live_pnl(float(current_price or 0))
            db.session.commit()
            return True, pos.to_dict()
        except Exception as e:
            db.session.rollback()
            return False, f'Failed to square off: {e}'

    def get_positions_summary(self, user_id):
        try:
            items = Position.query.filter_by(user_id=user_id).all()
            open_positions = [p for p in items if p.get_net_quantity() != 0]
            closed_today = [p for p in items if p.get_net_quantity() == 0 and p.closed_at and p.closed_at.date() == date.today()]

            total_unrealized = 0.0
            for p in open_positions:
                try:
                    from app.services.nse_service import NseService
                    svc = NseService()
                except Exception:
                    svc = None
                live = None
                if svc:
                    try:
                        q = svc.get_quote(p.symbol) or {}
                        v = q.get('lastPrice') if isinstance(q, dict) else None
                        if v is None and isinstance(q, dict):
                            v = q.get('currentPrice') or q.get('ltp')
                        live = float(v) if v is not None else None
                    except Exception:
                        live = None
                if live is None:
                    mp = MarketPrice.query.filter_by(symbol=p.symbol).first()
                    live = mp.ltp if mp else float(p.current_price or 0)
                p.update_live_pnl(live)
                total_unrealized += float(p.unrealized_pnl or 0)

            total_realized_today = sum(float(p.realized_pnl or 0) for p in closed_today)

            best = None
            worst = None
            if open_positions:
                ranked = sorted(open_positions, key=lambda p: float(p.total_pnl or 0), reverse=True)
                best = ranked[0].to_dict()
                worst = ranked[-1].to_dict()

            db.session.commit()
            return True, {
                'open_count': len(open_positions),
                'total_unrealized_pnl': total_unrealized,
                'total_realized_pnl_today': total_realized_today,
                'best_position': best,
                'worst_position': worst,
            }
        except Exception as e:
            db.session.rollback()
            return False, f'Failed to summarize positions: {e}'

    def convert_intraday_to_delivery(self, position_id, current_price=None):
        try:
            pos = Position.query.get(position_id)
            if not pos:
                return False, 'Position not found'
            if str(pos.product_type or '') != 'INTRADAY':
                return False, 'Position is not INTRADAY'

            net = pos.get_net_quantity()
            if net <= 0:
                return False, 'Only net LONG intraday positions can be converted'

            try:
                from app.services.nse_service import NseService
                svc = NseService()
            except Exception:
                svc = None
            live = None
            if current_price is not None:
                try:
                    live = float(current_price)
                except Exception:
                    live = None
            if live is None and svc:
                try:
                    q = svc.get_quote(pos.symbol) or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice') or q.get('ltp')
                    live = float(v) if v is not None else None
                except Exception:
                    live = None
            if live is None:
                mp = MarketPrice.query.filter_by(symbol=pos.symbol).first()
                live = float(mp.ltp if mp else pos.current_price or 0)
            if live <= 0:
                return False, 'Invalid current price'

            portfolio = Portfolio.query.get(pos.portfolio_id)
            if not portfolio:
                return False, 'Portfolio not found'

            cost = live * net
            if (portfolio.cash_balance or 0) < cost:
                return False, 'Insufficient cash to convert to delivery'

            portfolio.cash_balance = float(portfolio.cash_balance or 0) - cost
            portfolio.total_invested = float(portfolio.total_invested or 0) + cost

            holding = Holding.query.filter_by(portfolio_id=pos.portfolio_id, symbol=pos.symbol).first()
            if holding:
                new_qty = float(holding.quantity or 0) + net
                holding.average_buy_price = (
                    (float(holding.average_buy_price or 0) * float(holding.quantity or 0) + live * net) / new_qty
                )
                holding.quantity = new_qty
                holding.current_price = live
                holding.current_value = new_qty * live
                holding.invested_value = float(holding.invested_value or 0) + cost
            else:
                holding = Holding(
                    portfolio_id=pos.portfolio_id,
                    symbol=pos.symbol,
                    exchange=pos.exchange,
                    quantity=net,
                    average_buy_price=live,
                    current_price=live,
                    invested_value=cost,
                    current_value=cost,
                )
                db.session.add(holding)

            pos.product_type = 'DELIVERY'
            pos.buy_quantity = int(pos.buy_quantity or 0)
            pos.sell_quantity = pos.buy_quantity  # neutralize net to 0
            pos.quantity = 0
            pos.unrealized_pnl = 0
            pos.total_pnl = float(pos.realized_pnl or 0)
            pos.closed_at = datetime.utcnow()
            pos.last_updated = datetime.utcnow()

            db.session.commit()
            return True, {
                'holding': holding.id if hasattr(holding, 'id') else None,
                'position': pos.to_dict(),
                'cash_balance': portfolio.cash_balance,
            }
        except Exception as e:
            db.session.rollback()
            return False, f'Failed to convert to delivery: {e}'


position_service = PositionService()

