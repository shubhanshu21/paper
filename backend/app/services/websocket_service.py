from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_jwt_extended import decode_token
from flask import request, current_app
import eventlet
import json
from typing import Dict, List
from datetime import datetime, timedelta
from pytz import timezone

socketio = SocketIO(cors_allowed_origins="*")

# Store active subscriptions
# {user_id: {stock_symbol: [sid1, sid2], ...}}
stock_subscriptions: Dict[str, Dict[str, List[str]]] = {}

# {user_id: sid}
portfolio_subscriptions: Dict[str, str] = {}

positions_subscriptions: Dict[str, List[str]] = {}
indices_subscriptions: Dict[str, str] = {}
last_positions_state: Dict[str, Dict[str, Dict[str, float]]] = {}
last_portfolio_snapshot: Dict[str, Dict[str, float]] = {}
sid_user: Dict[str, str] = {}
ws_master_sync_scheduled_at = None
ws_master_sync_running = False

dhan_feed = None
feed_symbol_map: Dict[str, str] = {}
live_quotes_cache: Dict[str, Dict[str, float]] = {}
feed_running = False

def init_socketio(app):
    socketio.init_app(app)
    eventlet.spawn(background_price_updater, app)
    eventlet.spawn(background_intraday_emitter, app)
    eventlet.spawn(background_positions_emitter, app)
    eventlet.spawn(start_dhan_live_feed, app)
    eventlet.spawn(background_indices_emitter, app)
    eventlet.spawn(start_dhan_live_feed, app)

def _seg_enum(seg):
    s = str(seg or '').upper()
    try:
        from dhanhq import MarketFeed
    except Exception:
        MarketFeed = None
    if MarketFeed:
        if s in ('NSE_EQ', 'NSE'):
            try:
                return getattr(MarketFeed, 'NSE')
            except Exception:
                return 1
        if s in ('BSE_EQ', 'BSE'):
            try:
                return getattr(MarketFeed, 'BSE')
            except Exception:
                return 0
        if s in ('NSE_FNO', 'FNO', 'NFO'):
            try:
                return getattr(MarketFeed, 'NSE_FNO')
            except Exception:
                return 2
        if s in ('BSE_FNO'):
            try:
                return getattr(MarketFeed, 'BSE_FNO')
            except Exception:
                return 3
        if s in ('MCX'):
            try:
                return getattr(MarketFeed, 'MCX')
            except Exception:
                return 4
        if s in ('NSE_INDEX'):
            try:
                return getattr(MarketFeed, 'NSE')
            except Exception:
                return 1
        if s in ('BSE_INDEX'):
            try:
                return getattr(MarketFeed, 'BSE')
            except Exception:
                return 0
    try:
        from dhanhq import marketfeed as mf
        if s in ('NSE_EQ', 'NSE'):
            return getattr(mf, 'NSE', 1)
        if s in ('BSE_EQ', 'BSE'):
            return getattr(mf, 'BSE', 0)
        if s in ('NSE_FNO', 'FNO', 'NFO'):
            return getattr(mf, 'NSE_FNO', 2)
        if s in ('BSE_FNO'):
            return getattr(mf, 'BSE_FNO', 3)
        if s in ('MCX'):
            return getattr(mf, 'MCX', 4)
    except Exception:
        pass
    return 1

def _make_dhan_feed():
    return None
    cid = getattr(svc, 'client_id', None)
    tok = getattr(svc, 'access_token', None)
    if not cid or not tok:
        return None
    try:
        from dhanhq import DhanContext, MarketFeed
        ctx = DhanContext(str(cid), str(tok))
        return MarketFeed(ctx, instruments=[], version='v2')
    except Exception:
        pass
    try:
        from dhanhq import marketfeed as mf
        return mf.DhanFeed(str(cid), str(tok), [], 'v2')
    except Exception:
        return None

