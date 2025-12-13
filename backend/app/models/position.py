from ..extensions import db
from .base import Base
from datetime import datetime
import uuid


class Position(Base):
    __tablename__ = 'positions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    portfolio_id = db.Column(db.String(36), db.ForeignKey('portfolios.id'), nullable=False, index=True)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    exchange = db.Column(db.String(10), nullable=True)
    product_type = db.Column(db.Enum('DELIVERY', 'INTRADAY', 'OPTIONS', name='product_type_enum'), nullable=False, index=True)
    position_type = db.Column(db.Enum('LONG', 'SHORT', name='position_side_enum'), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    buy_quantity = db.Column(db.Integer, nullable=False, default=0)
    sell_quantity = db.Column(db.Integer, nullable=False, default=0)
    average_buy_price = db.Column(db.Numeric(precision=12, scale=2), nullable=False, default=0)
    average_sell_price = db.Column(db.Numeric(precision=12, scale=2), nullable=False, default=0)
    current_price = db.Column(db.Numeric(precision=12, scale=2), nullable=True, default=0)
    realized_pnl = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    unrealized_pnl = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    total_pnl = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    day_change = db.Column(db.Numeric(precision=12, scale=2), nullable=False, default=0)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)
    opened_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    
    # Option-specific fields
    strike_price = db.Column(db.Numeric(precision=10, scale=2), nullable=True)
    option_type = db.Column(db.String(10), nullable=True)  # 'CE' or 'PE'
    expiry_date = db.Column(db.Date, nullable=True)
    contract_symbol = db.Column(db.String(100), nullable=True)  # Full contract name like "NIFTY2621226200CE"

    __table_args__ = (
        db.Index('idx_position_user_symbol', 'user_id', 'symbol'),
        db.Index('idx_position_portfolio_symbol', 'portfolio_id', 'symbol'),
        db.Index('idx_position_contract', 'user_id', 'portfolio_id', 'symbol', 'strike_price', 'option_type'),
    )

    user = db.relationship('User', backref=db.backref('positions', lazy=True))
    portfolio = db.relationship('Portfolio', backref=db.backref('positions', lazy=True))

    def update_live_pnl(self, current_price):
        prev = float(self.current_price or 0)
        cp = float(current_price or 0)
        self.current_price = cp
        self.day_change = cp - prev
        net_qty = self.get_net_quantity()
        if net_qty >= 0:
            self.unrealized_pnl = (cp - float(self.average_buy_price or 0)) * net_qty
        else:
            self.unrealized_pnl = (float(self.average_sell_price or 0) - cp) * abs(net_qty)
        self.total_pnl = float(self.realized_pnl or 0) + float(self.unrealized_pnl or 0)
        self.quantity = net_qty
        self.last_updated = datetime.utcnow()

    def add_trade(self, quantity, price, side):
        q = int(quantity or 0)
        p = float(price or 0)
        s = str(side or '').upper()
        pre_net = self.get_net_quantity()
        if s == 'BUY':
            close_short_qty = min(q, max(0, int(self.sell_quantity or 0) - int(self.buy_quantity or 0)))
            self.realized_pnl = float(self.realized_pnl or 0) + (float(self.average_sell_price or 0) - p) * close_short_qty
            new_bq = int(self.buy_quantity or 0) + q
            if new_bq > 0:
                self.average_buy_price = (
                    (float(self.average_buy_price or 0) * int(self.buy_quantity or 0) + p * q) / new_bq
                )
            self.buy_quantity = new_bq
        elif s == 'SELL':
            close_long_qty = min(q, max(0, int(self.buy_quantity or 0) - int(self.sell_quantity or 0)))
            self.realized_pnl = float(self.realized_pnl or 0) + (p - float(self.average_buy_price or 0)) * close_long_qty
            
            # Use current values
            curr_sq = int(self.sell_quantity or 0)
            curr_avg = float(self.average_sell_price or 0)
            
            new_sq = curr_sq + q
            if new_sq > 0:
                # Calculate weighted average
                total_val = (curr_avg * curr_sq) + (p * q)
                self.average_sell_price = total_val / new_sq
                print(f"[POSITION] Added SELL trade. Qty: {q} @ {p}. New Avg Sell: {self.average_sell_price} (prev: {curr_avg})")
            
            self.sell_quantity = new_sq
        else:
            raise ValueError('side must be BUY or SELL')
        net = self.get_net_quantity()
        self.quantity = net
        now = datetime.utcnow()
        if pre_net == 0 and net != 0 and not self.opened_at:
            self.opened_at = now
        if net == 0:
            self.closed_at = now
        else:
            self.closed_at = None
        self.last_updated = now

    def get_net_quantity(self):
        return int(self.buy_quantity or 0) - int(self.sell_quantity or 0)

    def is_closed(self):
        return self.get_net_quantity() == 0

    def to_dict(self):
        net_qty = self.get_net_quantity()
        avg_buy = float(self.average_buy_price or 0)
        avg_sell = float(self.average_sell_price or 0)
        current = float(self.current_price or 0)
        
        # Calculate invested amount and current value
        if net_qty > 0:  # LONG position
            invested_amount = avg_buy * net_qty
            current_value = current * net_qty
            avg_price = avg_buy
        elif net_qty < 0:  # SHORT position
            invested_amount = avg_sell * abs(net_qty)
            current_value = current * abs(net_qty)
            avg_price = avg_sell
        else:  # Closed position
            invested_amount = 0
            current_value = 0
            avg_price = avg_buy if avg_buy > 0 else avg_sell
        
        # Calculate percentages
        pnl_percent = 0.0
        if invested_amount > 0:
            pnl_percent = (float(self.total_pnl or 0) / invested_amount) * 100
        
        return_percent = pnl_percent
        
        day_change_percent = 0.0
        if current > 0 and avg_price > 0:
            day_change_percent = ((current - avg_price) / avg_price) * 100
        
        unrealized_pnl_percent = 0.0
        if current_value > 0:
            unrealized_pnl_percent = (float(self.unrealized_pnl or 0) / current_value) * 100
        
        # Calculate risk metrics
        margin_utilization = 0.0
        risk_score = min(100, abs(day_change_percent) * 2 + abs(pnl_percent))
        
        # ✅ FORMAT OPTIONS LIKE PROFESSIONAL BROKERS: NIFTY 26 MAR 25000 CE
        display_symbol = self.symbol
        is_option = self.option_type and self.strike_price and self.expiry_date
        
        if is_option:
            # Format: "NIFTY 26 MAR 25000 CE" (Spaced format for readability)
            from datetime import datetime
            if isinstance(self.expiry_date, str):
                exp_date = datetime.strptime(self.expiry_date, '%Y-%m-%d').date()
            else:
                exp_date = self.expiry_date
            
            # Expiry: 26 MAR
            day = f"{exp_date.day:02d}"
            month = exp_date.strftime('%b').upper()[:3]
            
            # Strike: no decimals
            strike = float(self.strike_price)
            strike_str = str(int(strike)) if strike.is_integer() else str(strike).replace('.', '')
            
            # Combined: "NIFTY 26 MAR 25000 CE"
            display_symbol = f"{self.symbol} {day} {month} {strike_str} {self.option_type}"
        
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'portfolio_id': self.portfolio_id,
            'symbol': self.symbol,
            'display_symbol': display_symbol,  # ✅ Formatted for display
            'exchange': self.exchange or 'NSE',
            'segment': 'NFO' if is_option else 'EQ',
            'instrument_type': 'OPTIONS' if is_option else 'EQUITY',
            'product_type': self.product_type,
            'position_type': self.position_type,
            'quantity': net_qty,
            'net_quantity': net_qty,
            'buy_quantity': int(self.buy_quantity or 0),
            'sell_quantity': int(self.sell_quantity or 0),
            'average_buy_price': avg_buy,
            'average_sell_price': avg_sell,
            'current_price': current,
            'day_high': current * 1.02,
            'day_low': current * 0.98,
            'realized_pnl': float(self.realized_pnl or 0),
            'unrealized_pnl': float(self.unrealized_pnl or 0),
            'total_pnl': float(self.total_pnl or 0),
            'pnl_percent': pnl_percent,
            'day_change': float(self.day_change or 0),
            'day_change_percent': day_change_percent,
            'invested_amount': invested_amount,
            'current_value': current_value,
            'return_percent': return_percent,
            'margin_used': invested_amount * 0.2,
            'margin_required': invested_amount * 0.2,
            'leverage': 5.0 if self.product_type == 'INTRADAY' else 1.0,
            'unrealized_pnl_percent': unrealized_pnl_percent,
            'breakeven_price': avg_price,
            'invested_value': invested_amount,
            'risk_metrics': {
                'risk_score': risk_score,
                'margin_utilization': margin_utilization,
                'position_value': abs(current_value),
                'daily_change': float(self.day_change or 0),
                'daily_change_percent': day_change_percent,
            },
            'last_updated': self.last_updated.isoformat() if self.last_updated else None,
            'opened_at': self.opened_at.isoformat() if self.opened_at else None,
            'closed_at': self.closed_at.isoformat() if self.closed_at else None,
            'is_closed': self.is_closed(),
            'last_price_update': self.last_updated.isoformat() if self.last_updated else None,
        }
        
        # ✅ ADD OPTION-SPECIFIC FIELDS
        if is_option:
            result.update({
                'strike_price': float(self.strike_price),
                'option_type': self.option_type,
                'expiry_date': self.expiry_date.isoformat() if self.expiry_date else None,
                'contract_symbol': self.contract_symbol or display_symbol,
                'lot_size': 1,  # Can be enhanced later
            })
        
        return result

