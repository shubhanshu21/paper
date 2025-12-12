from flask import request
from flask_restx import Namespace, Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import limiter
from app.utils.rate_limit import rate_limit_per_user
from app.services import position_service
from app.models import Position, MarketPrice, Order, PositionTrade
from app.utils.pnl_calculator import (
    calculate_position_pnl,
    calculate_portfolio_pnl,
    get_pnl_breakdown_by_symbol,
    get_pnl_breakdown_by_sector,
)
from datetime import datetime, date, timedelta


api = Namespace('positions', description='Positions management')


@api.route('')  # SIMPLIFIED: /api/v1/positions instead of /api/v1/positions/open
class Positions(Resource):
    """Get all open positions - optimized and fast"""
    @jwt_required()
    @rate_limit_per_user(limit=60, period=60)
    def get(self):
        uid = get_jwt_identity()
        print(f"[DEBUG] Fetching positions for user: {uid}")
        ok, res = position_service.get_all_open_positions(uid)
        print(f"[DEBUG] Service returned ok={ok}, count={len(res) if isinstance(res, list) else 'N/A'}")
        
        if not ok:
            print(f"[DEBUG] Service failed: {res}")
            return {'message': res}, 400
        
        # res is already a list of dictionaries from to_dict()
        items = res if isinstance(res, list) else []
        print(f"[DEBUG] Total positions: {len(items)}")
        
        # Calculate summary
        total_unrealized = sum(float(p.get('unrealized_pnl', 0)) for p in items)
        total_day_pnl = sum(float(p.get('day_change', 0)) for p in items)
        
        best = None
        worst = None
        for p in items:
            pct = float(p.get('pnl_percent', 0))
            if best is None or pct > best[1]:
                best = (p.get('symbol'), pct)
            if worst is None or pct < worst[1]:
                worst = (p.get('symbol'), pct)
        
        summary = {
            'total_positions': len(items),
            'total_unrealized_pnl': float(total_unrealized),
            'total_day_pnl': float(total_day_pnl),
            'best_position': (f"{best[0]} ({'+' if best[1] >= 0 else ''}{round(best[1], 2)}%)" if best else None),
            'worst_position': (f"{worst[0]} ({'+' if worst[1] >= 0 else ''}{round(worst[1], 2)}%)" if worst else None),
        }
        
        print(f"[DEBUG] Returning {len(items)} positions")
        return {'positions': items, 'summary': summary}, 200