def _subscribe_symbols(symbols):
    global dhan_feed, feed_symbol_map
    if not symbols:
        return False
    feed = dhan_feed or _make_dhan_feed()
    if feed is None:
        return False
    if dhan_feed is None:
        dhan_feed = feed
        return False
    items = []
    subcode = None
    try:
        from dhanhq import MarketFeed
        subcode = getattr(MarketFeed, 'Quote', None)
    except Exception:
        subcode = None
    if subcode is None:
        try:
            from dhanhq import marketfeed as mf
            subcode = getattr(mf, 'Quote', None)
        except Exception:
            subcode = None
    if subcode is None:
        try:
            from dhanhq import marketfeed as mf
            subcode = getattr(mf, 'Ticker', None)
        except Exception:
            subcode = None
    for sym in symbols:
        info = None
        try:
            info = svc._resolve_security_id(sym) or svc.resolve_index_sid(sym) or {}
        except Exception:
            info = {}
        seg = info.get('exchangeSegment') or 'NSE_EQ'
        sid = info.get('securityId')
        if not sid:
            continue
        enum = _seg_enum(seg)
        items.append((enum, str(sid), subcode))
        feed_symbol_map[f"{enum}:{str(sid)}"] = str(sym).upper()
    try:
        fn = getattr(feed, 'subscribe_symbols', None)
        if callable(fn):
            fn(items)
            return True
    except Exception:
        return False
    return False

def _poll_feed_messages(app):
    global dhan_feed
    while True:
        eventlet.sleep(0.05)
        feed = dhan_feed
        if not feed:
            continue
        msg = None
        try:
            fn = getattr(feed, 'get_data', None)
            if callable(fn):
                msg = fn()
        except Exception:
            msg = None
        if not msg:
            continue
        _handle_feed_payload(msg)
        _emit_feed_updates()

def _handle_feed_payload(payload):
    global live_quotes_cache
    seq = []
    if isinstance(payload, list):
        seq = payload
    elif isinstance(payload, dict):
        seq = [payload]
    else:
        seq = []
    for obj in seq:
        sid = None
        seg = None
        lp = None
        ch = None
        pct = None
        try:
            sid = obj.get('security_id') or obj.get('SecurityId') or obj.get('instrumentId') or obj.get('sid')
        except Exception:
            sid = None
        try:
            seg = obj.get('exchange_segment') or obj.get('ExchangeSegment') or obj.get('exchangeSegment') or obj.get('seg')
        except Exception:
            seg = None
        try:
            v = obj.get('last_price') or obj.get('ltp') or obj.get('price') or obj.get('close')
            lp = float(v) if v is not None else None
        except Exception:
            lp = None
        try:
            c = obj.get('change') or obj.get('net_change') or obj.get('change_val')
            ch = float(c) if c is not None else None
        except Exception:
            ch = None
        try:
            p = obj.get('percent_change') or obj.get('changePercent')
            pct = float(p) if p is not None else None
        except Exception:
            pct = None
        if sid is None or seg is None or lp is None:
            continue
        try:
            seg_key = seg if isinstance(seg, (int, float)) else _seg_enum(seg)
        except Exception:
            seg_key = seg
        key = f"{seg_key}:{str(sid)}"
        live_quotes_cache[key] = {
            'value': float(lp),
            'change': float(ch) if ch is not None else None,
            'pct': float(pct) if pct is not None else None,
        }

def _emit_feed_updates():
    for user_id, subscriptions in stock_subscriptions.items():
        for symbol in subscriptions.keys():
            price = None
            change = None
            pct = None
            for k, v in live_quotes_cache.items():
                try:
                    mapped = feed_symbol_map.get(k)
                except Exception:
                    mapped = None
                if mapped == symbol:
                    price = v.get('value')
                    change = v.get('change')
                    pct = v.get('pct')
                    break
            if price is None:
                continue
            payload = {'symbol': symbol, 'price': float(price)}
            if change is not None:
                payload['change'] = float(change)
            if pct is not None:
                payload['changePercent'] = float(pct)
            socketio.emit('price_update', payload, room=str(user_id))

def start_dhan_live_feed(app):
    global dhan_feed, feed_running
    if feed_running:
        return
    feed = _make_dhan_feed()
    if feed is None:
        return
    dhan_feed = feed
    feed_running = True
    def _runner():
        try:
            fn = getattr(feed, 'run_forever', None)
            if callable(fn):
                fn()
        except Exception:
            pass
    eventlet.spawn(_runner)
    eventlet.spawn(_poll_feed_messages, app)

