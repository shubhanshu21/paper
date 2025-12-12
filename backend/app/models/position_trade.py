from ..extensions import db
from .base import Base
from datetime import datetime
import uuid


class PositionTrade(Base):
    __tablename__ = 'position_trades'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    position_id = db.Column(db.String(36), db.ForeignKey('positions.id'), nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, index=True)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    side = db.Column(db.Enum('BUY', 'SELL', name='trade_side_enum'), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Numeric(precision=12, scale=2), nullable=False)
    trade_value = db.Column(db.Numeric(precision=15, scale=2), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    is_square_off = db.Column(db.Boolean, default=False, index=True)

    position = db.relationship('Position', backref=db.backref('trades', lazy=True))
    user = db.relationship('User', backref=db.backref('position_trades', lazy=True))
    order = db.relationship('Order', backref=db.backref('position_trades', lazy=True))

    __table_args__ = (
        db.Index('idx_position_trade_user_position', 'user_id', 'position_id'),
        db.Index('idx_position_trade_symbol_time', 'symbol', 'timestamp'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'position_id': self.position_id,
            'user_id': self.user_id,
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side,
            'quantity': int(self.quantity or 0),
            'price': float(self.price or 0),
            'trade_value': float(self.trade_value or 0),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'is_square_off': bool(self.is_square_off),
        }

