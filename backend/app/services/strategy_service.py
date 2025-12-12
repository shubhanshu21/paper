from ..extensions import db
from ..models import Portfolio, Holding
from ..models.option import OptionContract, OptionHolding
from ..models.option_order import OptionOrder
from .nse_service import NseService
from .option_service import OptionService
from datetime import datetime
import uuid


class StrategyService:
    def __init__(self):
        self.option_service = OptionService()
        self.svc = NseService()

    def _get_or_create_main_portfolio(self, user_id):
        p = Portfolio.query.filter_by(user_id=user_id, portfolio_name='Main Portfolio').first()
        if not p:
            p = Portfolio(
                id=str(uuid.uuid4()),
                user_id=user_id,
                portfolio_name='Main Portfolio',
                cash_balance=100000.0,
                total_invested=0.0,
                total_value=100000.0,
                total_pnl=0.0,
                today_pnl=0.0,
            )
            db.session.add(p)
            db.session.commit()
        return p

    def available_strategies(self):
        return [
            {'name': 'Long Call', 'code': 'LONG_CALL', 'description': 'Buy 1 call'},
            {'name': 'Long Put', 'code': 'LONG_PUT', 'description': 'Buy 1 put'},
            {'name': 'Naked Call', 'code': 'NAKED_CALL', 'description': 'Sell 1 call (uncovered)'},
            {'name': 'Naked Put', 'code': 'NAKED_PUT', 'description': 'Sell 1 put (uncovered)'},
            {'name': 'Covered Call', 'code': 'COVERED_CALL', 'description': 'Hold stock + Sell call'},
            {'name': 'Protective Put', 'code': 'PROTECTIVE_PUT', 'description': 'Hold stock + Buy put'},
            {'name': 'Bull Call Spread', 'code': 'BULL_CALL_SPREAD', 'description': 'Buy lower call + Sell higher call'},
            {'name': 'Bear Put Spread', 'code': 'BEAR_PUT_SPREAD', 'description': 'Buy higher put + Sell lower put'},
            {'name': 'Long Straddle', 'code': 'LONG_STRADDLE', 'description': 'Buy ATM call + Buy ATM put'},
            {'name': 'Short Straddle', 'code': 'SHORT_STRADDLE', 'description': 'Sell ATM call + Sell ATM put'},
            {'name': 'Long Strangle', 'code': 'LONG_STRANGLE', 'description': 'Buy OTM call + Buy OTM put'},
            {'name': 'Short Strangle', 'code': 'SHORT_STRANGLE', 'description': 'Sell OTM call + Sell OTM put'},
            {'name': 'Iron Condor', 'code': 'IRON_CONDOR', 'description': 'Sell OTM call/put + Buy farther OTM call/put'},
            {'name': 'Iron Butterfly', 'code': 'IRON_BUTTERFLY', 'description': 'Sell ATM Straddle + Buy Wings'},
            {'name': 'Long Call Butterfly', 'code': 'LONG_CALL_BUTTERFLY', 'description': 'Buy wings + Sell 2x body (Calls)'},
            {'name': 'Long Put Butterfly', 'code': 'LONG_PUT_BUTTERFLY', 'description': 'Buy wings + Sell 2x body (Puts)'},
            {'name': 'Call Ratio Spread', 'code': 'CALL_RATIO_SPREAD', 'description': 'Buy ATM Call + Sell 2 OTM Calls'},
            {'name': 'Put Ratio Spread', 'code': 'PUT_RATIO_SPREAD', 'description': 'Buy ATM Put + Sell 2 OTM Puts'},
            {'name': 'Short Guts', 'code': 'SHORT_GUTS', 'description': 'Sell ITM Call + Sell ITM Put'},
        ]

    # ... _atm_strike and helpers remain same ...

    def create_strategy(self, user_id, strategy_name, params):
        p = self._get_or_create_main_portfolio(user_id)
        symbol = params.get('symbol')
        num_lots = int(params.get('num_lots') or 1)
        expiry = params.get('expiry_date')
        if not symbol:
            raise ValueError('symbol required')
        expiries = self.svc.get_expiry_dates(symbol) or []
        use_exp = expiry or (expiries[0] if expiries else None)
        if not use_exp:
            raise ValueError('expiry not available')
        strikes = params.get('strikes') or {}

        legs = []
        sn = str(strategy_name).upper().replace(' ', '_')

        if sn == 'LONG_CALL':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'CE')
            legs.append(('LONG', c))
        elif sn == 'LONG_PUT':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'PE')
            legs.append(('LONG', c))
        elif sn == 'NAKED_CALL':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'CE')
            legs.append(('SHORT', c))
        elif sn == 'NAKED_PUT':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'PE')
            legs.append(('SHORT', c))
        elif sn == 'COVERED_CALL':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'CE')
            req_qty = (int(c.lot_size or self.option_service._default_lot_size(symbol)) * num_lots)
            eq = Holding.query.filter_by(portfolio_id=p.id, symbol=symbol).first()
            if not eq or float(eq.quantity or 0) < req_qty:
                raise ValueError('insufficient_underlying_holding')
            legs.append(('SHORT', c))
        elif sn == 'PROTECTIVE_PUT':
            K = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c = self._ensure_contract(symbol, use_exp, K, 'PE')
            req_qty = (int(c.lot_size or self.option_service._default_lot_size(symbol)) * num_lots)
            eq = Holding.query.filter_by(portfolio_id=p.id, symbol=symbol).first()
            if not eq or float(eq.quantity or 0) < req_qty:
                raise ValueError('insufficient_underlying_holding')
            legs.append(('LONG', c))
        elif sn == 'BULL_CALL_SPREAD':
            lower = strikes.get('lower')
            higher = strikes.get('higher')
            if not lower or not higher: raise ValueError('invalid_strikes')
            c_buy = self._ensure_contract(symbol, use_exp, lower, 'CE')
            c_sell = self._ensure_contract(symbol, use_exp, higher, 'CE')
            legs.extend([('LONG', c_buy), ('SHORT', c_sell)])
        elif sn == 'BEAR_PUT_SPREAD':
            higher = strikes.get('higher')
            lower = strikes.get('lower')
            if not lower or not higher: raise ValueError('invalid_strikes')
            c_buy = self._ensure_contract(symbol, use_exp, higher, 'PE')
            c_sell = self._ensure_contract(symbol, use_exp, lower, 'PE')
            legs.extend([('LONG', c_buy), ('SHORT', c_sell)])
        elif sn == 'LONG_STRADDLE':
            atm = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c_call = self._ensure_contract(symbol, use_exp, atm, 'CE')
            c_put = self._ensure_contract(symbol, use_exp, atm, 'PE')
            legs.extend([('LONG', c_call), ('LONG', c_put)])
        elif sn == 'SHORT_STRADDLE':
            atm = strikes.get('strike') or self._atm_strike(symbol, use_exp)
            c_call = self._ensure_contract(symbol, use_exp, atm, 'CE')
            c_put = self._ensure_contract(symbol, use_exp, atm, 'PE')
            legs.extend([('SHORT', c_call), ('SHORT', c_put)])
        elif sn == 'LONG_STRANGLE':
            put_k = strikes.get('put_strike')
            call_k = strikes.get('call_strike')
            if not put_k or not call_k: raise ValueError('invalid_strikes')
            c_call = self._ensure_contract(symbol, use_exp, call_k, 'CE')
            c_put = self._ensure_contract(symbol, use_exp, put_k, 'PE')
            legs.extend([('LONG', c_call), ('LONG', c_put)])
        elif sn == 'SHORT_STRANGLE':
            put_k = strikes.get('put_strike')
            call_k = strikes.get('call_strike')
            if not put_k or not call_k: raise ValueError('invalid_strikes')
            c_call = self._ensure_contract(symbol, use_exp, call_k, 'CE')
            c_put = self._ensure_contract(symbol, use_exp, put_k, 'PE')
            legs.extend([('SHORT', c_call), ('SHORT', c_put)])
        elif sn == 'IRON_CONDOR':
            if not all(k in strikes for k in ('call_sell','call_buy','put_sell','put_buy')):
                raise ValueError('invalid_strikes_iron_condor')
            c_call_sell = self._ensure_contract(symbol, use_exp, strikes['call_sell'], 'CE')
            c_call_buy = self._ensure_contract(symbol, use_exp, strikes['call_buy'], 'CE')
            c_put_sell = self._ensure_contract(symbol, use_exp, strikes['put_sell'], 'PE')
            c_put_buy = self._ensure_contract(symbol, use_exp, strikes['put_buy'], 'PE')
            legs.extend([('SHORT', c_call_sell), ('LONG', c_call_buy), ('SHORT', c_put_sell), ('LONG', c_put_buy)])
        elif sn == 'IRON_BUTTERFLY':
            # Sell Stradle (ATM), Buy Wings (OTM)
            atm = strikes.get('atm_strike')
            lower = strikes.get('lower_strike')
            upper = strikes.get('upper_strike')
            if not atm or not lower or not upper: raise ValueError('invalid_strikes')
            c_call_sell = self._ensure_contract(symbol, use_exp, atm, 'CE')
            c_put_sell = self._ensure_contract(symbol, use_exp, atm, 'PE')
            c_put_buy = self._ensure_contract(symbol, use_exp, lower, 'PE')
            c_call_buy = self._ensure_contract(symbol, use_exp, upper, 'CE')
            legs.extend([('SHORT', c_call_sell), ('SHORT', c_put_sell), ('LONG', c_put_buy), ('LONG', c_call_buy)])
        elif sn == 'LONG_CALL_BUTTERFLY':
             # Buy Lower, Sell 2 Middle, Buy Upper (All Calls)
            lower = strikes.get('lower')
            middle = strikes.get('middle')
            upper = strikes.get('upper')
            if not all([lower, middle, upper]): raise ValueError('invalid_strikes')
            c_low = self._ensure_contract(symbol, use_exp, lower, 'CE')
            c_mid = self._ensure_contract(symbol, use_exp, middle, 'CE')
            c_high = self._ensure_contract(symbol, use_exp, upper, 'CE')
            legs.extend([('LONG', c_low), ('SHORT', c_mid), ('SHORT', c_mid), ('LONG', c_high)]) 
        elif sn == 'CALL_RATIO_SPREAD':
            buy_k = strikes.get('buy_strike')
            sell_k = strikes.get('sell_strike')
            if not buy_k or not sell_k: raise ValueError('invalid_strikes')
            c_buy = self._ensure_contract(symbol, use_exp, buy_k, 'CE')
            c_sell = self._ensure_contract(symbol, use_exp, sell_k, 'CE')
            legs.extend([('LONG', c_buy), ('SHORT', c_sell), ('SHORT', c_sell)])
        elif sn == 'PUT_RATIO_SPREAD':
            buy_k = strikes.get('buy_strike')
            sell_k = strikes.get('sell_strike')
            if not buy_k or not sell_k: raise ValueError('invalid_strikes')
            c_buy = self._ensure_contract(symbol, use_exp, buy_k, 'PE')
            c_sell = self._ensure_contract(symbol, use_exp, sell_k, 'PE')
            legs.extend([('LONG', c_buy), ('SHORT', c_sell), ('SHORT', c_sell)])
        elif sn == 'SHORT_GUTS':
            # Sell ITM Call and ITM Put (Inner strikes)
            call_k = strikes.get('call_strike')
            put_k = strikes.get('put_strike')
            if not call_k or not put_k: raise ValueError('invalid_strikes')
            c_call = self._ensure_contract(symbol, use_exp, call_k, 'CE') # ITM Call (lower strike usually?) No, ITM Call is < Spot. ITM Put is > Spot.
            # Guts = Sell Call K1 (ITM) + Sell Put K2 (ITM). usually K1 < Spot < K2.
            # e.g. Spot 100. Sell Call 90 (ITM). Sell Put 110 (ITM).
            c_put = self._ensure_contract(symbol, use_exp, put_k, 'PE')
            legs.extend([('SHORT', c_call), ('SHORT', c_put)])
        else:
            raise ValueError('unknown_strategy')

        total_cost = 0.0
        total_margin = 0.0
        for pos_type, c in legs:
            cost, margin = self._leg_cost_margin(c, pos_type, num_lots)
            total_cost += cost
            total_margin += margin

        if float(p.cash_balance) < (total_cost + total_margin):
            raise ValueError('insufficient_funds')

        try:
            with db.session.begin():
                executed_legs = []
                for pos_type, c in legs:
                    executed_legs.append(self._create_leg(p, c, pos_type, num_lots))
            return {
                'strategy': sn,
                'symbol': symbol,
                'expiry_date': use_exp,
                'num_lots': num_lots,
                'total_cost': total_cost,
                'total_margin': total_margin,
                'cash_balance': float(p.cash_balance),
                'legs': executed_legs,
            }
        except Exception as e:
            db.session.rollback()
            raise e


strategy_service = StrategyService()

