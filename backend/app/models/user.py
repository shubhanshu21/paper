from ..extensions import db
from .base import Base
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import uuid
import json

class User(Base):
    __tablename__ = 'users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(80), unique=True, nullable=True, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(100), nullable=True)
    phone_number = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, default=True, index=True)
    is_admin = db.Column(db.Boolean, default=False, index=True)
    starting_balance = db.Column(db.Float, default=100000.0)
    current_balance = db.Column(db.Float, default=100000.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    preferences = db.Column(db.JSON, default=lambda: {})
    avatar_url = db.Column(db.String(255), nullable=True)

    __table_args__ = (
        db.Index('idx_user_email_active', 'email', 'is_active'),
    )

    portfolios = db.relationship('Portfolio', back_populates='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'phone_number': self.phone_number,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'starting_balance': self.starting_balance,
            'current_balance': self.current_balance,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'preferences': self.preferences,
            'avatar_url': self.avatar_url,
        }

    def __repr__(self):
        return f'<User {self.email}>'
