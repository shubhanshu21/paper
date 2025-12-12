from ..extensions import db
from .base import Base

class StockMaster(Base):
    __tablename__ = 'stock_master'

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column('symbol_name', db.String(50), nullable=False)
    isin = db.Column(db.String(20), unique=True, nullable=True)
    exchange = db.Column('exch_id', db.String(10), nullable=True)
    company_name = db.Column('display_name', db.String(100), nullable=True)
    # segment mapped via exchange_segment
    instrument_type = db.Column(db.String(50), nullable=True)
    security_id = db.Column(db.BigInteger, nullable=True, index=True)
    exchange_segment = db.Column('segment', db.String(20), nullable=True)
    lot_size = db.Column(db.Integer, nullable=True, default=1)  # Contract lot size for options/futures
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'symbol': self.symbol,
            'isin': self.isin,
            'exchange': self.exchange,
            'company_name': self.company_name,
            'segment': self.exchange_segment,
            'instrument_type': self.instrument_type,
            'security_id': self.security_id,
            'exchange_segment': self.exchange_segment,
            'lot_size': self.lot_size or 1,
            'is_active': self.is_active,
        }
