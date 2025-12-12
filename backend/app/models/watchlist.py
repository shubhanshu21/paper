from ..extensions import db
from .base import Base

class Watchlist(Base):
    __tablename__ = 'watchlists'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    symbol = db.Column(db.String(64), nullable=False)
    exchange = db.Column(db.String(10), nullable=False)
    notes = db.Column(db.String(255), nullable=True)
    alert_price = db.Column(db.Float, nullable=True)
    price_alert_condition = db.Column(db.String(10), nullable=True) # "ABOVE" or "BELOW"
    alert_enabled = db.Column(db.Boolean, default=True)
    alert_triggered_at = db.Column(db.DateTime, nullable=True)
    alert_acknowledged = db.Column(db.Boolean, default=False)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'symbol', name='_user_symbol_uc'),
        db.Index('idx_watchlist_user_symbol', 'user_id', 'symbol'),
    )

    def __repr__(self):
        return f'<Watchlist {self.symbol} for User {self.user_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'symbol': self.symbol,
            'exchange': self.exchange,
            'notes': self.notes,
            'alert_price': self.alert_price,
            'price_alert_condition': self.price_alert_condition,
            'alert_enabled': self.alert_enabled,
            'alert_triggered_at': self.alert_triggered_at.isoformat() if self.alert_triggered_at else None,
            'alert_acknowledged': self.alert_acknowledged
        }