@socketio.on('start_stock_master_update')
def start_stock_master_update():
    try:
        uid = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    except Exception:
        uid = request.sid
    def run():
        from ..extensions import db
        from ..services.market_service import market_service
        IST = timezone('Asia/Kolkata')
        now_ist = datetime.now(IST)
        midnight_ist = now_ist.replace(hour=0, minute=0, second=0, microsecond=0)
        target = midnight_ist if now_ist.hour == 0 else midnight_ist + timedelta(days=1)
        delay = max(0.0, (target - now_ist).total_seconds())
        try:
            socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'scheduled_at': target.isoformat()}, room=str(uid), namespace='/')
            socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'scheduled_at': target.isoformat()}, namespace='/')
        except Exception:
            pass
        global ws_master_sync_scheduled_at, ws_master_sync_running
        if ws_master_sync_running:
            try:
                socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'status': 'running'}, room=str(uid), namespace='/')
                socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'status': 'running'}, namespace='/')
            except Exception:
                pass
            return
        if ws_master_sync_scheduled_at and isinstance(ws_master_sync_scheduled_at, datetime):
            try:
                if ws_master_sync_scheduled_at > now_ist:
                    try:
                        socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'scheduled_at': ws_master_sync_scheduled_at.isoformat()}, room=str(uid), namespace='/')
                        socketio.emit('stock_master_update_progress', {'total': 0, 'completed': 0, 'scheduled_at': ws_master_sync_scheduled_at.isoformat()}, namespace='/')
                    except Exception:
                        pass
                    return
            except Exception:
                pass
        ws_master_sync_scheduled_at = target
        if delay > 0:
            eventlet.sleep(delay)
        ws_master_sync_running = True
        ws_master_sync_scheduled_at = None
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
                    socketio.emit('stock_master_update_progress', {'total': total, 'completed': completed}, room=str(uid), namespace='/')
                    socketio.emit('stock_master_update_progress', {'total': total, 'completed': completed}, namespace='/')
                except Exception:
                    pass
            res = None
            try:
                res = market_service.sync_stock_master_from_dhan(progress_cb=_progress) or {}
            except Exception:
                res = {'inserted': 0, 'updated': 0, 'total': total}
                try:
                    db.session.rollback()
                except Exception:
                    pass
            try:
                socketio.emit('stock_master_update_done', {'total': int(res.get('total') or total), 'completed': int(res.get('total') or completed)}, room=str(uid), namespace='/')
                socketio.emit('stock_master_update_done', {'total': int(res.get('total') or total), 'completed': int(res.get('total') or completed)}, namespace='/')
            except Exception:
                pass
        ws_master_sync_running = False
    eventlet.spawn(run)

@socketio.on('connect')
def handle_connect(auth=None):
    try:
        # Authenticate JWT token from the client
        # Prefer token from the Socket.IO auth payload; fallback to query string
        token = None
        try:
            if isinstance(auth, dict):
                token = auth.get('token')
        except Exception:
            token = None
        if not token:
            token = request.args.get('token')
        if not token:
            raise ValueError("JWT token missing")

        # Verify the token
        with current_app.app_context():
            decoded_token = decode_token(token)
            user_id = (
                decoded_token.get('sub')
                or decoded_token.get('identity')
                or decoded_token.get('user_id')
            )
            if not user_id:
                raise ValueError('Invalid token: missing identity')

        join_room(str(user_id))
        sid_user[request.sid] = str(user_id)
        print(f"Client {request.sid} connected and authenticated as user {user_id}")

    except Exception as e:
        # Allow unauthenticated connections in non-production for local dev
        try:
            env = (current_app.config.get('ENV') or 'development').lower()
        except Exception:
            env = 'development'
        if env != 'production':
            fallback_room = str(request.sid)
            join_room(fallback_room)
            sid_user[request.sid] = fallback_room
            print(f"Dev mode: client {request.sid} connected without auth; using room {fallback_room}")
            return True
        print(f"Authentication failed: {e}")
        emit('error', {'message': 'Connection rejected: authentication failed'})
        return False

