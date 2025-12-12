from ..extensions import db
from .base import Base
from datetime import datetime

class Transaction(Base):
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    transaction_type = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    total_value = db.Column(db.Float, nullable=False)
    commission = db.Column(db.Float, default=0.0)
    realized_pnl = db.Column(db.Float, default=0.0)
    transaction_date = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        db.Index('idx_transaction_user_date', 'user_id', 'transaction_date'),
    )

    user = db.relationship('User', backref=db.backref('transactions', lazy=True))
    order = db.relationship('Order', backref=db.backref('transactions', lazy=True))
