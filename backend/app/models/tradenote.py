from datetime import datetime
from app.extensions import db

class TradeNote(db.Model):
    __tablename__ = 'trade_notes'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, unique=True)
    entry_reason = db.Column(db.Text, nullable=True)
    exit_reason = db.Column(db.Text, nullable=True)
    strategy_used = db.Column(db.String(255), nullable=True)
    emotion_tags = db.Column(db.String(255), nullable=True)
    rating = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('trade_notes', lazy=True))
    order = db.relationship('Order', backref=db.backref('trade_note', uselist=False, lazy=True))

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'order_id': self.order_id,
            'entry_reason': self.entry_reason,
            'exit_reason': self.exit_reason,
            'strategy_used': self.strategy_used,
            'emotion_tags': self.emotion_tags,
            'rating': self.rating,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

    def __repr__(self):
        return f'<TradeNote {self.id} for Order {self.order_id}>'