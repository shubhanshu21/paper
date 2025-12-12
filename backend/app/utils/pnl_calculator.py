from app.models import Position, MarketPrice, StockMaster
from app.models.option import OptionHolding, OptionContract


def _as_position(position):
    try:
        if isinstance(position, Position):
            return position
        return Position.query.get(position)
    except Exception:
        return position


def calculate_position_pnl(position, current_price=None):
    pos = _as_position(position)
    if not pos:
        return {
            'unrealized_pnl': 0.0,
            'realized_pnl': 0.0,
            'total_pnl': 0.0,
            'day_pnl': 0.0,
            'pnl_percent': 0.0,
            'breakeven_price': None,
        }
    cp = float(current_price if current_price is not None else (pos.current_price or 0))
    net = int(getattr(pos, 'get_net_quantity', lambda: 0)() or 0)
    abp = float(pos.average_buy_price or 0)
    asp = float(pos.average_sell_price or 0)
    realized = float(pos.realized_pnl or 0)
    unrealized = 0.0
    if net > 0:
        unrealized = (cp - abp) * net
    elif net < 0:
        unrealized = (asp - cp) * abs(net)
    total = realized + unrealized
    invested = (abp * net) if net > 0 else (asp * abs(net) if net < 0 else 0.0)
    current_value = cp * abs(net)
    base = current_value if current_value > 0 else (abs(invested) if invested != 0 else 1.0)
    pnl_percent = (total / base) * 100.0
    breakeven = None
    if net > 0:
        breakeven = abp - (realized / float(net)) if net != 0 else abp
    elif net < 0:
        breakeven = asp + (realized / float(abs(net))) if net != 0 else asp
    day_pnl = 0.0
    try:
        mp = MarketPrice.query.filter_by(symbol=pos.symbol).first()
        if mp and mp.prev_close is not None:
            day_pnl = (cp - float(mp.prev_close or 0)) * net
    except Exception:
        day_pnl = 0.0
    return {
        'unrealized_pnl': float(unrealized),
        'realized_pnl': float(realized),
        'total_pnl': float(total),
        'day_pnl': float(day_pnl),
        'pnl_percent': float(pnl_percent),
        'breakeven_price': (float(breakeven) if breakeven is not None else None),
    }


def calculate_portfolio_pnl(positions):
    total_unrealized = 0.0
    total_realized = 0.0
    total_invested = 0.0
    total_current_value = 0.0
    for pos in positions or []:
        p = _as_position(pos)
        if not p:
            continue
        cp = None
        try:
            mp = MarketPrice.query.filter_by(symbol=p.symbol).first()
            cp = float(mp.ltp if mp and mp.ltp is not None else (p.current_price or 0))
        except Exception:
            cp = float(p.current_price or 0)
        d = calculate_position_pnl(p, cp)
        total_unrealized += float(d['unrealized_pnl'] or 0)
        total_realized += float(d['realized_pnl'] or 0)
        net = int(getattr(p, 'get_net_quantity', lambda: 0)() or 0)
        abp = float(p.average_buy_price or 0)
        asp = float(p.average_sell_price or 0)
        invested = (abp * net) if net > 0 else (asp * abs(net) if net < 0 else 0.0)
        total_invested += float(invested)
        total_current_value += cp * abs(net)
    total_pnl = total_unrealized + total_realized
    base = total_current_value if total_current_value > 0 else (abs(total_invested) if total_invested != 0 else 1.0)
    pnl_percent = (total_pnl / base) * 100.0
    return {
        'total_unrealized_pnl': float(total_unrealized),
        'total_realized_pnl': float(total_realized),
        'total_pnl': float(total_pnl),
        'total_invested': float(total_invested),
        'total_current_value': float(total_current_value),
        'pnl_percent': float(pnl_percent),
    }


