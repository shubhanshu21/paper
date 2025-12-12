from flask import request, jsonify
from flask_restx import Namespace, Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func, desc, text
from app.extensions import db
from app.models import User, Portfolio, Order
from datetime import datetime

api = Namespace('admin', description='Admin operations')

def admin_required(fn):
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user or not user.is_admin:
            return {'message': 'Forbidden'}, 403
        return fn(*args, **kwargs)
    return jwt_required()(wrapper)

@api.route('/stats')
class AdminStats(Resource):
    @admin_required
    def get(self):
        total_users = db.session.query(func.count(User.id)).scalar() or 0
        active_users = db.session.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
        total_portfolios = db.session.query(func.count(Portfolio.id)).scalar() or 0
        total_value = db.session.query(func.coalesce(func.sum(Portfolio.total_value), 0.0)).scalar() or 0.0
        from datetime import datetime, timedelta
        today = datetime.utcnow().date()
        orders_today = db.session.query(func.count(Order.id)).filter(func.date(Order.placed_at) == today).scalar() or 0
        active_users_now = db.session.query(func.count(User.id)).filter(User.updated_at >= datetime.utcnow() - timedelta(minutes=15)).scalar() or 0

        most_active_users = (
            db.session.query(Order.user_id, func.count(Order.id).label('cnt'))
            .filter(func.date(Order.placed_at) == today)
            .group_by(Order.user_id)
            .order_by(desc('cnt')).limit(5).all()
        )
        users_data = []
        for uid, cnt in most_active_users:
            u = User.query.get(uid)
            users_data.append({'user_id': uid, 'email': u.email if u else None, 'orders': int(cnt)})

        most_traded = (
            db.session.query(Order.symbol, func.count(Order.id).label('cnt'))
            .filter(func.date(Order.placed_at) == today)
            .group_by(Order.symbol)
            .order_by(desc('cnt')).limit(5).all()
        )
        stocks_data = [{'symbol': sym, 'orders': int(cnt)} for sym, cnt in most_traded]

        # Signups by day (last 14 days)
        start_date = today - timedelta(days=13)
        signups_rows = (
            db.session.query(func.date(User.created_at).label('d'), func.count(User.id))
            .filter(func.date(User.created_at) >= start_date)
            .group_by('d').order_by('d').all()
        )
        signups_by_day = [{'date': d.isoformat(), 'count': int(c)} for d, c in signups_rows]

        # Orders by day (last 14 days)
        orders_rows = (
            db.session.query(func.date(Order.placed_at).label('d'), func.count(Order.id))
            .filter(func.date(Order.placed_at) >= start_date)
            .group_by('d').order_by('d').all()
        )
        orders_by_day = [{'date': d.isoformat(), 'count': int(c)} for d, c in orders_rows]

        return {
            'total_users': int(total_users),
            'active_users': int(active_users),
            'total_portfolios': int(total_portfolios),
            'total_value': float(total_value),
            'orders_today': int(orders_today),
            'active_users_now': int(active_users_now),
            'most_active_users': users_data,
            'most_traded_stocks': stocks_data,
            'signups_by_day': signups_by_day,
            'orders_by_day': orders_by_day,
        }, 200

@api.route('/users')
class AdminUsers(Resource):
    @admin_required
    def get(self):
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        active_param = request.args.get('active')
        search = request.args.get('search', '', type=str)
        q = User.query
        if active_param is not None:
            if active_param.lower() in ('true', '1'): q = q.filter(User.is_active.is_(True))
            elif active_param.lower() in ('false', '0'): q = q.filter(User.is_active.is_(False))
        if search:
            q = q.filter(User.email.ilike(f"%{search}%"))
        total = q.count()
        items = q.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
        return {
            'page': page,
            'per_page': per_page,
            'total': total,
            'items': [u.to_dict() for u in items],
        }, 200

@api.route('/users/<string:user_id>/toggle-active')
class ToggleUserActive(Resource):
    @admin_required
    def post(self, user_id):
        user = User.query.get(user_id)
        if not user:
            return {'message': 'User not found'}, 404
        user.is_active = not bool(user.is_active)
        db.session.commit()
        return {'user_id': user.id, 'is_active': user.is_active}, 200

@api.route('/orders')
class AdminOrders(Resource):
    @admin_required
    def get(self):
        limit = request.args.get('limit', 50, type=int)
        rows = (
            db.session.query(Order)
            .order_by((Order.quantity * Order.price).desc(), Order.placed_at.desc())
            .limit(limit).all()
        )
        res = []
        for o in rows:
            u = User.query.get(o.user_id)
            res.append({
                'id': o.id,
                'user_id': o.user_id,
                'email': u.email if u else None,
                'symbol': o.symbol,
                'quantity': o.quantity,
                'price': o.price,
                'value': o.quantity * o.price,
                'status': o.status,
                'placed_at': o.placed_at.isoformat() if o.placed_at else None,
            })
        return {'items': res}, 200

