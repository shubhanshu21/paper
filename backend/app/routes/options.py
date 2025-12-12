from flask import request
from flask_restx import Namespace, Resource, fields
from app.services.nse_service import NseService
from datetime import datetime
import math
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.utils.rate_limit import rate_limit_per_user
from app.models.option import OptionHolding, OptionContract
from app.models.option_order import OptionOrder
from app.models import Portfolio
from app.services.option_service import option_service
from app.services.strategy_service import strategy_service
from app.services.option_analytics import option_analytics

api = Namespace('options', description='Options data operations')

strike_leg_model = api.model('StrikeLeg', {
    'contract_symbol': fields.String,
    'premium': fields.Float,
    'change': fields.Float,
    'oi': fields.Integer,
    'volume': fields.Integer,
    'iv': fields.Float,
    'delta': fields.Float,
    'gamma': fields.Float,
    'theta': fields.Float,
    'vega': fields.Float,
})

strike_model = api.model('Strike', {
    'strike': fields.Float,
    'call': fields.Nested(strike_leg_model),
    'put': fields.Nested(strike_leg_model),
})

chain_response_model = api.model('OptionChainResponse', {
    'symbol': fields.String,
    'spot_price': fields.Float,
    'expiry_date': fields.String,
    'strikes': fields.List(fields.Nested(strike_model)),
})

contract_response_model = api.model('OptionContractDetail', {
    'contract_symbol': fields.String,
    'premium': fields.Float,
    'oi': fields.Integer,
    'volume': fields.Integer,
    'delta': fields.Float,
    'gamma': fields.Float,
    'theta': fields.Float,
    'vega': fields.Float,
    'strike_price': fields.Float,
    'expiry_date': fields.String,
    'option_type': fields.String,
})


def _month_code_from_iso(iso_date):
    try:
        dt = datetime.fromisoformat(iso_date)
    except ValueError:
        # Fallback for DD-Mon-YYYY
        dt = datetime.strptime(iso_date, '%d-%b-%Y')
    codes = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']
    return codes[dt.month - 1], dt.year % 100


def _format_contract_symbol(underlying, expiry_iso, strike, opt_type):
    mon, yy = _month_code_from_iso(expiry_iso)
    s = int(strike) if float(strike).is_integer() else strike
    return f"{str(underlying).upper().replace(' ', '')}{yy:02d}{mon}{s}{opt_type}"


def _default_spot(symbol):
    s = str(symbol).upper().replace(' ', '')
    if s in ('NIFTY', 'NIFTY50', 'NIFTY_50'):
        return 21000.0
    if s in ('BANKNIFTY', 'NIFTYBANK'):
        return 48000.0
    return 1000.0


def _bs_values(S, K, T, r, sigma, typ):
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        return {'premium': 0.0, 'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0}
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    Nd1 = 0.5 * (1 + math.erf(d1 / math.sqrt(2)))
    Nd2 = 0.5 * (1 + math.erf(d2 / math.sqrt(2)))
    pdf_d1 = math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi)
    if typ == 'CE':
        premium = S * Nd1 - K * math.exp(-r * T) * Nd2
        delta = Nd1
        theta = (-S * pdf_d1 * sigma / (2 * math.sqrt(T)) - r * K * math.exp(-r * T) * Nd2)
    else:
        Nnd1 = 1 - Nd1
        Nnd2 = 1 - Nd2
        premium = K * math.exp(-r * T) * Nnd2 - S * Nnd1
        delta = Nd1 - 1
        theta = (-S * pdf_d1 * sigma / (2 * math.sqrt(T)) + r * K * math.exp(-r * T) * Nnd2)
    gamma = pdf_d1 / (S * sigma * math.sqrt(T))
    vega = S * pdf_d1 * math.sqrt(T)
    return {
        'premium': float(premium),
        'delta': float(delta),
        'gamma': float(gamma),
        'theta': float(theta),
        'vega': float(vega),
    }


