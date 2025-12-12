"""Enhance order model with multi-asset support

Revision ID: 002_enhance_order_model
Revises: 001_fix_stock_master_table
Create Date: 2025-11-30 23:09:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = '002_enhance_order_model'
down_revision = '001_fix_stock_master_table'
branch_labels = None
depends_on = None


def upgrade():
    """Upgrade the database with enhanced order model columns"""
    
    # Add new columns to orders table
    op.add_column('orders', sa.Column('segment', sa.String(20), nullable=True))
    op.add_column('orders', sa.Column('instrument_type', sa.String(20), nullable=True, server_default='STOCK'))
    op.add_column('orders', sa.Column('order_side', sa.String(10), nullable=False))
    op.add_column('orders', sa.Column('product_type', sa.String(20), nullable=True))
    op.add_column('orders', sa.Column('filled_quantity', sa.Float, nullable=False, server_default='0'))
    op.add_column('orders', sa.Column('remaining_quantity', sa.Float, nullable=False, server_default='0'))
    op.add_column('orders', sa.Column('trigger_price', sa.Float, nullable=True))
    op.add_column('orders', sa.Column('average_fill_price', sa.Float, nullable=True))
    op.add_column('orders', sa.Column('validity', sa.String(10), nullable=False, server_default='DAY'))
    op.add_column('orders', sa.Column('expires_at', sa.DateTime, nullable=True))
    op.add_column('orders', sa.Column('exchange_order_id', sa.String(50), nullable=True))
    op.add_column('orders', sa.Column('exchange_status', sa.String(20), nullable=True))
    op.add_column('orders', sa.Column('modified_at', sa.DateTime, nullable=True))
    op.add_column('orders', sa.Column('modified_by', sa.String(36), nullable=True))
    
    # Financial fields
    op.add_column('orders', sa.Column('total_value', sa.Numeric(precision=15, scale=2), nullable=True))
    op.add_column('orders', sa.Column('brokerage', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('orders', sa.Column('taxes', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('orders', sa.Column('net_amount', sa.Numeric(precision=15, scale=2), nullable=True))
    
    # Options specific fields
    op.add_column('orders', sa.Column('strike_price', sa.Numeric(precision=12, scale=2), nullable=True))
    op.add_column('orders', sa.Column('expiry_date', sa.Date, nullable=True))
    op.add_column('orders', sa.Column('option_type', sa.String(5), nullable=True))
    op.add_column('orders', sa.Column('lot_size', sa.Integer, nullable=True))
    
    # Futures specific fields
    op.add_column('orders', sa.Column('contract_code', sa.String(20), nullable=True))
    op.add_column('orders', sa.Column('contract_month', sa.String(10), nullable=True))
    
    # Risk and metadata
    op.add_column('orders', sa.Column('risk_category', sa.String(20), nullable=True))
    op.add_column('orders', sa.Column('notes', sa.Text, nullable=True))
    
    # Migrate data from order_mode to order_side
    op.execute("""
        UPDATE orders 
        SET order_side = order_mode 
        WHERE order_mode IS NOT NULL
    """)
    
    # Set default values for existing records
    op.execute("""
        UPDATE orders 
        SET 
            instrument_type = 'STOCK',
            product_type = 'DELIVERY',
            filled_quantity = COALESCE(filled_quantity, 0),
            remaining_quantity = COALESCE(quantity, 0) - COALESCE(filled_quantity, 0),
            validity = 'DAY'
        WHERE instrument_type IS NULL OR product_type IS NULL
    """)
    
    # Update filled_quantity for executed orders
    op.execute("""
        UPDATE orders 
        SET filled_quantity = quantity,
            remaining_quantity = 0
        WHERE status IN ('EXECUTED', 'FILLED', 'COMPLETED')
    """)
    
    # Drop the old order_mode column
    op.drop_column('orders', 'order_mode')
    
    # Drop the old limit_price column (replaced by trigger_price)
    op.drop_column('orders', 'limit_price')
    
    # Add new indexes
    op.create_index('idx_order_user_status', 'orders', ['user_id', 'status'])
    op.create_index('idx_order_symbol_type', 'orders', ['symbol', 'instrument_type'])


def downgrade():
    """Downgrade the database - remove enhanced order model columns"""
    
    # Add back the old columns
    op.add_column('orders', sa.Column('order_mode', sa.String(10), nullable=False))
    op.add_column('orders', sa.Column('limit_price', sa.Float, nullable=True))
    
    # Migrate data back from order_side to order_mode
    op.execute("""
        UPDATE orders 
        SET order_mode = order_side 
        WHERE order_side IS NOT NULL
    """)
    
    # Drop new indexes
    op.drop_index('idx_order_user_status', table_name='orders')
    op.drop_index('idx_order_symbol_type', table_name='orders')
    
    # Drop new columns
    op.drop_column('orders', 'segment')
    op.drop_column('orders', 'instrument_type')
    op.drop_column('orders', 'order_side')
    op.drop_column('orders', 'product_type')
    op.drop_column('orders', 'filled_quantity')
    op.drop_column('orders', 'remaining_quantity')
    op.drop_column('orders', 'trigger_price')
    op.drop_column('orders', 'average_fill_price')
    op.drop_column('orders', 'validity')
    op.drop_column('orders', 'expires_at')
    op.drop_column('orders', 'exchange_order_id')
    op.drop_column('orders', 'exchange_status')
    op.drop_column('orders', 'modified_at')
    op.drop_column('orders', 'modified_by')
    
    # Financial fields
    op.drop_column('orders', 'total_value')
    op.drop_column('orders', 'brokerage')
    op.drop_column('orders', 'taxes')
    op.drop_column('orders', 'net_amount')
    
    # Options specific fields
    op.drop_column('orders', 'strike_price')
    op.drop_column('orders', 'expiry_date')
    op.drop_column('orders', 'option_type')
    op.drop_column('orders', 'lot_size')
    
    # Futures specific fields
    op.drop_column('orders', 'contract_code')
    op.drop_column('orders', 'contract_month')
    
    # Risk and metadata
    op.drop_column('orders', 'risk_category')
    op.drop_column('orders', 'notes')
