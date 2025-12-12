from ..extensions import db
from ..models import User, Portfolio
from ..models.option import OptionContract, OptionHolding
from ..models.option_order import OptionOrder
from .nse_service import NseService
from datetime import datetime, date


class OptionService:
    def _get_or_create_main_portfolio(self, user_id):
        p = Portfolio.query.filter_by(user_id=user_id, portfolio_name='Main Portfolio').first()
        if not p:
            u = User.query.get(user_id)
            p = Portfolio(
                id=str(__import__('uuid').uuid4()),
                user_id=user_id,
                portfolio_name='Main Portfolio',
                cash_balance=float(u.starting_balance or 0.0),
                total_invested=0.0,
                total_value=float(u.starting_balance or 0.0),
                total_pnl=0.0,
                today_pnl=0.0,
            )
            db.session.add(p)
            db.session.commit()
        return p

    def _default_lot_size(self, underlying):
        s = str(underlying).upper().replace(' ', '')
        if s in ('NIFTY', 'NIFTY50', 'NIFTY_50'):
            return 50
        if s in ('BANKNIFTY', 'NIFTYBANK'):
            return 15
        return 1

    def _parse_contract_symbol(self, cs):
        import re
        cs = str(cs).upper()
        m = re.match(r"^([A-Z]+)(\d{2})([A-Z]{3})(\d+)(CE|PE)$", cs)
        if not m:
            return None
        underlying = m.group(1)
        yy = int(m.group(2))
        mon_str = m.group(3)
        strike = float(m.group(4))
        typ = m.group(5)
        mon_map = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
        mm = mon_map.get(mon_str)
        if not mm:
            return None
        y = 2000 + yy
        if mm == 12:
            last = date(y + 1, 1, 1) - __import__('datetime').timedelta(days=1)
        else:
            last = date(y, mm + 1, 1) - __import__('datetime').timedelta(days=1)
        off = (last.weekday() - 3) % 7
        expiry = last - __import__('datetime').timedelta(days=off)
        return {'underlying': underlying, 'expiry_date': expiry, 'strike': strike, 'type': typ}

    def _ensure_contract(self, contract_symbol):
        c = OptionContract.query.filter_by(contract_symbol=contract_symbol).first()
        if c:
            return c
        p = self._parse_contract_symbol(contract_symbol)
        if not p:
            return None
        svc = NseService()
        details = svc.get_option_contract_details(contract_symbol) or {}
        greeks = svc.get_option_greeks(contract_symbol) or {}
        lot_size = self._default_lot_size(p['underlying'])
        c = OptionContract(
            id=str(__import__('uuid').uuid4()),
            symbol=p['underlying'],
            strike_price=p['strike'],
            expiry_date=p['expiry_date'],
            option_type=p['type'],
            contract_symbol=contract_symbol,
            lot_size=lot_size,
            premium=details.get('premium'),
            open_interest=details.get('oi'),
            implied_volatility=(greeks.get('iv') if isinstance(greeks, dict) else None),
            delta=(greeks.get('delta') if isinstance(greeks, dict) else None),
            gamma=(greeks.get('gamma') if isinstance(greeks, dict) else None),
            theta=(greeks.get('theta') if isinstance(greeks, dict) else None),
            vega=(greeks.get('vega') if isinstance(greeks, dict) else None),
        )
        db.session.add(c)
        db.session.commit()
        return c

    def validate_option_trade(self, user_id, contract, position_type, num_lots):
        p = self._get_or_create_main_portfolio(user_id)
        svc = NseService()
        c = contract if isinstance(contract, OptionContract) else self._ensure_contract(str(contract))
        if not c:
            return {'allowed': False, 'reason': 'invalid_contract'}
        if c.expiry_date < date.today():
            return {'allowed': False, 'reason': 'expired_contract'}
        lot = int(c.lot_size or self._default_lot_size(c.symbol))
        nl = int(num_lots or 0)
        if nl <= 0:
            return {'allowed': False, 'reason': 'invalid_lot_count'}
        details = svc.get_option_contract_details(c.contract_symbol) or {}
        premium = float(details.get('premium') or c.premium or 0)
        if position_type == 'LONG':
            cost = premium * lot * nl
            if p.cash_balance < cost:
                return {'allowed': False, 'reason': 'insufficient_cash', 'required': cost}
            return {'allowed': True, 'required': cost}
        else:
            md = {'premium': premium, 'lot_size': lot, 'num_lots': nl}
            m = svc.calculate_option_margin(md, 'SHORT')
            if p.cash_balance < m:
                return {'allowed': False, 'reason': 'insufficient_margin', 'required': m}
            return {'allowed': True, 'required': m}

    def execute_option_buy(self, user_id, contract_symbol, num_lots):
        p = self._get_or_create_main_portfolio(user_id)
        c = self._ensure_contract(contract_symbol)
        if not c:
            raise ValueError('invalid_contract')
        svc = NseService()
        details = svc.get_option_contract_details(contract_symbol) or {}
        premium = float(details.get('premium') or c.premium or 0)
        lot = int(c.lot_size or self._default_lot_size(c.symbol))
        nl = int(num_lots)
        total = premium * lot * nl
        if p.cash_balance < total:
            raise ValueError('insufficient_cash')
        p.cash_balance = float(p.cash_balance) - total
        db.session.add(p)
        h = OptionHolding(
            id=str(__import__('uuid').uuid4()),
            portfolio_id=p.id,
            option_contract_id=c.id,
            quantity=nl,
            average_buy_premium=premium,
            current_premium=premium,
            position_type='LONG',
            invested_value=total,
            current_value=total,
            pnl=0,
            margin_required=None,
            first_bought_at=datetime.utcnow(),
        )
        db.session.add(h)
        o = OptionOrder(
            id=str(__import__('uuid').uuid4()),
            option_contract_id=c.id,
            portfolio_id=p.id,
            contract_symbol=contract_symbol,
            strike_price=c.strike_price,
            expiry_date=c.expiry_date,
            option_type=c.option_type,
            lot_size=lot,
            premium=premium,
            position_type='LONG',
            num_lots=nl,
            margin_blocked=None,
            total_value=total,
            status='EXECUTED',
            placed_at=datetime.utcnow(),
            executed_at=datetime.utcnow(),
        )
        db.session.add(o)
        db.session.commit()
        return {'order_id': o.id, 'holding_id': h.id, 'cash_balance': p.cash_balance, 'total_value': total}

    def execute_option_sell(self, user_id, contract_symbol, num_lots):
        p = self._get_or_create_main_portfolio(user_id)
        c = self._ensure_contract(contract_symbol)
        if not c:
            raise ValueError('invalid_contract')
        svc = NseService()
        details = svc.get_option_contract_details(contract_symbol) or {}
        premium = float(details.get('premium') or c.premium or 0)
        lot = int(c.lot_size or self._default_lot_size(c.symbol))
        nl = int(num_lots)
        md = {'premium': premium, 'lot_size': lot, 'num_lots': nl, 'spot': None}
        margin = float(svc.calculate_option_margin(md, 'SHORT') or 0)
        if p.cash_balance < margin:
            raise ValueError('insufficient_margin')
        p.cash_balance = float(p.cash_balance) - margin
        db.session.add(p)
        h = OptionHolding(
            id=str(__import__('uuid').uuid4()),
            portfolio_id=p.id,
            option_contract_id=c.id,
            quantity=nl,
            average_buy_premium=premium,
            current_premium=premium,
            position_type='SHORT',
            invested_value=margin,
            current_value=margin,
            pnl=0,
            margin_required=margin,
            first_bought_at=datetime.utcnow(),
        )
        db.session.add(h)
        o = OptionOrder(
            id=str(__import__('uuid').uuid4()),
            option_contract_id=c.id,
            portfolio_id=p.id,
            contract_symbol=contract_symbol,
            strike_price=c.strike_price,
            expiry_date=c.expiry_date,
            option_type=c.option_type,
            lot_size=lot,
            premium=premium,
            position_type='SHORT',
            num_lots=nl,
            margin_blocked=margin,
            total_value=margin,
            status='EXECUTED',
            placed_at=datetime.utcnow(),
            executed_at=datetime.utcnow(),
        )
        db.session.add(o)
        db.session.commit()
        return {'order_id': o.id, 'holding_id': h.id, 'cash_balance': p.cash_balance, 'margin_blocked': margin}

    def calculate_option_pnl(self, holding, current_premium):
        c = OptionContract.query.get(holding.option_contract_id)
        lot = int(c.lot_size or self._default_lot_size(c.symbol))
        nl = int(holding.quantity or 0)
        avg = float(holding.average_buy_premium or 0)
        cur = float(current_premium or 0)
        if holding.position_type == 'LONG':
            return (cur - avg) * lot * nl
        else:
            return (avg - cur) * lot * nl

    def square_off_position(self, user_id, holding_id):
        h = OptionHolding.query.get(holding_id)
        if not h:
            raise ValueError('holding_not_found')
        p = Portfolio.query.filter_by(id=h.portfolio_id, user_id=user_id).first()
        if not p:
            raise ValueError('portfolio_not_found')
        c = OptionContract.query.get(h.option_contract_id)
        svc = NseService()
        details = svc.get_option_contract_details(c.contract_symbol) or {}
        cur = float(details.get('premium') or h.current_premium or 0)
        pnl = self.calculate_option_pnl(h, cur)
        lot = int(c.lot_size or self._default_lot_size(c.symbol))
        nl = int(h.quantity or 0)
        amt = cur * lot * nl
        if h.position_type == 'LONG':
            p.cash_balance = float(p.cash_balance) + amt
        else:
            p.cash_balance = float(p.cash_balance) + float(h.margin_required or 0) - amt
        db.session.add(p)
        o = OptionOrder(
            id=str(__import__('uuid').uuid4()),
            option_contract_id=c.id,
            portfolio_id=p.id,
            contract_symbol=c.contract_symbol,
            strike_price=c.strike_price,
            expiry_date=c.expiry_date,
            option_type=c.option_type,
            lot_size=lot,
            premium=cur,
            position_type=h.position_type,
            num_lots=nl,
            margin_blocked=(h.margin_required if h.position_type == 'SHORT' else None),
            total_value=amt,
            status='EXECUTED',
            placed_at=datetime.utcnow(),
            executed_at=datetime.utcnow(),
        )
        db.session.add(o)
        db.session.delete(h)
        db.session.commit()
        return {'order_id': o.id, 'realized_pnl': pnl, 'cash_balance': p.cash_balance}

    def handle_option_expiry(self):
        today = date.today()
        q = db.session.query(OptionHolding).join(OptionContract, OptionHolding.option_contract_id == OptionContract.id).filter(OptionContract.expiry_date <= today).all()
        svc = NseService()
        for h in q:
            c = OptionContract.query.get(h.option_contract_id)
            under = str(c.symbol).upper()
            uq = svc.get_quote(under) or {}
            S = float(uq.get('lastPrice') or uq.get('currentPrice') or 0) or 0
            lot = int(c.lot_size or self._default_lot_size(c.symbol))
            nl = int(h.quantity or 0)
            intrinsic = 0.0
            if c.option_type == 'CE':
                intrinsic = max(0.0, float(S) - float(c.strike_price))
            else:
                intrinsic = max(0.0, float(c.strike_price) - float(S))
            p = Portfolio.query.get(h.portfolio_id)
            amt = intrinsic * lot * nl
            pnl = self.calculate_option_pnl(h, intrinsic)
            if h.position_type == 'LONG':
                p.cash_balance = float(p.cash_balance) + amt
            else:
                p.cash_balance = float(p.cash_balance) + float(h.margin_required or 0) - amt
            db.session.add(p)
            o = OptionOrder(
                id=str(__import__('uuid').uuid4()),
                option_contract_id=c.id,
                portfolio_id=p.id,
                contract_symbol=c.contract_symbol,
                strike_price=c.strike_price,
                expiry_date=c.expiry_date,
                option_type=c.option_type,
                lot_size=lot,
                premium=intrinsic,
                position_type=h.position_type,
                num_lots=nl,
                margin_blocked=(h.margin_required if h.position_type == 'SHORT' else None),
                total_value=amt,
                status='SETTLED',
                placed_at=datetime.utcnow(),
                executed_at=datetime.utcnow(),
            )
            db.session.add(o)
            db.session.delete(h)
        db.session.commit()


option_service = OptionService()