@socketio.on('disconnect')
def handle_disconnect():
    user_id = sid_user.get(request.sid)
    print(f"Client {request.sid} disconnected")
    # Clean up subscriptions for the disconnected client
    for user_id_str, subscriptions in stock_subscriptions.items():
        for symbol, sids in subscriptions.items():
            if request.sid in sids:
                sids.remove(request.sid)
                if not sids:
                    del subscriptions[symbol]
        if not subscriptions:
            del stock_subscriptions[user_id_str]
    
    # Remove from portfolio subscriptions
    for uid, sid in list(portfolio_subscriptions.items()):
        if sid == request.sid:
            del portfolio_subscriptions[uid]
    try:
        if request.sid in sid_user:
            del sid_user[request.sid]
    except Exception:
        pass

@socketio.on('subscribe_stocks')
def subscribe_stocks(data):
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    symbols = None
    if isinstance(data, list):
        symbols = data
    elif isinstance(data, dict):
        symbols = data.get('symbols')
    if not symbols or not isinstance(symbols, list):
        emit('error', {'message': 'Invalid symbols list'})
        return

    if user_id not in stock_subscriptions:
        stock_subscriptions[user_id] = {}

    for symbol in symbols:
        if symbol not in stock_subscriptions[user_id]:
            stock_subscriptions[user_id][symbol] = []
        if request.sid not in stock_subscriptions[user_id][symbol]:
            stock_subscriptions[user_id][symbol].append(request.sid)
    print(f"User {user_id} subscribed to stocks: {symbols}")
    emit('message', {'message': f'Subscribed to {symbols}'})
    try:
        _subscribe_symbols(symbols)
    except Exception:
        pass

@socketio.on('unsubscribe_stocks')
def unsubscribe_stocks(data):
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    symbols = None
    if isinstance(data, list):
        symbols = data
    elif isinstance(data, dict):
        symbols = data.get('symbols')
    if not symbols or not isinstance(symbols, list):
        emit('error', {'message': 'Invalid symbols list'})
        return

    if user_id in stock_subscriptions:
        for symbol in symbols:
            if symbol in stock_subscriptions[user_id] and request.sid in stock_subscriptions[user_id][symbol]:
                stock_subscriptions[user_id][symbol].remove(request.sid)
                if not stock_subscriptions[user_id][symbol]:
                    del stock_subscriptions[user_id][symbol]
        if not stock_subscriptions[user_id]:
            del stock_subscriptions[user_id]
    print(f"User {user_id} unsubscribed from stocks: {symbols}")
    emit('message', {'message': f'Unsubscribed from {symbols}'})

@socketio.on('subscribe_positions')
def subscribe_positions():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    room = f"positions:{str(user_id)}"
    join_room(room)
    if str(user_id) not in positions_subscriptions:
        positions_subscriptions[str(user_id)] = []
    if request.sid not in positions_subscriptions[str(user_id)]:
        positions_subscriptions[str(user_id)].append(request.sid)
    emit('message', {'message': 'Subscribed to positions updates'})

@socketio.on('unsubscribe_positions')
def unsubscribe_positions():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    room = f"positions:{str(user_id)}"
    leave_room(room)
    if str(user_id) in positions_subscriptions:
        sids = positions_subscriptions[str(user_id)]
        if request.sid in sids:
            sids.remove(request.sid)
        if not sids:
            del positions_subscriptions[str(user_id)]

@socketio.on('subscribe_portfolio')
def subscribe_portfolio():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    portfolio_subscriptions[user_id] = request.sid
    print(f"User {user_id} subscribed to portfolio updates")
    emit('message', {'message': 'Subscribed to portfolio updates'})

@socketio.on('unsubscribe_portfolio')
def unsubscribe_portfolio():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    if user_id in portfolio_subscriptions and portfolio_subscriptions[user_id] == request.sid:
        del portfolio_subscriptions[user_id]

@socketio.on('subscribe_indices')
def subscribe_indices():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    indices_subscriptions[user_id] = request.sid
    emit('message', {'message': 'Subscribed to indices updates'})

