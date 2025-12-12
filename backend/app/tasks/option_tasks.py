from celery_worker import celery
from celery.schedules import crontab
from flask import current_app
from app.extensions import db
from app.services.nse_service import NseService
from app.models.option import OptionContract, OptionHolding
from app.models import Portfolio, User
from app.models.option_order import OptionOrder
from datetime import datetime, date


@celery.task
def handle_options_expiry():
    with current_app.app_context():
        print("Handling options expiry...")
        svc = NseService()
        today = date.today()
        contracts = OptionContract.query.filter(OptionContract.expiry_date == today).all()
        if not contracts:
            print("No contracts expiring today.")
            return
        cid_to_contract = {c.id: c for c in contracts}
        holdings = OptionHolding.query.filter(OptionHolding.option_contract_id.in_(cid_to_contract.keys())).all()
        settled = 0
        for h in holdings:
            try:
                c = cid_to_contract.get(h.option_contract_id)
                if not c:
                    continue
                uq = svc.get_quote(c.symbol) or {}
                S = float(uq.get('lastPrice') or uq.get('currentPrice') or 0) or svc._default_spot(c.symbol)
                K = float(c.strike_price or 0)
                lot = int(c.lot_size or 1)
                nl = int(h.quantity or 0)
                intrinsic = 0.0
                if c.option_type == 'CE':
                    intrinsic = max(0.0, S - K)
                else:
                    intrinsic = max(0.0, K - S)
                amt_intrinsic = intrinsic * lot * nl
                p = Portfolio.query.get(h.portfolio_id)
                if h.position_type == 'LONG':
                    p.cash_balance = float(p.cash_balance) + amt_intrinsic
                else:
                    p.cash_balance = float(p.cash_balance) + float(h.margin_required or 0.0) - amt_intrinsic
                db.session.add(p)
                o = OptionOrder(
                    contract_symbol=c.contract_symbol,
                    option_contract_id=c.id,
                    strike_price=c.strike_price,
                    expiry_date=c.expiry_date,
                    option_type=c.option_type,
                    lot_size=lot,
                    premium=intrinsic,
                    position_type=h.position_type,
                    num_lots=nl,
                    margin_blocked=(h.margin_required if h.position_type == 'SHORT' else None),
                    total_value=amt_intrinsic,
                    status='SETTLED',
                    placed_at=datetime.utcnow(),
                    executed_at=datetime.utcnow(),
                )
                db.session.add(o)
                db.session.delete(h)
                settled += 1
                try:
                    from app.services.email_service import EmailService
                    email = EmailService()
                    user = User.query.get(p.user_id)
                    subj = f"Option Expiry Settlement: {c.contract_symbol}"
                    body = f"Your {h.position_type} position in {c.contract_symbol} has been settled at intrinsic {intrinsic:.2f} (amt {amt_intrinsic:.2f})."
                    email.send_order_confirmation(user, o)
                except Exception as e:
                    print(f"Failed to send email: {e}")
                try:
                    from app.services.websocket_service import socketio
                    socketio.emit('option_expiry_settlement', {
                        'contract_symbol': c.contract_symbol,
                        'position_type': h.position_type,
                        'intrinsic': intrinsic,
                        'amount': amt_intrinsic,
                        'settled_at': datetime.utcnow().isoformat(),
                    }, room=str(p.user_id))
                except Exception as e:
                    print(f"Failed to send websocket notification: {e}")
            except Exception as e:
                print(f"Failed settlement for holding {h.id}: {e}")
        db.session.commit()
        print(f"Options expiry handled. Settled {settled} holdings.")


