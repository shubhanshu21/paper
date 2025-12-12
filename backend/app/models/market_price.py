from ..extensions import db
from .base import Base
from datetime import datetime

class MarketPrice(Base):
    __tablename__ = 'market_prices'

    symbol = db.Column(db.String(20), primary_key=True)
    ltp = db.Column(db.Float, nullable=False)
    open = db.Column(db.Float, nullable=True)
    high = db.Column(db.Float, nullable=True)
    low = db.Column(db.Float, nullable=True)
    close = db.Column(db.Float, nullable=True)
    prev_close = db.Column(db.Float, nullable=True)
    change = db.Column(db.Float, nullable=True)
    change_percent = db.Column(db.Float, nullable=True)
    volume = db.Column(db.BigInteger, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)

    __table_args__ = (
        db.Index('idx_market_price_symbol_timestamp', 'symbol', 'timestamp'),
    )