@socketio.on('unsubscribe_indices')
def unsubscribe_indices():
    user_id = sid_user.get(request.sid) or request.args.get('user_id') or request.sid
    if user_id in indices_subscriptions and indices_subscriptions[user_id] == request.sid:
        del indices_subscriptions[user_id]

# Background task for fetching and emitting price updates
def background_price_updater(app):
    from ..services.nse_service import NseService
    from ..services.portfolio_service import portfolio_service
    from ..services.order_service import OrderService
    while True:
        eventlet.sleep(5) # Fetch prices every 5 seconds
        print("Fetching price updates...")
        try:
            service = NseService()
        except Exception:
            service = None
        symbols = []
        for _, subscriptions in stock_subscriptions.items():
            symbols.extend(list(subscriptions.keys()))
        unique_symbols = list(sorted(set(symbols)))
        prices = {}
        changes = {}
        percents = {}
        last_prices_from_ohlc = {}
        # POLL NSE FOR PRICES via NseService
        if unique_symbols:
            try:
                from ..services.nse_service import NseService
                ns = NseService()
                for sym in unique_symbols:
                    try:
                        q = ns.get_quote(sym) or {}
                        # quote returns {'lastPrice': ..., ...}
                        v = q.get('lastPrice') or q.get('price')
                        if v is not None:
                            prices[sym] = float(v)
                        # change/percents not always available in NseService get_quote? 
                        # NseService get_quote returns {'symbol', 'lastPrice', 'change', 'pChange', 'timestamp'}
                        if q.get('change'):
                            changes[sym] = float(q.get('change'))
                        if q.get('pChange'):
                            percents[sym] = float(q.get('pChange'))
                    except Exception:
                        pass
            except Exception:
                pass
        for user_id, subscriptions in stock_subscriptions.items():
            for symbol in subscriptions.keys():
                live_price = None
                live_change = None
                live_pct = None
                for k, v in live_quotes_cache.items():
                    try:
                        mapped = feed_symbol_map.get(k)
                    except Exception:
                        mapped = None
                    if mapped == symbol:
                        live_price = v.get('value')
                        live_change = v.get('change')
                        live_pct = v.get('pct')
                        break
                price = live_price if live_price is not None else prices.get(symbol)
                if price is None:
                    price = last_prices_from_ohlc.get(symbol)
                if price is None:
                    continue
                payload = {
                    'symbol': symbol,
                    'price': float(price),
                }
                if live_change is not None:
                    payload['change'] = float(live_change)
                elif symbol in changes:
                    payload['change'] = float(changes[symbol])
                if live_pct is not None:
                    payload['changePercent'] = float(live_pct)
                elif symbol in percents:
                    payload['changePercent'] = float(percents[symbol])
                socketio.emit('price_update', payload, room=str(user_id))

        # Emit portfolio updates
        for user_id, sid in list(portfolio_subscriptions.items()):
            with app.app_context():
                portfolio_summary = portfolio_service.get_summary(user_id)
                if portfolio_summary:
                    socketio.emit('portfolio_update', portfolio_summary, room=str(user_id))
                    print(f"Emitted portfolio update for user {user_id}")

                try:
                    svc = OrderService()
                    active_orders = svc.get_active_orders(user_id) or []
                    if active_orders:
                        socketio.emit('order_update', active_orders, room=str(user_id))
                        print(f"Emitted order update for user {user_id}")
                except Exception:
                    pass

        try:
            OrderService.check_limit_orders()
        except Exception:
            pass

def background_intraday_emitter(app):
    # Intraday emitter stubbed
    while True:
        eventlet.sleep(60)
        # NseService doesn't support intraday candles yet
        pass

