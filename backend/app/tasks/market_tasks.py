from celery_worker import celery
from celery.schedules import crontab
from app.services.nse_service import NseService
from app.services.order_service import OrderService
from app.services.portfolio_service import PortfolioService
from app.extensions import db
from app.models.stock_master import StockMaster
from app.models.position import Position
from app.models.option import OptionContract
from app.utils.options_calculator import (
    calculate_delta,
    calculate_gamma,
    calculate_theta,
    calculate_vega,
    calculate_implied_volatility,
    calculate_option_fair_value,
)
from app.models import User, Transaction, Portfolio, Watchlist, PortfolioSnapshot
from app.models import Order, PositionTrade
from flask import current_app
import datetime

@celery.task
def update_market_prices():
    with current_app.app_context():
        print("Updating market prices...")
        # Implement logic to fetch and update market prices
        # Example: Fetch prices for all stocks in StockMaster
        stocks = StockMaster.query.all()
        svc = None
        try:
            from app.services.nse_service import NseService
            svc = NseService()
        except Exception:
            svc = None
        for stock in stocks:
            cp = None
            if svc:
                try:
                    q = svc.get_quote(stock.symbol, "NSE") or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice')
                    cp = float(v) if v is not None else None
                except Exception:
                    cp = None
            if cp is not None:
                stock.current_price = cp
        db.session.commit()
        print("Market prices updated.")

@celery.task
def update_positions_live_pnl():
    with current_app.app_context():
        from app.services.market_service import market_service
        status = market_service.get_market_status() or {}
        if status.get('status') != 'open':
            return 0
        try:
            from app.services.nse_service import NseService
        except Exception:
            NseService = None
        rows = Position.query.filter(Position.quantity != 0).all()
        if not rows:
            return 0
        symbols = list({p.symbol for p in rows})
        svc = None
        try:
            svc = NseService()
        except Exception:
            svc = None
        prices = {}
        for s in symbols:
            cp = None
            if svc:
                try:
                    q = svc.get_quote(s) or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice')
                    cp = float(v) if v is not None else None
                except Exception:
                    cp = None
            if cp is not None:
                prices[s] = cp
        mappings = []
        agg = {}
        for p in rows:
            s = p.symbol
            cp = prices.get(s)
            if cp is None:
                continue
            prev = float(p.current_price or 0)
            if prev and abs(cp - prev) < 1e-6:
                continue
            net = p.get_net_quantity()
            abp = float(p.average_buy_price or 0)
            asp = float(p.average_sell_price or 0)
            unreal = (cp - abp) * net if net >= 0 else (asp - cp) * abs(net)
            total = float(p.realized_pnl or 0) + float(unreal or 0)
            mappings.append({
                'id': p.id,
                'current_price': cp,
                'day_change': cp - prev,
                'unrealized_pnl': unreal,
                'total_pnl': total,
                'quantity': net,
                'last_updated': datetime.datetime.utcnow(),
            })
            uid = p.user_id
            if uid not in agg:
                agg[uid] = {'count': 0, 'unrealized_pnl': 0.0}
            agg[uid]['count'] += 1
            agg[uid]['unrealized_pnl'] += float(unreal or 0)
        if mappings:
            db.session.bulk_update_mappings(Position, mappings)
            db.session.commit()
            try:
                from app.services.websocket_service import socketio
                ts = datetime.datetime.utcnow().isoformat() + 'Z'
                for uid, v in agg.items():
                    socketio.emit('positions_pnl_update', {
                        'updated_positions': v['count'],
                        'total_unrealized_pnl': v['unrealized_pnl'],
                        'timestamp': ts,
                    }, room=str(uid))
            except Exception:
                pass
        return len(mappings)

@celery.task
def check_limit_orders():
    with current_app.app_context():
        print("Checking limit orders...")
        OrderService.check_limit_orders()
        print("Limit orders checked.")

@celery.task
def create_daily_snapshots():
    with current_app.app_context():
        print("Creating daily snapshots...")
        today = datetime.date.today()
        users = User.query.all()
        for user in users:
            portfolio = PortfolioService().get_portfolio(user.id)
            if portfolio:
                # Check if a snapshot for today already exists
                existing_snapshot = PortfolioSnapshot.query.filter_by(
                    user_id=user.id,
                    snapshot_date=today
                ).first()

                if existing_snapshot:
                    # Update existing snapshot
                    existing_snapshot.total_value = portfolio.total_value
                    existing_snapshot.created_at = datetime.utcnow()
                else:
                    # Create new snapshot
                    snapshot = PortfolioSnapshot(
                        user_id=user.id,
                        snapshot_date=today,
                        total_value=portfolio.total_value
                    )
                    db.session.add(snapshot)
        db.session.commit()
        print("Daily snapshots created.")

