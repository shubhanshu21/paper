from ..extensions import db
from .base import Base
from sqlalchemy.orm import validates
from datetime import datetime
import uuid


class OptionOrder(Base):
    __tablename__ = 'option_orders'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    option_contract_id = db.Column(db.String(36), db.ForeignKey('option_contracts.id'), nullable=True, index=True)
    portfolio_id = db.Column(db.String(36), db.ForeignKey('portfolios.id'), nullable=True, index=True)
    contract_symbol = db.Column(db.String(64), nullable=False, index=True)
    strike_price = db.Column(db.Numeric(precision=12, scale=2), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    option_type = db.Column(db.Enum('CE', 'PE', name='option_order_type'), nullable=False, index=True)
    lot_size = db.Column(db.Integer, nullable=False)
    premium = db.Column(db.Numeric(precision=12, scale=2), nullable=True)
    position_type = db.Column(db.Enum('LONG', 'SHORT', name='option_position_type'), nullable=False, index=True)
    num_lots = db.Column(db.Integer, nullable=False)
    margin_blocked = db.Column(db.Numeric(precision=15, scale=2), nullable=True)
    total_value = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    status = db.Column(db.String(20), default='PENDING', index=True)
    placed_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime, nullable=True)

    contract = db.relationship('OptionContract', backref=db.backref('orders', lazy=True))
    portfolio = db.relationship('Portfolio', backref=db.backref('option_orders', lazy=True))

    __table_args__ = (
        db.Index('idx_option_order_lookup', 'contract_symbol', 'expiry_date', 'strike_price', 'option_type'),
        db.Index('idx_option_order_position', 'position_type'),
        db.Index('idx_option_order_status', 'status'),
    )

    def _recalc_total_value(self):
        try:
            if self.position_type == 'LONG':
                p = self.premium or 0
                ls = int(self.lot_size or 0)
                nl = int(self.num_lots or 0)
                self.total_value = (p * ls * nl)
            else:
                m = self.margin_blocked or 0
                self.total_value = m
        except Exception:
            pass

    @validates('strike_price')
    def _validate_strike_price(self, key, value):
        if value is None:
            raise ValueError('strike_price is required')
        if float(value) <= 0:
            raise ValueError('strike_price must be > 0')
        return value

    @validates('lot_size')
    def _validate_lot_size(self, key, value):
        if value is None or int(value) <= 0:
            raise ValueError('lot_size must be a positive integer')
        self._recalc_total_value()
        return value

    @validates('num_lots')
    def _validate_num_lots(self, key, value):
        if value is None or int(value) <= 0:
            raise ValueError('num_lots must be a positive integer')
        self._recalc_total_value()
        return value

    @validates('premium')
    def _validate_premium(self, key, value):
        if value is not None and float(value) < 0:
            raise ValueError('premium cannot be negative')
        self._recalc_total_value()
        return value

    @validates('margin_blocked')
    def _validate_margin(self, key, value):
        if value is not None and float(value) < 0:
            raise ValueError('margin_blocked cannot be negative')
        self._recalc_total_value()
        return value

    @validates('position_type')
    def _validate_position_type(self, key, value):
        if value not in ('LONG', 'SHORT'):
            raise ValueError('position_type must be LONG or SHORT')
        self._recalc_total_value()
        return value

    @validates('option_type')
    def _validate_option_type(self, key, value):
        if value not in ('CE', 'PE'):
            raise ValueError('option_type must be CE or PE')
        return value

