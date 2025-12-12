from ..extensions import db
from .base import Base
from datetime import datetime

class Portfolio(Base):
    __tablename__ = 'portfolios'

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    portfolio_name = db.Column(db.String(100), nullable=False, default='Main Portfolio')
    cash_balance = db.Column(db.Float, nullable=False, default=100000.0)
    total_invested = db.Column(db.Float, nullable=False, default=0.0)
    total_value = db.Column(db.Float, nullable=False, default=0.0)
    total_pnl = db.Column(db.Float, nullable=False, default=0.0)
    today_pnl = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.Index('idx_portfolio_user_id', 'user_id'),
        db.UniqueConstraint('user_id', 'portfolio_name', name='uq_user_portfolio_name')
    )

    user = db.relationship('User', back_populates='portfolios', lazy=True)
    holdings = db.relationship('Holding', back_populates='portfolio', lazy=True)