def background_positions_emitter(app):
    from ..models import Position
    from ..extensions import db
    while True:
        eventlet.sleep(5)
        for user_id in list(positions_subscriptions.keys()):
            with app.app_context():
                rows = Position.query.filter_by(user_id=user_id).all()
                open_rows = [p for p in rows if p.get_net_quantity() != 0]
                now = eventlet.hubs.get_hub().clock()
                room = f"positions:{str(user_id)}"
                prev_state = last_positions_state.get(str(user_id)) or {}
                updated_any = False
                total_unrealized = 0.0
                day_pnl = 0.0
                for p in open_rows:
                    pid = str(p.id)
                    cp = float(p.current_price or 0)
                    unreal = float(p.unrealized_pnl or 0)
                    dc = float(p.day_change or 0)
                    net = abs(int(p.get_net_quantity()))
                    total_unrealized += unreal
                    day_pnl += (dc * net)
                    last = prev_state.get(pid) or {}
                    last_cp = float(last.get('current_price') or 0)
                    last_unreal = float(last.get('unrealized_pnl') or 0)
                    last_dc = float(last.get('day_change') or 0)
                    if (abs(cp - last_cp) > 1e-6) or (abs(unreal - last_unreal) > 1e-6) or (abs(dc - last_dc) > 1e-6):
                        socketio.emit('position_update', {
                            'position_id': pid,
                            'symbol': p.symbol,
                            'current_price': cp,
                            'unrealized_pnl': unreal,
                            'day_change': dc,
                            'timestamp': datetime.utcnow().isoformat() + 'Z'
                        }, room=room)
                        prev_state[pid] = {
                            'current_price': cp,
                            'unrealized_pnl': unreal,
                            'day_change': dc,
                        }
                        updated_any = True
                last_positions_state[str(user_id)] = prev_state
                snap = last_portfolio_snapshot.get(str(user_id)) or {}
                last_total_unrealized = float(snap.get('total_unrealized_pnl') or 0)
                last_day_pnl = float(snap.get('day_pnl') or 0)
                pos_count = len(open_rows)
                if updated_any or abs(total_unrealized - last_total_unrealized) > 1e-6 or abs(day_pnl - last_day_pnl) > 1e-6:
                    socketio.emit('portfolio_pnl_update', {
                        'total_unrealized_pnl': float(total_unrealized),
                        'day_pnl': float(day_pnl),
                        'positions_count': pos_count,
                        'timestamp': datetime.utcnow().isoformat() + 'Z'
                    }, room=room)
                    last_portfolio_snapshot[str(user_id)] = {
                        'total_unrealized_pnl': float(total_unrealized),
                        'day_pnl': float(day_pnl),
                        'positions_count': pos_count,
                    }
                for pid, state in list(prev_state.items()):
                    p = next((pp for pp in rows if str(pp.id) == pid), None)
                    if p and p.get_net_quantity() == 0 and p.closed_at:
                        socketio.emit('position_closed', {
                            'position_id': pid,
                            'symbol': p.symbol,
                            'realized_pnl': float(p.realized_pnl or 0),
                            'close_price': float(p.current_price or 0),
                            'timestamp': p.closed_at.isoformat()
                        }, room=room)
                        if pid in prev_state:
                            del prev_state[pid]

def background_indices_emitter(app):
    from ..services.nse_service import NseService
    svc = None
    resolved = {}
    majors = ['NIFTY 50','NIFTY BANK','SENSEX']
    while True:
        eventlet.sleep(5) # Relaxed interval
        if svc is None:
            try:
                svc = NseService()
            except Exception:
                svc = None
        cur = {}
        for label in majors:
            info = None
            try:
                info = resolved.get(label)
                if not info and svc:
                    info = svc.resolve_index_sid(label) or {}
                    if info:
                        resolved[label] = info
            except Exception:
                info = None
            seg = (info or {}).get('exchangeSegment')
            sid = (info or {}).get('securityId')
            if not seg or not sid:
                continue
            try:
                seg_key = _seg_enum(seg)
            except Exception:
                seg_key = seg
            k = f"{seg_key}:{str(sid if isinstance(sid, (int, float)) else sid)}"
            obj = live_quotes_cache.get(k)
            if obj:
                cur[label] = {
                    'symbol': label,
                    'value': float(obj.get('value') or 0.0),
                    'change': obj.get('change'),
                    'pct': obj.get('pct')
                }
        if not cur:
            continue
        payload = [cur.get('NIFTY 50'), cur.get('NIFTY BANK'), cur.get('SENSEX')]
        payload = [p for p in payload if isinstance(p, dict)]
        if not payload:
            continue
        for user_id, sid in list(indices_subscriptions.items()):
            socketio.emit('indices_update', payload, room=str(user_id))
