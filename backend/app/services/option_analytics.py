from ..extensions import db
from ..models import Portfolio
from ..models.option import OptionHolding, OptionContract
from datetime import datetime


class OptionAnalytics:
    def _get_user_portfolios(self, user_id):
        return Portfolio.query.filter_by(user_id=user_id).all()

    def calculate_portfolio_greeks(self, user_id):
        pfs = self._get_user_portfolios(user_id)
        pids = [p.id for p in pfs]
        q = OptionHolding.query.filter(OptionHolding.portfolio_id.in_(pids)).all() if pids else []
        total_delta = 0.0
        total_gamma = 0.0
        total_theta = 0.0
        total_vega = 0.0
        for h in q:
            c = OptionContract.query.get(h.option_contract_id)
            if not c:
                continue
            m = int(c.lot_size or 0) * int(h.quantity or 0)
            s = 1 if h.position_type == 'LONG' else -1
            total_delta += s * float(c.delta or 0.0) * m
            total_gamma += s * float(c.gamma or 0.0) * m
            total_theta += s * float(c.theta or 0.0) * m
            total_vega += s * float(c.vega or 0.0) * m
        return {
            'delta': float(total_delta),
            'gamma': float(total_gamma),
            'theta': float(total_theta),
            'vega': float(total_vega),
        }

    def calculate_margin_utilization(self, user_id):
        pfs = self._get_user_portfolios(user_id)
        pids = [p.id for p in pfs]
        q = OptionHolding.query.filter(OptionHolding.portfolio_id.in_(pids)).all() if pids else []
        blocked = sum(float(h.margin_required or 0.0) for h in q)
        cash = sum(float(p.cash_balance or 0.0) for p in pfs)
        denom = cash + blocked
        pct = float((blocked / denom) * 100.0) if denom > 0 else 0.0
        return {'blocked': float(blocked), 'available': float(cash), 'utilization_pct': float(pct)}

    def assess_option_risk_level(self, user_id):
        pfs = self._get_user_portfolios(user_id)
        pids = [p.id for p in pfs]
        q = OptionHolding.query.filter(OptionHolding.portfolio_id.in_(pids)).all() if pids else []
        if not q:
            return {'score': 1.0, 'level': 'Low', 'details': {}}
        greeks = self.calculate_portfolio_greeks(user_id)
        net_delta = abs(float(greeks['delta']))
        gamma_risk = abs(float(greeks['gamma']))
        theta_risk = abs(float(greeks['theta']))
        vega_risk = abs(float(greeks['vega']))
        days_to_expiry = []
        for h in q:
            c = OptionContract.query.get(h.option_contract_id)
            if not c:
                continue
            try:
                dt = c.expiry_date if isinstance(c.expiry_date, datetime) else datetime.fromisoformat(str(c.expiry_date))
                dte = max(0, (dt - datetime.utcnow()).days)
                days_to_expiry.append(dte)
            except Exception:
                pass
        min_dte = min(days_to_expiry) if days_to_expiry else 0
        delta_n = min(10.0, net_delta / 100.0)
        gamma_n = min(10.0, gamma_risk / 10.0)
        theta_n = min(10.0, theta_risk / 1000.0)
        vega_n = min(10.0, vega_risk / 1000.0)
        dte_n = 10.0 if min_dte <= 3 else (7.0 if min_dte <= 7 else (3.0 if min_dte <= 14 else 1.0))
        score = float(min(10.0, max(1.0, 0.25 * delta_n + 0.25 * gamma_n + 0.2 * theta_n + 0.2 * vega_n + 0.1 * dte_n)))
        level = 'Low'
        if score >= 8.0:
            level = 'Very High'
        elif score >= 6.0:
            level = 'High'
        elif score >= 3.0:
            level = 'Medium'
        details = {
            'net_delta': float(net_delta),
            'gamma': float(gamma_risk),
            'theta': float(theta_risk),
            'vega': float(vega_risk),
            'min_days_to_expiry': int(min_dte),
        }
        return {'score': score, 'level': level, 'details': details}


option_analytics = OptionAnalytics()

