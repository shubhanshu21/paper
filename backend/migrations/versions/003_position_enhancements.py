"""add_missing_position_columns

Revision ID: 003_position_enhancements
Revises: 002_enhance_order_model
Create Date: 2025-12-12 14:18:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = '003_position_enhancements'
down_revision = '002_enhance_order_model'
branch_labels = None
depends_on = None


def upgrade():
    # Check if position_trades table exists and create if not
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    if 'position_trades' not in inspector.get_table_names():
        op.create_table('position_trades',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('position_id', sa.String(36), sa.ForeignKey('positions.id'), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False, index=True),
            sa.Column('order_id', sa.Integer, sa.ForeignKey('orders.id'), nullable=True),
            sa.Column('symbol', sa.String(20), nullable=False),
            sa.Column('side', sa.Enum('BUY', 'SELL', name='trade_side_enum'), nullable=False),
            sa.Column('quantity', sa.Integer, nullable=False),
            sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=False),
            sa.Column('trade_value', sa.Numeric(precision=15, scale=2), nullable=False),
            sa.Column('timestamp', sa.DateTime, nullable=False, server_default=sa.func.now()),
            sa.Column('is_square_off', sa.Boolean, default=False),
        )
        op.create_index('idx_position_trade_timestamp', 'position_trades', ['timestamp'])
    
    # Add missing columns to orders table if they don't exist
    existing_columns = [col['name'] for col in inspector.get_columns('orders')]
    
    if 'exchange' not in existing_columns:
        op.add_column('orders', sa.Column('exchange', sa.String(20), nullable=True))
    
    if 'product_type' not in existing_columns:     
        op.add_column('orders', sa.Column('product_type', sa.String(20), nullable=True, server_default='INTRADAY'))
    
    if 'executed_price' not in existing_columns:
        op.add_column('orders', sa.Column('executed_price', sa.Numeric(precision=12, scale=2), nullable=True))
    
    if 'executed_quantity' not in existing_columns:
        op.add_column('orders', sa.Column('executed_quantity', sa.Integer, nullable=True))
    
    # Ensure positions table hasall necessary columns
    position_columns = [col['name'] for col in inspector.get_columns('positions')]
    
    if 'last_trade_price' not in position_columns:
        op.add_column('positions', sa.Column('last_trade_price', sa.Numeric(precision=12, scale=2), nullable=True))
    
    if 'is_active' not in position_columns:
        op.add_column('positions', sa.Column('is_active', sa.Boolean, default=True, server_default='1'))


def downgrade():
    # Optionally drop the additions
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    if 'position_trades' in inspector.get_table_names():
        op.drop_table('position_trades')
    
    existing_columns = [col['name'] for col in inspector.get_columns('orders')]
    
    if 'exchange' in existing_columns:
        op.drop_column('orders', 'exchange')
    
    if 'product_type' in existing_columns:
        op.drop_column('orders', 'product_type')
    
    if 'executed_price' in existing_columns:
        op.drop_column('orders', 'executed_price')
    
    if 'executed_quantity' in existing_columns:
        op.drop_column('orders', 'executed_quantity')
    
    position_columns = [col['name'] for col in inspector.get_columns('positions')]
    
    if 'last_trade_price' in position_columns:
        op.drop_column('positions', 'last_trade_price')
    
    if 'is_active' in position_columns:
        op.drop_column('positions', 'is_active')