@api.route('/chain/<string:symbol>')
class OptionChain(Resource):
    @api.param('expiry_date', 'Expiry date (YYYY-MM-DD)', type=str, required=False)
    @api.marshal_with(chain_response_model, code=200)
    def get(self, symbol):
        expiry = request.args.get('expiry_date')
        svc = None
        try:
            svc = NseService()
        except Exception:
            svc = None
        expiries = svc.get_expiry_dates(symbol) if svc else []
        use_exp = expiry or (expiries[0] if expiries else None)
        q = svc.get_quote(symbol) if svc else None
        spot = None
        if isinstance(q, dict):
            spot = q.get('lastPrice') or q.get('currentPrice')
        chain_data = svc.get_option_chain(symbol, use_exp) if svc else {}
        chain = chain_data.get('strikes', []) if chain_data else []
        strikes = []
        for row in chain:
            strike = row.get('strike')
            ce = row.get('CE') or {}
            pe = row.get('PE') or {}
            call_leg = {
                'contract_symbol': _format_contract_symbol(symbol, use_exp, strike, 'CE') if use_exp and strike is not None else None,
                'premium': ce.get('premium'),
                'change': None,
                'oi': ce.get('oi'),
                'volume': None,
                'iv': ce.get('iv'),
                'delta': ce.get('delta'),
                'gamma': ce.get('gamma'),
                'theta': ce.get('theta'),
                'vega': ce.get('vega'),
            }
            put_leg = {
                'contract_symbol': _format_contract_symbol(symbol, use_exp, strike, 'PE') if use_exp and strike is not None else None,
                'premium': pe.get('premium'),
                'change': None,
                'oi': pe.get('oi'),
                'volume': None,
                'iv': pe.get('iv'),
                'delta': pe.get('delta'),
                'gamma': pe.get('gamma'),
                'theta': pe.get('theta'),
                'vega': pe.get('vega'),
            }
            strikes.append({'strike': float(strike) if strike is not None else None, 'call': call_leg, 'put': put_leg})
        return {
            'symbol': str(symbol).upper(),
            'spot_price': float(spot) if spot is not None else None,
            'expiry_date': use_exp,
            'strikes': strikes,
        }, 200




def _time_to_expiry(expiry_iso):
    dt = datetime.fromisoformat(expiry_iso)
    now = datetime.utcnow()
    rem = (dt - now).total_seconds()
    return max(0.0, rem / (365.0 * 24 * 3600))


@api.route('/expiries/<string:symbol>')
class OptionExpiries(Resource):
    def get(self, symbol):
        svc = None
        try:
            svc = NseService()
        except Exception:
            svc = None
        res = svc.get_expiry_dates(symbol) if svc else []
        return {'symbol': str(symbol).upper(), 'expiries': res}, 200

@api.route('/expired/<string:symbol>')
class ExpiredOptions(Resource):
    def get(self, symbol):
        svc = None
        try:
            svc = NseService()
        except Exception:
            svc = None
        expiry = request.args.get('expiry_date')
        data = svc.get_expired_options_data(symbol, expiry) if svc else []
        return {'symbol': str(symbol).upper(), 'expiry_date': expiry, 'data': data}, 200


def _parse_contract_symbol(cs):
    cs = str(cs).upper()
    import re
    m = re.match(r"^([A-Z]+)(\d{2})([A-Z]{3})(\d+)(CE|PE)$", cs)
    if not m:
        return None
    underlying = m.group(1)
    yy = int(m.group(2))
    mon_str = m.group(3)
    strike = float(m.group(4))
    opt_type = m.group(5)
    mon_map = {
        'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6,
        'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12,
    }
    mm = mon_map.get(mon_str)
    if not mm:
        return None
    year = 2000 + yy
    from datetime import date, timedelta
    if mm == 12:
        last = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last = date(year, mm + 1, 1) - timedelta(days=1)
    offset = (last.weekday() - 3) % 7
    expiry = last - timedelta(days=offset)
    return {'underlying': underlying, 'strike_price': strike, 'option_type': opt_type, 'expiry_date': expiry.isoformat()}