def calculate_option_position_pnl(option_position, current_premium=None):
    holding = option_position if isinstance(option_position, OptionHolding) else OptionHolding.query.get(option_position)
    if not holding:
        return {
            'pnl': 0.0,
            'base_pnl': 0.0,
            'time_decay': 0.0,
            'greeks': {'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0},
        }
    c = OptionContract.query.get(holding.option_contract_id)
    lot = int(c.lot_size or 1) if c else 1
    lots = int(holding.quantity or 0)
    avg = float(holding.average_buy_premium or 0)
    cur = float(current_premium if current_premium is not None else (holding.current_premium or 0))
    if holding.position_type == 'LONG':
        base_pnl = (cur - avg) * lot * lots
    else:
        base_pnl = (avg - cur) * lot * lots
    theta = float(c.theta or 0) if c and c.theta is not None else 0.0
    time_decay = theta * lot * lots
    delta = float(c.delta or 0) if c and c.delta is not None else 0.0
    gamma = float(c.gamma or 0) if c and c.gamma is not None else 0.0
    vega = float(c.vega or 0) if c and c.vega is not None else 0.0
    greeks = {
        'delta': delta * lot * lots,
        'gamma': gamma * lot * lots,
        'theta': theta * lot * lots,
        'vega': vega * lot * lots,
    }
    return {
        'pnl': float(base_pnl + time_decay),
        'base_pnl': float(base_pnl),
        'time_decay': float(time_decay),
        'greeks': {k: float(v) for k, v in greeks.items()},
    }


def get_pnl_breakdown_by_symbol(user_id):
    items = {}
    q = []
    try:
        q = Position.query.filter_by(user_id=user_id).all()
    except Exception:
        q = []
    for p in q:
        cp = None
        try:
            mp = MarketPrice.query.filter_by(symbol=p.symbol).first()
            cp = float(mp.ltp if mp and mp.ltp is not None else (p.current_price or 0))
        except Exception:
            cp = float(p.current_price or 0)
        d = calculate_position_pnl(p, cp)
        sym = str(p.symbol).upper()
        if sym not in items:
            items[sym] = {
                'symbol': sym,
                'unrealized_pnl': 0.0,
                'realized_pnl': 0.0,
                'total_pnl': 0.0,
                'current_value': 0.0,
                'invested': 0.0,
            }
        items[sym]['unrealized_pnl'] += float(d['unrealized_pnl'] or 0)
        items[sym]['realized_pnl'] += float(d['realized_pnl'] or 0)
        items[sym]['total_pnl'] += float(d['total_pnl'] or 0)
        net = int(getattr(p, 'get_net_quantity', lambda: 0)() or 0)
        abp = float(p.average_buy_price or 0)
        asp = float(p.average_sell_price or 0)
        items[sym]['invested'] += (abp * net) if net > 0 else (asp * abs(net) if net < 0 else 0.0)
        items[sym]['current_value'] += cp * abs(net)
    out = []
    for v in items.values():
        base = v['current_value'] if v['current_value'] > 0 else (abs(v['invested']) if v['invested'] != 0 else 1.0)
        pct = (v['total_pnl'] / base) * 100.0
        out.append({
            'symbol': v['symbol'],
            'unrealized_pnl': float(v['unrealized_pnl']),
            'realized_pnl': float(v['realized_pnl']),
            'total_pnl': float(v['total_pnl']),
            'pnl_percent': float(pct),
        })
    out.sort(key=lambda x: float(x['total_pnl']), reverse=True)
    return out


def get_pnl_breakdown_by_sector(user_id):
    items = {}
    q = []
    try:
        q = Position.query.filter_by(user_id=user_id).all()
    except Exception:
        q = []
    for p in q:
        cp = None
        try:
            mp = MarketPrice.query.filter_by(symbol=p.symbol).first()
            cp = float(mp.ltp if mp and mp.ltp is not None else (p.current_price or 0))
        except Exception:
            cp = float(p.current_price or 0)
        d = calculate_position_pnl(p, cp)
        sec = 'Unknown'
        try:
            sm = StockMaster.query.filter_by(symbol=p.symbol).first()
            sec = str(sm.sector or 'Unknown') if sm else 'Unknown'
        except Exception:
            sec = 'Unknown'
        if sec not in items:
            items[sec] = {
                'sector': sec,
                'unrealized_pnl': 0.0,
                'realized_pnl': 0.0,
                'total_pnl': 0.0,
            }
        items[sec]['unrealized_pnl'] += float(d['unrealized_pnl'] or 0)
        items[sec]['realized_pnl'] += float(d['realized_pnl'] or 0)
        items[sec]['total_pnl'] += float(d['total_pnl'] or 0)
    out = [{
        'sector': k,
        'unrealized_pnl': float(v['unrealized_pnl']),
        'realized_pnl': float(v['realized_pnl']),
        'total_pnl': float(v['total_pnl']),
    } for k, v in items.items()]
    out.sort(key=lambda x: float(x['total_pnl']), reverse=True)
    return out

