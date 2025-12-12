from ..extensions import db
from .base import Base
from datetime import datetime

class Order(Base):
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    exchange = db.Column(db.String(20), nullable=True)
    order_type = db.Column(db.String(10), nullable=False)
    order_mode = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    limit_price = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), default='PENDING', index=True)
    placed_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime, nullable=True)
    
    # Option-specific fields
    strike_price = db.Column(db.Numeric(precision=10, scale=2), nullable=True)
    option_type = db.Column(db.String(10), nullable=True)  # 'CE' or 'PE'
    expiry_date = db.Column(db.Date, nullable=True)
    contract_symbol = db.Column(db.String(100), nullable=True)

    __table_args__ = (
        db.Index('idx_order_user_placed_at', 'user_id', 'placed_at'),
        db.Index('idx_order_status_symbol', 'status', 'symbol'),
    )

    user = db.relationship('User', backref=db.backref('orders', lazy=True))