@celery.task
def send_expiry_reminders():
    with current_app.app_context():
        print("Sending expiry reminders...")
        today = date.today()
        contracts = OptionContract.query.filter(OptionContract.expiry_date == today).all()
        if not contracts:
            print("No contracts expiring today.")
            return
        cids = [c.id for c in contracts]
        holdings = OptionHolding.query.filter(OptionHolding.option_contract_id.in_(cids)).all()
        users_notified = set()
        for h in holdings:
            try:
                p = Portfolio.query.get(h.portfolio_id)
                if not p:
                    continue
                user_id = p.user_id
                c = next((cc for cc in contracts if cc.id == h.option_contract_id), None)
                if not c:
                    continue
                try:
                    from app.services.email_service import EmailService
                    email = EmailService()
                    user = User.query.get(user_id)
                    subj = f"Expiry Reminder: {c.contract_symbol}"
                    body = f"Your {h.position_type} position in {c.contract_symbol} expires today. Consider square-off before 3:30 PM."
                    email.send_order_confirmation(user, None)
                    users_notified.add(user_id)
                except Exception as e:
                    print(f"Failed to send email: {e}")
                try:
                    from app.services.websocket_service import socketio
                    socketio.emit('option_expiry_reminder', {
                        'contract_symbol': c.contract_symbol,
                        'position_type': h.position_type,
                        'message': 'Position expires today. Consider square-off before 3:30 PM.',
                    }, room=str(user_id))
                except Exception as e:
                    print(f"Failed to send websocket notification: {e}")
            except Exception as e:
                print(f"Failed reminder for holding {h.id}: {e}")
        print(f"Expiry reminders sent to {len(users_notified)} users.")


@celery.task
def refresh_option_data_daily():
    with current_app.app_context():
        print("Refreshing option data daily...")
        from app.utils.options_calculator import (
            calculate_delta,
            calculate_gamma,
            calculate_theta,
            calculate_vega,
            calculate_option_fair_value,
        )
        try:
            from app.services.nse_service import NseService
        except Exception:
            NseService = None
        svc = NseService()
        updated = 0
        now = datetime.utcnow().isoformat()
        for c in OptionContract.query.all():
            try:
                uq = svc.get_quote(c.symbol) or {}
                S = float(uq.get('lastPrice') or uq.get('currentPrice') or 0) or svc._default_spot(c.symbol)
                try:
                    from datetime import datetime as dt
                    exp_dt = c.expiry_date if hasattr(c.expiry_date, 'isoformat') else dt.fromisoformat(str(c.expiry_date))
                except Exception:
                    exp_dt = None
                if not exp_dt:
                    continue
                T = max(0.0, (exp_dt - dt.utcnow()).total_seconds() / (365.0 * 24 * 3600))
                if T <= 0.0:
                    continue
                det = svc.get_option_contract_details(c.contract_symbol) or {}
                premium = float(det.get('premium') or c.premium or 0)
                oi = det.get('oi') if isinstance(det, dict) else None
                vol = det.get('volume') if isinstance(det, dict) else None
                iv = float(c.implied_volatility or 0.25)
                if premium and S and float(c.strike_price or 0) > 0:
                    try:
                        from app.utils.options_calculator import calculate_implied_volatility
                        iv = float(calculate_implied_volatility(premium, S, float(c.strike_price), T, c.option_type))
                    except Exception:
                        pass
                d = calculate_delta(S, float(c.strike_price), T, iv, c.option_type)
                g = calculate_gamma(S, float(c.strike_price), T, iv)
                t = calculate_theta(S, float(c.strike_price), T, iv, c.option_type)
                v = calculate_vega(S, float(c.strike_price), T, iv)
                fv = calculate_option_fair_value(S, float(c.strike_price), T, iv, c.option_type)
                c.premium = fv
                c.open_interest = int(oi or c.open_interest or 0)
                try:
                    c.implied_volatility = float(iv)
                except Exception:
                    pass
                c.delta = d
                c.gamma = g
                c.theta = t
                c.vega = v
                db.session.add(c)
                updated += 1
                pass
            except Exception as e:
                print(f"Failed refresh for {c.contract_symbol}: {e}")
        db.session.commit()
        print(f"Option data refreshed. count={updated}")

