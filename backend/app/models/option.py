from ..extensions import db
from .base import Base
from datetime import datetime
import uuid


class OptionContract(Base):
    __tablename__ = 'option_contracts'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    symbol = db.Column(db.String(20), nullable=False, index=True)
    strike_price = db.Column(db.Numeric(precision=12, scale=2), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    option_type = db.Column(db.Enum('CE', 'PE', name='option_type'), nullable=False, index=True)
    contract_symbol = db.Column(db.String(64), nullable=False, unique=True, index=True)
    lot_size = db.Column(db.Integer, nullable=False, default=1)
    premium = db.Column(db.Numeric(precision=12, scale=2), nullable=True)
    open_interest = db.Column(db.Integer, nullable=True)
    implied_volatility = db.Column(db.Numeric(precision=12, scale=6), nullable=True)
    delta = db.Column(db.Numeric(precision=12, scale=6), nullable=True)
    gamma = db.Column(db.Numeric(precision=12, scale=6), nullable=True)
    theta = db.Column(db.Numeric(precision=12, scale=6), nullable=True)
    vega = db.Column(db.Numeric(precision=12, scale=6), nullable=True)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('contract_symbol', name='uq_option_contract_symbol'),
        db.Index('idx_option_contract_lookup', 'symbol', 'expiry_date', 'strike_price', 'option_type'),
    )

    holdings = db.relationship('OptionHolding', back_populates='contract', lazy=True)


class OptionHolding(Base):
    __tablename__ = 'option_holdings'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id = db.Column(db.String(36), db.ForeignKey('portfolios.id'), nullable=False, index=True)
    option_contract_id = db.Column(db.String(36), db.ForeignKey('option_contracts.id'), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    average_buy_premium = db.Column(db.Numeric(precision=12, scale=2), nullable=False, default=0)
    current_premium = db.Column(db.Numeric(precision=12, scale=2), nullable=False, default=0)
    position_type = db.Column(db.Enum('LONG', 'SHORT', name='position_type'), nullable=False, index=True)
    invested_value = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    current_value = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    pnl = db.Column(db.Numeric(precision=15, scale=2), nullable=False, default=0)
    margin_required = db.Column(db.Numeric(precision=15, scale=2), nullable=True)
    first_bought_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.Index('idx_option_holding_portfolio_contract', 'portfolio_id', 'option_contract_id'),
        db.Index('idx_option_holding_position', 'position_type'),
    )

    portfolio = db.relationship('Portfolio', backref=db.backref('option_holdings', lazy=True))
    contract = db.relationship('OptionContract', back_populates='holdings')