@celery.task
def expire_day_orders():
    with current_app.app_context():
        print("Expiring day orders...")
        OrderService.expire_day_orders()
        print("Day orders expired.")

@celery.task
def fetch_historical_data():
    with current_app.app_context():
        print("Fetching historical data...")
        # Implement logic to fetch historical data for stocks
        print("Historical data fetched.")

@celery.task
def update_stock_master():
    with current_app.app_context():
        print("Updating stock master...")
        from app.services.market_service import market_service
        # res = market_service.sync_stock_master_from_dhan()
        print(f"Stock master update skipped (Dhan removed).")
        res = {}
        try:
            market_service.cleanup_stock_master()
            print("Stock master cleanup applied.")
        except Exception as e:
            print(f"Stock master cleanup failed: {e}")

@celery.task
def update_option_contract_greeks():
    with current_app.app_context():
        print("Updating option contract greeks...")
        svc = NseService()
        contracts = OptionContract.query.all()
        updated = 0
        from datetime import datetime as dt
        for c in contracts:
            try:
                uq = svc.get_quote(c.symbol, 'NSE') or {}
                v = uq.get('lastPrice') if isinstance(uq, dict) else None
                if v is None and isinstance(uq, dict):
                    v = uq.get('currentPrice') or uq.get('ltp')
                S = float(v) if v is not None else None
                if not S or S <= 0:
                    continue
                exp_dt = c.expiry_date if hasattr(c.expiry_date, 'isoformat') else dt.fromisoformat(str(c.expiry_date))
                if not exp_dt:
                    continue
                T = max(0.0, (exp_dt - dt.utcnow()).total_seconds() / (365.0 * 24 * 3600))
                if T <= 0.0:
                    continue
                det = svc.get_option_contract_details(c.contract_symbol) or {}
                pv = det.get('premium')
                premium = float(pv) if pv is not None else None
                if premium is None or premium <= 0:
                    continue
                K = float(c.strike_price or 0)
                if K <= 0:
                    continue
                try:
                    iv = calculate_implied_volatility(premium, S, K, T, c.option_type)
                except Exception:
                    iv = None
                if iv is None or iv <= 0:
                    continue
                d = calculate_delta(S, K, T, iv, c.option_type)
                g = calculate_gamma(S, K, T, iv)
                t = calculate_theta(S, K, T, iv, c.option_type)
                vega = calculate_vega(S, K, T, iv)
                c.implied_volatility = iv
                c.delta = d
                c.gamma = g
                c.theta = t
                c.vega = vega
                # Do not set synthetic premium; keep actual Dhan premium
                updated += 1
            except Exception as e:
                print(f"Failed greeks update for {c.contract_symbol}: {e}")
        db.session.commit()
        print(f"Option contract greeks updated. count={updated}")

@celery.task
def cleanup_old_data():
    with current_app.app_context():
        print("Cleaning up old data...")
        # Implement logic to clean up old data (e.g., old logs, historical prices)
        print("Old data cleaned up.")

@celery.task
def check_price_alerts():
    from app.services.market_service import market_service
    from app.models.watchlist import Watchlist
    from datetime import datetime
    with current_app.app_context():
        print("Checking price alerts...")
        alerts = Watchlist.query.filter(
            Watchlist.alert_enabled == True,
            Watchlist.alert_triggered_at.is_(None)
        ).all()
        triggered_count = 0
        for alert in alerts:
            quote = market_service.get_quote(alert.symbol)
            if not quote:
                continue
            current_price = quote['currentPrice']
            condition_met = False
            if alert.price_alert_condition == 'ABOVE' and current_price >= alert.alert_price:
                condition_met = True
            elif alert.price_alert_condition == 'BELOW' and current_price <= alert.alert_price:
                condition_met = True
            if condition_met:
                alert.alert_triggered_at = datetime.utcnow()
                alert.alert_acknowledged = False
                alert.alert_enabled = False  # Disable after trigger
                triggered_count += 1
                print(f"Alert triggered for {alert.symbol}: {current_price} {alert.price_alert_condition} {alert.alert_price}")
                # Send email notification
                try:
                    from app.services.email_service import EmailService
                    from app.models import User
                    from app.models.stock_master import StockMaster
                    user = User.query.get(alert.user_id)
                    stock = StockMaster.query.filter_by(symbol=alert.symbol).first()
                    if user and stock:
                        email_service = EmailService()
                        email_service.send_price_alert(user, stock, alert)
                        print(f"Email notification sent to {user.email} for {alert.symbol}")
                except Exception as e:
                    print(f"Failed to send email notification: {e}")
                
                # Send websocket notification
                try:
                    from app.services.websocket_service import socketio
                    socketio.emit('price_alert', {
                        'symbol': alert.symbol,
                        'current_price': current_price,
                        'alert_price': alert.alert_price,
                        'condition': alert.price_alert_condition,
                        'triggered_at': alert.alert_triggered_at.isoformat(),
                        'message': f"Price alert triggered for {alert.symbol}: {current_price} {alert.price_alert_condition} {alert.alert_price}"
                    }, room=str(alert.user_id))
                    print(f"Websocket notification sent to user {alert.user_id} for {alert.symbol}")
                except Exception as e:
                    print(f"Failed to send websocket notification: {e}")
        db.session.commit()
        print(f"Price alerts check completed. {triggered_count} alerts triggered.")