@api.route('/system-logs')
class SystemLogs(Resource):
    @admin_required
    def get(self):
        import os
        log_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs', 'app.log')
        error_entries = []
        failed_logins = []
        api_errors = []
        try:
            if os.path.exists(log_path):
                with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()[-500:]
                for line in lines:
                    if 'ERROR' in line: error_entries.append(line.strip())
                    if 'Failed login attempt' in line: failed_logins.append(line.strip())
                    if 'broker.api' in line and ('ERROR' in line or 'error' in line.lower()): api_errors.append(line.strip())
        except Exception:
            pass
        return {
            'errors': error_entries[-100:],
            'failed_login_attempts': failed_logins[-100:],
            'api_errors': api_errors[-100:]
        }, 200

@api.route('/performance')
class PerformanceMetrics(Resource):
    @admin_required
    def get(self):
        import os
        log_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs', 'performance.log')
        endpoints = {}
        total = 0
        errors = 0
        by_hour = {}
        try:
            if os.path.exists(log_path):
                with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()[-2000:]
                for line in lines:
                    # Expect format: timestamp - level - module - message
                    # message examples:
                    # request method=GET path=/api/v1/portfolio status=200 dur_ms=123.4 mem_mb=123.0 checkedout=1
                    msg = line.split(' - ', 3)[-1]
                    if not msg.startswith('request '):
                        continue
                    parts = msg.strip().split()
                    kv = {}
                    for p in parts[1:]:
                        if '=' in p:
                            k, v = p.split('=', 1)
                            kv[k] = v
                    path = kv.get('path') or 'unknown'
                    dur = float(kv.get('dur_ms', '0').replace(',', '')) if kv.get('dur_ms') else 0.0
                    status = int(kv.get('status', '0')) if kv.get('status') else 0
                    total += 1
                    if status >= 500:
                        errors += 1
                    e = endpoints.setdefault(path, {'count': 0, 'total_ms': 0.0, 'max_ms': 0.0})
                    e['count'] += 1
                    e['total_ms'] += dur
                    if dur > e['max_ms']:
                        e['max_ms'] = dur

                    # hour bucket
                    try:
                        ts_str = line.split(' - ', 1)[0]
                        dt = datetime.fromisoformat(ts_str.split(',')[0])
                        h = dt.strftime('%Y-%m-%d %H:00')
                        by_hour[h] = by_hour.get(h, 0) + 1
                    except Exception:
                        pass
        except Exception:
            pass

        avg_by_endpoint = [
            {'endpoint': k, 'avg_ms': (v['total_ms'] / max(1, v['count'])), 'count': v['count']}
            for k, v in endpoints.items()
        ]
        avg_by_endpoint.sort(key=lambda x: x['avg_ms'], reverse=True)
        slowest = [
            {'endpoint': k, 'max_ms': v['max_ms'], 'count': v['count']}
            for k, v in endpoints.items()
        ]
        slowest.sort(key=lambda x: x['max_ms'], reverse=True)
        error_rate = (errors / total * 100.0) if total else 0.0
        volume_by_hour = [{'hour': k, 'count': v} for k, v in sorted(by_hour.items())]

        return {
            'avg_by_endpoint': avg_by_endpoint[:20],
            'slowest_endpoints': slowest[:10],
            'error_rate_percentage': error_rate,
            'request_volume_by_hour': volume_by_hour[-48:],
            'total_requests': total,
            'errors': errors,
        }, 200

@api.route('/stock-master/sync')
class SyncStockMaster(Resource):
    @admin_required
    def post(self):
        from flask_jwt_extended import get_jwt_identity
        from flask import current_app
        from app.services.websocket_service import socketio
        from app.services.market_service import market_service
        import eventlet
        try:
            user_id = str(get_jwt_identity())
        except Exception:
            user_id = ''

        def _run():
            with current_app.app_context():
                total = 0
                completed = 0
                def _progress(p):
                    nonlocal total, completed
                    try:
                        total = int(p.get('total') or 0)
                        completed = int(p.get('completed') or 0)
                    except Exception:
                        pass
                    try:
                        if user_id:
                            socketio.emit('stock_master_update_progress', {'total': total, 'completed': completed}, room=str(user_id), namespace='/')
                        socketio.emit('stock_master_update_progress', {'total': total, 'completed': completed}, namespace='/')
                    except Exception:
                        pass
                try:
                    res = market_service.sync_stock_master_from_dhan(progress_cb=_progress) or {}
                except Exception:
                    res = {'inserted': 0, 'updated': 0, 'total': total}
                try:
                    out_total = int(res.get('total') or total)
                    out_completed = int(res.get('total') or completed)
                except Exception:
                    out_total = total
                    out_completed = completed
                try:
                    if user_id:
                        socketio.emit('stock_master_update_done', {'total': out_total, 'completed': out_completed}, room=str(user_id), namespace='/')
                    socketio.emit('stock_master_update_done', {'total': out_total, 'completed': out_completed}, namespace='/')
                except Exception:
                    pass

        try:
            eventlet.spawn(_run)
            return {'status': 'started'}, 202
        except Exception:
            return {'message': 'Failed to sync stock master'}, 500

@api.route('/stock-master/seed-indices')
class SeedIndices(Resource):
    @admin_required
    def post(self):
        from app.services.market_service import market_service
        try:
            res = market_service.seed_indices() or {}
            return {'seeded': int(res.get('seeded', 0))}, 200
        except Exception:
            return {'message': 'Failed to seed indices'}, 500
