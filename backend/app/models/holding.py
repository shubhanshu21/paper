from ..extensions import db
from .base import Base
from datetime import datetime


class Holding(Base):
    __tablename__ = 'holdings'

    id = db.Column(db.Integer, primary_key=True)
    portfolio_id = db.Column(db.String(36), db.ForeignKey('portfolios.id'),
                              nullable=False)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    exchange = db.Column(db.String(20), nullable=True)
    company_name = db.Column(db.String(100), nullable=True)
    quantity = db.Column(db.Float, nullable=False, default=0.0)
    average_buy_price = db.Column(db.Float, nullable=False, default=0.0)
    current_price = db.Column(db.Float, nullable=False, default=0.0)
    invested_value = db.Column(db.Float, nullable=False, default=0.0)
    current_value = db.Column(db.Float, nullable=False, default=0.0)
    pnl = db.Column(db.Float, nullable=False, default=0.0)
    sector = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                            onupdate=datetime.utcnow)

    __table_args__ = (
        db.Index('idx_holding_portfolio_symbol', 'portfolio_id', 'symbol'),
        db.Index('idx_holding_symbol', 'symbol'),
    )

    portfolio = db.relationship('Portfolio', back_populates='holdings')
