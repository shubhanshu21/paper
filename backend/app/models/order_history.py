from ..extensions import db
from .base import Base
from datetime import datetime

class OrderHistory(Base):
    __tablename__ = 'order_history'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    action = db.Column(db.String(50), nullable=False)  # e.g., 'CREATED', 'MODIFIED', 'CANCELLED', 'EXECUTED'
    description = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    order = db.relationship('Order', backref=db.backref('history', lazy=True))
    user = db.relationship('User', backref=db.backref('order_history', lazy=True))

    def __repr__(self):
        return f"<OrderHistory {self.id} Order {self.order_id} Action {self.action}>"

    @classmethod
    def add_entry(cls, order_id, user_id, action, description=None):
        history_entry = cls(
            order_id=order_id,
            user_id=user_id,
            action=action,
            description=description
        )
        db.session.add(history_entry)
        db.session.commit()