@api.route('/contract/<string:contract_symbol>')
class OptionContractDetail(Resource):
    @api.marshal_with(contract_response_model, code=200)
    def get(self, contract_symbol):
        svc = None
        try:
            svc = NseService()
        except Exception:
            svc = None
        details = svc.get_option_contract_details(contract_symbol) if svc else None
        greeks = svc.get_option_greeks(contract_symbol) if svc else None
        parsed = _parse_contract_symbol(contract_symbol)
        out = {
            'contract_symbol': contract_symbol,
            'premium': (details or {}).get('premium'),
            'oi': (details or {}).get('oi'),
            'volume': (details or {}).get('volume'),
            'delta': (greeks or {}).get('delta'),
            'gamma': (greeks or {}).get('gamma'),
            'theta': (greeks or {}).get('theta'),
            'vega': (greeks or {}).get('vega'),
            'strike_price': (parsed or {}).get('strike_price'),
            'expiry_date': (parsed or {}).get('expiry_date'),
            'option_type': (parsed or {}).get('option_type'),
        }
        return out, 200


@api.route('/buy')
class OptionBuy(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def post(self):
        data = request.get_json() or {}
        cs = str(data.get('contract_symbol') or '').strip().upper()
        nl = int(data.get('num_lots') or 0)
        if not cs or nl <= 0:
            return {'message': 'contract_symbol and num_lots required'}, 400
        uid = get_jwt_identity()
        try:
            c = option_service._ensure_contract(cs)
            v = option_service.validate_option_trade(uid, c, 'LONG', nl)
            if not v.get('allowed'):
                return {'message': v.get('reason', 'not_allowed'), 'required': v.get('required')}, 400
            res = option_service.execute_option_buy(uid, cs, nl)
            return {'order': res}, 200
        except Exception as e:
            return {'message': str(e)}, 400


@api.route('/sell')
class OptionSell(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def post(self):
        data = request.get_json() or {}
        cs = str(data.get('contract_symbol') or '').strip().upper()
        nl = int(data.get('num_lots') or 0)
        if not cs or nl <= 0:
            return {'message': 'contract_symbol and num_lots required'}, 400
        uid = get_jwt_identity()
        try:
            c = option_service._ensure_contract(cs)
            v = option_service.validate_option_trade(uid, c, 'SHORT', nl)
            if not v.get('allowed'):
                return {'message': v.get('reason', 'not_allowed'), 'required': v.get('required')}, 400
            res = option_service.execute_option_sell(uid, cs, nl)
            return {'order': res}, 200
        except Exception as e:
            return {'message': str(e)}, 400


@api.route('/square-off')
class OptionSquareOff(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def post(self):
        data = request.get_json() or {}
        hid = str(data.get('holding_id') or '').strip()
        if not hid:
            return {'message': 'holding_id required'}, 400
        uid = get_jwt_identity()
        try:
            res = option_service.square_off_position(uid, hid)
            return {'settlement': res}, 200
        except Exception as e:
            return {'message': str(e)}, 400


@api.route('/holdings')
class OptionHoldings(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        uid = get_jwt_identity()
        svc = NseService()
        portfolios = Portfolio.query.filter_by(user_id=uid).all()
        pids = [p.id for p in portfolios]
        q = OptionHolding.query.filter(OptionHolding.portfolio_id.in_(pids)).all() if pids else []
        long_list = []
        short_list = []
        for h in q:
            c = OptionContract.query.get(h.option_contract_id)
            det = svc.get_option_contract_details(c.contract_symbol) or {}
            cur = float(det.get('premium') or h.current_premium or 0)
            pnl = option_service.calculate_option_pnl(h, cur)
            item = {
                'holding_id': h.id,
                'contract_symbol': c.contract_symbol,
                'symbol': c.symbol,
                'strike_price': float(c.strike_price),
                'expiry_date': c.expiry_date.isoformat() if hasattr(c.expiry_date, 'isoformat') else str(c.expiry_date),
                'option_type': c.option_type,
                'lot_size': int(c.lot_size or 0),
                'num_lots': int(h.quantity or 0),
                'average_buy_premium': float(h.average_buy_premium or 0),
                'current_premium': cur,
                'pnl': float(pnl),
                'margin_required': float(h.margin_required or 0) if h.position_type == 'SHORT' else None,
                'position_type': h.position_type,
            }
            if h.position_type == 'LONG':
                long_list.append(item)
            else:
                short_list.append(item)
        return {'long': long_list, 'short': short_list}, 200


@api.route('/holdings/<string:contract_symbol>')
class OptionHoldingByContract(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self, contract_symbol):
        uid = get_jwt_identity()
        portfolios = Portfolio.query.filter_by(user_id=uid).all()
        pids = [p.id for p in portfolios]
        c = OptionContract.query.filter_by(contract_symbol=contract_symbol).first()
        if not c:
            return {'message': 'contract_not_found'}, 404
        h = OptionHolding.query.filter(OptionHolding.portfolio_id.in_(pids), OptionHolding.option_contract_id == c.id).first()
        if not h:
            return {'message': 'holding_not_found'}, 404
        svc = NseService()
        det = svc.get_option_contract_details(c.contract_symbol) or {}
        g = svc.get_option_greeks(c.contract_symbol) or {}
        cur = float(det.get('premium') or h.current_premium or 0)
        pnl = option_service.calculate_option_pnl(h, cur)
        dte = None
        try:
            dt = c.expiry_date if isinstance(c.expiry_date, datetime) else datetime.fromisoformat(str(c.expiry_date))
            dte = max(0, (dt - datetime.utcnow()).days)
        except Exception:
            dte = None
        return {
            'holding_id': h.id,
            'contract_symbol': c.contract_symbol,
            'symbol': c.symbol,
            'strike_price': float(c.strike_price),
            'expiry_date': c.expiry_date.isoformat() if hasattr(c.expiry_date, 'isoformat') else str(c.expiry_date),
            'option_type': c.option_type,
            'lot_size': int(c.lot_size or 0),
            'num_lots': int(h.quantity or 0),
            'average_buy_premium': float(h.average_buy_premium or 0),
            'current_premium': cur,
            'pnl': float(pnl),
            'delta': g.get('delta'),
            'gamma': g.get('gamma'),
            'theta': g.get('theta'),
            'vega': g.get('vega'),
            'days_to_expiry': dte,
            'position_type': h.position_type,
        }, 200


@api.route('/margin-required')
class OptionMargin(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        cs = request.args.get('contract_symbol', '').strip().upper()
        nl = int(request.args.get('num_lots', 0))
        if not cs or nl <= 0:
            return {'message': 'contract_symbol and num_lots required'}, 400
        svc = NseService()
        c = option_service._ensure_contract(cs)
        if not c:
            return {'message': 'invalid_contract'}, 400
        det = svc.get_option_contract_details(cs) or {}
        premium = float(det.get('premium') or c.premium or 0)
        lot = int(c.lot_size or 0)
        md = {'premium': premium, 'lot_size': lot, 'num_lots': nl, 'spot': None}
        margin = float(svc.calculate_option_margin(md, 'SHORT') or 0)
        return {'contract_symbol': cs, 'num_lots': nl, 'lot_size': lot, 'premium': premium, 'margin_required': margin}, 200


@api.route('/strategies')
class OptionStrategies(Resource):
    def get(self):
        return {'strategies': strategy_service.available_strategies()}, 200


@api.route('/strategies/execute')
class OptionStrategiesExecute(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=10, period=60)
    def post(self):
        data = request.get_json() or {}
        name = data.get('strategy_name')
        symbol = data.get('symbol')
        strikes = data.get('strikes') or {}
        num_lots = int(data.get('num_lots') or 1)
        expiry = data.get('expiry_date')
        if not name or not symbol:
            return {'message': 'strategy_name and symbol required'}, 400
        uid = get_jwt_identity()
        try:
            res = strategy_service.create_strategy(uid, name, {'symbol': symbol, 'strikes': strikes, 'num_lots': num_lots, 'expiry_date': expiry})
            return {'strategy': res}, 200
        except ValueError as e:
            return {'message': str(e)}, 400
        except Exception as e:
            return {'message': 'failed_to_execute'}, 500


@api.route('/risk-analysis')
class OptionRiskAnalysis(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def get(self):
        uid = get_jwt_identity()
        greeks = option_analytics.calculate_portfolio_greeks(uid)
        margin = option_analytics.calculate_margin_utilization(uid)
        risk = option_analytics.assess_option_risk_level(uid)
        recs = []
        if abs(greeks.get('delta', 0.0)) > 100.0:
            recs.append('Hedge delta exposure')
        if abs(greeks.get('gamma', 0.0)) > 10.0:
            recs.append('Reduce short gamma near expiry')
        if greeks.get('theta', 0.0) < -500.0:
            recs.append('Consider offsetting theta decay')
        if abs(greeks.get('vega', 0.0)) > 500.0:
            recs.append('Balance vega exposure')
        if margin.get('utilization_pct', 0.0) > 60.0:
            recs.append('Lower margin utilization')
        return {
            'portfolio_greeks': greeks,
            'margin_utilization': margin,
            'risk_score': risk.get('score'),
            'risk_level': risk.get('level'),
            'details': risk.get('details'),
            'recommendations': recs,
        }, 200


@api.route('/orders/active')
class OptionOrdersActive(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        uid = get_jwt_identity()
        portfolios = Portfolio.query.filter_by(user_id=uid).all()
        pids = [p.id for p in portfolios]
        if not pids:
            return {'orders': []}, 200
        q = OptionOrder.query.filter(OptionOrder.portfolio_id.in_(pids)).order_by(OptionOrder.placed_at.desc()).limit(50).all()
        out = []
        for o in q:
            out.append({
                'order_id': o.id,
                'contract_symbol': o.contract_symbol,
                'side': ('BUY' if o.position_type == 'LONG' else 'SELL'),
                'mode': 'LIMIT',
                'num_lots': int(o.num_lots or 0),
                'premium': float(o.premium or 0),
                'status': o.status,
                'created_at': (o.placed_at.isoformat() if hasattr(o.placed_at, 'isoformat') else str(o.placed_at)),
            })
        return {'orders': out}, 200


def _atm_strike_for_symbol(symbol, expiry_iso):
    svc = NseService()
    chain = svc.get_option_chain(symbol, expiry_iso) or []
    q = svc.get_quote(symbol) or {}
    spot_v = q.get('lastPrice') or q.get('currentPrice')
    try:
        spot = float(spot_v) if spot_v is not None else None
    except Exception:
        spot = None
    best = None
    best_diff = None
    if spot is None:
        return None
    for row in chain:
        k = float(row.get('strike') or 0)
        d = abs(k - spot)
        if best is None or d < best_diff:
            best = k
            best_diff = d
    return best


@api.route('/scanner')
class OptionScanner(Resource):
    def get(self):
        symbol = request.args.get('symbol', '').strip().upper() or 'NIFTY'
        min_iv = float(request.args.get('min_iv', 0) or 0)
        max_iv = float(request.args.get('max_iv', 1000) or 1000)
        min_oi = int(request.args.get('min_oi', 0) or 0)
        max_oi = int(request.args.get('max_oi', 10**9) or 10**9)
        min_volume = int(request.args.get('min_volume', 0) or 0)
        opt_type = request.args.get('option_type', 'BOTH').strip().upper()
        expiry = request.args.get('expiry_date')
        strike_range = int(request.args.get('strike_range', 0) or 0)

        svc = NseService()
        expiries = svc.get_expiry_dates(symbol) or []
        use_exp = expiry or (expiries[0] if expiries else None)
        q = OptionContract.query.filter_by(symbol=symbol)
        if use_exp:
            try:
                from datetime import datetime as dt
                exp_dt = dt.fromisoformat(use_exp)
                q = q.filter(OptionContract.expiry_date == exp_dt.date())
            except Exception:
                pass
        if opt_type in ('CE','PE'):
            q = q.filter(OptionContract.option_type == opt_type)
        q = q.filter(
            (OptionContract.implied_volatility.is_(None)) | (OptionContract.implied_volatility >= min_iv),
            (OptionContract.implied_volatility.is_(None)) | (OptionContract.implied_volatility <= max_iv),
            (OptionContract.open_interest.is_(None)) | (OptionContract.open_interest >= min_oi),
            (OptionContract.open_interest.is_(None)) | (OptionContract.open_interest <= max_oi),
        )
        contracts = q.all()
        atm = None
        if strike_range > 0:
            atm = _atm_strike_for_symbol(symbol, use_exp)
            su = str(symbol).upper()
            step = 50 if su in ('NIFTY','BANKNIFTY','FINNIFTY','MIDCPNIFTY') else 10
            min_k = atm - strike_range * step
            max_k = atm + strike_range * step
            contracts = [c for c in contracts if float(c.strike_price or 0) >= min_k and float(c.strike_price or 0) <= max_k]

        results = []
        for c in contracts:
            try:
                det = svc.get_option_contract_details(c.contract_symbol) or {}
                vol = det.get('volume')
                if vol is None:
                    vol = 0
                if vol < min_volume:
                    continue
                results.append({
                    'contract_symbol': c.contract_symbol,
                    'symbol': c.symbol,
                    'strike': float(c.strike_price),
                    'expiry_date': c.expiry_date.isoformat() if hasattr(c.expiry_date, 'isoformat') else str(c.expiry_date),
                    'option_type': c.option_type,
                    'iv': float(c.implied_volatility or 0),
                    'oi': int(c.open_interest or 0) if c.open_interest is not None else None,
                    'volume': int(vol),
                    'premium': float(c.premium or 0),
                    'spread': None,
                })
            except Exception:
                continue

        by_iv = sorted(results, key=lambda x: (x['iv'] if x['iv'] is not None else -1), reverse=True)
        by_oi = sorted(results, key=lambda x: (x['oi'] if x['oi'] is not None else -1), reverse=True)
        by_volume = sorted(results, key=lambda x: x['volume'], reverse=True)
        by_spread = sorted([r for r in results if r['spread'] is not None], key=lambda x: x['spread'])
        return {
            'symbol': symbol,
            'expiry_date': use_exp,
            'filters': {
                'min_iv': min_iv,
                'max_iv': max_iv,
                'min_oi': min_oi,
                'max_oi': max_oi,
                'min_volume': min_volume,
                'option_type': opt_type,
                'strike_range': strike_range,
            },
            'by_iv': by_iv,
            'by_oi': by_oi,
            'by_volume': by_volume,
            'by_spread': by_spread,
        }, 200


@api.route('/education/basics')
class OptionEducationBasics(Resource):
    def get(self):
        return {
            'what_are_options': 'Options are derivative contracts that give the buyer the right, but not the obligation, to buy or sell an underlying asset at a specified price on or before a specified date.',
            'call_vs_put': {
                'call': 'A call option gives the right to buy the underlying at the strike price.',
                'put': 'A put option gives the right to sell the underlying at the strike price.'
            },
            'key_terms': {
                'strike_price': 'The agreed price at which the underlying may be bought or sold.',
                'premium': 'The price paid by the option buyer to the seller for the contract.',
                'expiry': 'The last date on which the option can be exercised or will expire.'
            },
            'moneyness': {
                'ITM': 'In The Money: call when spot > strike, put when spot < strike.',
                'ATM': 'At The Money: strike is closest to current spot price.',
                'OTM': 'Out of The Money: call when spot < strike, put when spot > strike.'
            },
            'intrinsic_vs_extrinsic': {
                'intrinsic_value': 'Immediate exercise value: max(spot − strike, 0) for calls; max(strike − spot, 0) for puts.',
                'extrinsic_value': 'Time value and volatility value over intrinsic; decays as expiry approaches.'
            }
        }, 200


@api.route('/education/greeks')
class OptionEducationGreeks(Resource):
    def get(self):
        return {
            'greeks': [
                {
                    'name': 'Delta',
                    'meaning': 'Sensitivity of option price to changes in underlying price.',
                    'usage': 'Measure directional exposure; hedge by balancing long/short deltas.'
                },
                {
                    'name': 'Gamma',
                    'meaning': 'Rate of change of delta with respect to underlying price.',
                    'usage': 'Manage near‑expiry convexity; short gamma risks large moves.'
                },
                {
                    'name': 'Theta',
                    'meaning': 'Sensitivity of option price to the passage of time (time decay).',
                    'usage': 'Beneficial for sellers; buyers face decay especially near expiry.'
                },
                {
                    'name': 'Vega',
                    'meaning': 'Sensitivity of option price to changes in implied volatility.',
                    'usage': 'Use to express views on volatility; high vega positions react strongly to IV changes.'
                }
            ],
            'how_to_use': [
                'Neutralize delta to hedge directional risk for spreads and condors.',
                'Limit short gamma exposure close to expiry or around events.',
                'Use theta capture strategies when expecting range‑bound markets.',
                'Adjust vega exposure ahead of volatility events like earnings or policy decisions.'
            ]
        }, 200


@api.route('/education/strategies')
class OptionEducationStrategies(Resource):
    def get(self):
        return {
            'strategies': [
                {
                    'name': 'Long Call',
                    'description': 'Buy a call to gain upside exposure with limited risk.',
                    'when_to_use': 'Bullish view with expected strong move.',
                    'risk_reward': 'Risk limited to premium; upside theoretically unlimited.',
                    'example_trades': ['Buy ATM CE']
                },
                {
                    'name': 'Long Put',
                    'description': 'Buy a put to gain downside protection or bearish exposure.',
                    'when_to_use': 'Bearish view or hedge long stock.',
                    'risk_reward': 'Risk limited to premium; profit increases as price falls.',
                    'example_trades': ['Buy ATM PE']
                },
                {
                    'name': 'Covered Call',
                    'description': 'Hold stock and sell a call to generate income.',
                    'when_to_use': 'Mildly bullish/neutral; willing to sell stock at strike.',
                    'risk_reward': 'Upside capped at strike plus premium; downside risk is stock risk.',
                    'example_trades': ['Hold stock + Sell OTM CE']
                },
                {
                    'name': 'Protective Put',
                    'description': 'Hold stock and buy a put for downside protection.',
                    'when_to_use': 'Bullish long term with near‑term downside concern.',
                    'risk_reward': 'Limits downside; cost is put premium.',
                    'example_trades': ['Hold stock + Buy ATM/OTM PE']
                },
                {
                    'name': 'Bull Call Spread',
                    'description': 'Buy lower strike call and sell higher strike call.',
                    'when_to_use': 'Moderately bullish, expect limited upside.',
                    'risk_reward': 'Limited risk and limited reward.',
                    'example_trades': ['Buy ATM− CE + Sell ATM+ CE']
                },
                {
                    'name': 'Bear Put Spread',
                    'description': 'Buy higher strike put and sell lower strike put.',
                    'when_to_use': 'Moderately bearish, expect limited downside.',
                    'risk_reward': 'Limited risk and limited reward.',
                    'example_trades': ['Buy ATM+ PE + Sell ATM− PE']
                },
                {
                    'name': 'Long Straddle',
                    'description': 'Buy ATM call and ATM put.',
                    'when_to_use': 'Expect large move but unsure of direction.',
                    'risk_reward': 'High cost; profit if move exceeds combined premium.',
                    'example_trades': ['Buy ATM CE + Buy ATM PE']
                },
                {
                    'name': 'Long Strangle',
                    'description': 'Buy OTM call and OTM put.',
                    'when_to_use': 'Expect large move with lower upfront cost than straddle.',
                    'risk_reward': 'Lower cost; requires larger move to profit.',
                    'example_trades': ['Buy OTM CE + Buy OTM PE']
                },
                {
                    'name': 'Iron Condor',
                    'description': 'Sell an OTM call and put, buy farther OTM call and put.',
                    'when_to_use': 'Range‑bound view; target theta income.',
                    'risk_reward': 'Limited risk and limited reward; profits if price stays within short strikes.',
                    'example_trades': ['Sell OTM CE + Buy farther OTM CE + Sell OTM PE + Buy farther OTM PE']
                }
            ]
        }, 200
