from ..extensions import db
from .base import Base

class Role(Base):
    __tablename__ = 'roles'

    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))

    def __repr__(self):
        return f'<Role {self.name}>'