@api.route('/closed')
class ClosedPositions(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        uid = get_jwt_identity()
        start_s = request.args.get('start')
        end_s = request.args.get('end')
        if start_s and end_s:
            try:
                start = datetime.fromisoformat(start_s)
                end = datetime.fromisoformat(end_s)
            except Exception:
                return {'message': 'invalid_date_range'}, 400
        else:
            today = date.today()
            start = datetime.combine(today, datetime.min.time())
            end = datetime.combine(today, datetime.max.time())
        rows = Position.query.filter_by(user_id=uid).all()
        items = []
        for p in rows:
            if not p.closed_at:
                continue
            if p.closed_at < start or p.closed_at > end:
                continue
            if p.get_net_quantity() != 0:
                continue
            items.append({
                'id': p.id,
                'symbol': p.symbol,
                'product_type': p.product_type,
                'position_type': p.position_type,
                'realized_pnl': float(p.realized_pnl or 0),
                'opened_at': p.opened_at.isoformat() if p.opened_at else None,
                'closed_at': p.closed_at.isoformat() if p.closed_at else None,
            })
        return {'positions': items}, 200


@api.route('/<string:position_id>')
class PositionDetails(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=60, period=60)
    def get(self, position_id):
        uid = get_jwt_identity()
        p = Position.query.get(position_id)
        if not p or p.user_id != uid:
            return {'message': 'position_not_found'}, 404
        cp = None
        try:
            from app.services.nse_service import NseService
            svc = NseService()
        except Exception:
            svc = None
        if svc:
            try:
                q = svc.get_quote(p.symbol) or {}
                v = q.get('lastPrice') if isinstance(q, dict) else None
                if v is None and isinstance(q, dict):
                    v = q.get('currentPrice') or q.get('ltp')
                cp = float(v) if v is not None else None
            except Exception:
                cp = None
        if cp is None:
            return {'message': 'quote_unavailable'}, 503
        breakdown = calculate_position_pnl(p, cp)
        net = p.get_net_quantity()
        abp = float(p.average_buy_price or 0)
        asp = float(p.average_sell_price or 0)
        invested = (abp * net) if net > 0 else (asp * abs(net) if net < 0 else 0.0)
        current_value = cp * abs(net)
        trades = []
        qs = PositionTrade.query.filter_by(position_id=position_id).order_by(PositionTrade.timestamp.asc()).all()
        for t in qs:
            trades.append({
                'id': t.id,
                'order_id': t.order_id,
                'side': t.side,
                'quantity': int(t.quantity or 0),
                'price': float(t.price or 0),
                'trade_value': float(t.trade_value or 0),
                'timestamp': t.timestamp.isoformat() if t.timestamp else None,
                'is_square_off': bool(t.is_square_off),
                'color': ('green' if t.side == 'BUY' else 'red'),
            })
        return {
            'position': p.to_dict(),
            'pnl': breakdown,
            'invested_value': float(invested),
            'current_value': float(current_value),
            'trades': trades,
        }, 200

@api.route('/<string:position_id>/trades')
class PositionTrades(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=60, period=60)
    def get(self, position_id):
        uid = get_jwt_identity()
        p = Position.query.get(position_id)
        if not p or p.user_id != uid:
            return {'message': 'position_not_found'}, 404
        items = []
        qs = PositionTrade.query.filter_by(position_id=position_id).order_by(PositionTrade.timestamp.asc()).all()
        for t in qs:
            items.append({
                'id': t.id,
                'order_id': t.order_id,
                'symbol': t.symbol,
                'side': t.side,
                'quantity': int(t.quantity or 0),
                'price': float(t.price or 0),
                'trade_value': float(t.trade_value or 0),
                'timestamp': t.timestamp.isoformat() if t.timestamp else None,
                'is_square_off': bool(t.is_square_off),
                'color': ('green' if t.side == 'BUY' else 'red'),
            })
        return items, 200


@api.route('/<string:position_id>/square-off')
class SquareOffPosition(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self, position_id):
        p = Position.query.get(position_id)
        if not p:
            return {'message': 'position_not_found'}, 404
        cp = None
        try:
            from app.services.nse_service import NseService
            svc = NseService()
        except Exception:
            svc = None
        if svc:
            try:
                q = svc.get_quote(p.symbol) or {}
                v = q.get('lastPrice') if isinstance(q, dict) else None
                if v is None and isinstance(q, dict):
                    v = q.get('currentPrice') or q.get('ltp')
                cp = float(v) if v is not None else None
            except Exception:
                cp = None
        if cp is None:
            return {'message': 'quote_unavailable'}, 503
        ok, res = position_service.square_off_position(position_id, cp)
        if not ok:
            return {'message': res}, 400
        return {'settlement': res}, 200


@api.route('/<string:position_id>/convert-to-delivery')
class ConvertToDelivery(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def post(self, position_id):
        ok, res = position_service.convert_intraday_to_delivery(position_id)
        if not ok:
            return {'message': res}, 400
        return res, 200


@api.route('/pnl/live')
class LivePnl(Resource):
    @jwt_required()
    @limiter.limit("120 per minute")
    def get(self):
        uid = get_jwt_identity()
        ok, res = position_service.get_all_open_positions(uid)
        if not ok:
            return {'items': []}, 200
        items = []
        for d in res:
            pos = Position.query.get(d.get('id'))
            cp = float(d.get('current_price') or 0)
            breakdown = calculate_position_pnl(pos, cp)
            items.append({
                'id': d.get('id'),
                'symbol': d.get('symbol'),
                'net_quantity': int(d.get('net_quantity') or 0),
                'current_price': cp,
                'unrealized_pnl': float(breakdown['unrealized_pnl'] or 0),
                'total_pnl': float(breakdown['total_pnl'] or 0),
                'ts': datetime.utcnow().isoformat() + 'Z',
            })
        return {'items': items}, 200


@api.route('/pnl/breakdown')
class PnlBreakdown(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        uid = get_jwt_identity()
        by_symbol = get_pnl_breakdown_by_symbol(uid) or []
        by_sector = get_pnl_breakdown_by_sector(uid) or []
        rows = Position.query.filter_by(user_id=uid).all()
        by_product = {}
        for p in rows:
            cp = None
            try:
                from app.services.nse_service import NseService
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                try:
                    q = svc.get_quote(p.symbol) or {}
                    v = q.get('lastPrice') if isinstance(q, dict) else None
                    if v is None and isinstance(q, dict):
                        v = q.get('currentPrice') or q.get('ltp')
                    cp = float(v) if v is not None else None
                except Exception:
                    cp = None
            if cp is None:
                continue
            d = calculate_position_pnl(p, cp)
            k = str(p.product_type or 'UNKNOWN')
            e = by_product.setdefault(k, {'product_type': k, 'total_pnl': 0.0})
            e['total_pnl'] += float(d['total_pnl'] or 0)
        by_product_list = list(by_product.values())
        by_product_list.sort(key=lambda x: float(x['total_pnl']), reverse=True)
        return {
            'by_symbol': by_symbol,
            'by_sector': by_sector,
            'by_product_type': by_product_list,
        }, 200
