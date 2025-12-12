"""add option fields to positions

Revision ID: 004_add_option_fields
Revises: 003_position_enhancements
Create Date: 2025-12-12 15:07:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '004_add_option_fields'
down_revision = '003_position_enhancements'
branch_labels = None
depends_on = None


def upgrade():
    # Add option-specific columns to positions table
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_columns = [col['name'] for col in inspector.get_columns('positions')]
    
    if 'strike_price' not in existing_columns:
        op.add_column('positions', sa.Column('strike_price', sa.Numeric(precision=10, scale=2), nullable=True))
    
    if 'option_type' not in existing_columns:
        op.add_column('positions', sa.Column('option_type', sa.String(10), nullable=True))  # CE or PE
    
    if 'expiry_date' not in existing_columns:
        op.add_column('positions', sa.Column('expiry_date', sa.Date, nullable=True))
    
    if 'contract_symbol' not in existing_columns:
        op.add_column('positions', sa.Column('contract_symbol', sa.String(100), nullable=True))


def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_columns = [col['name'] for col in inspector.get_columns('positions')]
    
    if 'strike_price' in existing_columns:
        op.drop_column('positions', 'strike_price')
    
    if 'option_type' in existing_columns:
        op.drop_column('positions', 'option_type')
    
    if 'expiry_date' in existing_columns:
        op.drop_column('positions', 'expiry_date')
    
    if 'contract_symbol' in existing_columns:
        op.drop_column('positions', 'contract_symbol')