@celery.task
def send_intraday_square_off_warning():
    with current_app.app_context():
        rows = Position.query.filter(
            Position.product_type == 'INTRADAY'
        ).filter(
            Position.quantity != 0
        ).all()
        by_user = {}
        for p in rows:
            uid = p.user_id
            by_user[uid] = by_user.get(uid, 0) + 1
        sent = 0
        try:
            from app.services.websocket_service import socketio
            ts = datetime.datetime.utcnow().isoformat() + 'Z'
            for uid, count in by_user.items():
                socketio.emit('intraday_square_off_warning', {
                    'open_positions': count,
                    'message': f'You have {count} open intraday positions',
                    'scheduled_square_off_time': '15:20',
                    'can_square_off_manually': True,
                    'timestamp': ts,
                }, room=str(uid))
                sent += 1
        except Exception:
            pass
        return sent

@celery.task
def auto_square_off_intraday_positions():
    with current_app.app_context():
        try:
            from app.services.nse_service import NseService
            svc = None
            try:
                svc = NseService()
            except Exception:
                svc = None
        except Exception:
            svc = None
        rows = Position.query.filter(
            Position.product_type == 'INTRADAY'
        ).filter(
            Position.quantity != 0
        ).all()
        squared = 0
        ts = datetime.datetime.utcnow()
        for pos in rows:
            price = None
            if svc:
                try:
                    q = svc.get_quote(pos.symbol) or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice')
                    price = float(v) if v is not None else None
                except Exception:
                    price = None
            if price is None:
                try:
                    from app.services.market_service import market_service
                    mq = market_service.get_quote(pos.symbol) or {}
                    price = float(mq.get('currentPrice') or 0)
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            net = pos.get_net_quantity()
            side = 'SELL' if net > 0 else 'BUY'
            qty = abs(int(net))
            prev_real = float(pos.realized_pnl or 0)
            try:
                pos.add_trade(qty, price, side)
                pos.update_live_pnl(price)
            except Exception:
                continue
            delta_real = float(pos.realized_pnl or 0) - prev_real
            portfolio = Portfolio.query.get(pos.portfolio_id)
            if portfolio is not None:
                portfolio.cash_balance = float(portfolio.cash_balance or 0) + float(delta_real or 0)
                portfolio.total_pnl = float(portfolio.total_pnl or 0) + float(delta_real or 0)
                portfolio.today_pnl = float(portfolio.today_pnl or 0) + float(delta_real or 0)
                portfolio.updated_at = ts
            o = Order(
                user_id=pos.user_id,
                symbol=pos.symbol,
                exchange=pos.exchange,
                order_type='MARKET',
                order_mode=side,
                quantity=qty,
                price=price,
                placed_at=ts,
                executed_at=ts,
                status='EXECUTED',
            )
            db.session.add(o)
            db.session.flush()
            tr = PositionTrade(
                position_id=str(pos.id),
                user_id=pos.user_id,
                order_id=o.id,
                symbol=pos.symbol,
                side=side,
                quantity=qty,
                price=price,
                trade_value=float(qty * price),
                timestamp=ts,
                is_square_off=True,
            )
            db.session.add(tr)
            t = Transaction(
                user_id=pos.user_id,
                order_id=o.id,
                symbol=pos.symbol,
                transaction_type=side,
                quantity=qty,
                price=price,
                total_value=float(qty * price),
                commission=0.0,
                realized_pnl=float(delta_real or 0),
                transaction_date=ts,
            )
            db.session.add(t)
            squared += 1
            try:
                from app.services.websocket_service import socketio
                room = f"positions:{str(pos.user_id)}"
                socketio.emit('position_closed', {
                    'position_id': str(pos.id),
                    'symbol': pos.symbol,
                    'realized_pnl': float(pos.realized_pnl or 0),
                    'close_price': float(pos.current_price or 0),
                    'timestamp': pos.closed_at.isoformat() if pos.closed_at else ts.isoformat() + 'Z',
                }, room=room)
            except Exception:
                pass
        db.session.commit()
        return squared
