from app import db
from .base import Base
from datetime import datetime
import uuid

class PortfolioSnapshot(Base):
    __tablename__ = 'portfolio_snapshots'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    snapshot_date = db.Column(db.Date, nullable=False)
    total_value = db.Column(db.Numeric(precision=15, scale=2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('portfolio_snapshots', lazy=True))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'snapshot_date', name='_user_snapshot_date_uc'),
        db.Index('idx_user_snapshot_date', 'user_id', 'snapshot_date'),
    )

    def __repr__(self):
        return f"<PortfolioSnapshot {self.user_id} - {self.snapshot_date}: {self.total_value}>"

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'snapshot_date': self.snapshot_date.isoformat(),
            'total_value': float(self.total_value),
            'created_at': self.created_at.isoformat()
        }
