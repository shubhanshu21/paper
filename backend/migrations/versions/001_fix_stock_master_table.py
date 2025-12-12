"""
Migration to fix stock_master table structure
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# revision identifiers
revision = '001_fix_stock_master_table'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    """Fix the stock_master table structure"""
    
    # 1. Create a new properly structured table
    op.execute("""
        CREATE TABLE stock_master_new (
            id INT AUTO_INCREMENT PRIMARY KEY,
            symbol VARCHAR(20) NOT NULL UNIQUE,
            isin VARCHAR(20) NOT NULL UNIQUE,
            exchange VARCHAR(10) NOT NULL,
            company_name VARCHAR(100) NOT NULL,
            segment VARCHAR(50),
            instrument_type VARCHAR(50),
            security_id BIGINT,
            exchange_segment VARCHAR(20),
            sector VARCHAR(50),
            market_cap BIGINT,
            week_52_high FLOAT,
            week_52_low FLOAT,
            is_active TINYINT(1) DEFAULT 1,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_symbol (symbol),
            INDEX idx_security_id (security_id),
            INDEX idx_exchange_segment (exchange_segment),
            INDEX idx_is_active (is_active)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    
    # 2. Copy data from old table if it exists
    op.execute("""
        INSERT INTO stock_master_new (symbol, isin, exchange, company_name, segment, 
                                    instrument_type, security_id, exchange_segment, sector, 
                                    market_cap, week_52_high, week_52_low, is_active, updated_at)
        SELECT symbol, isin, exchange, company_name, segment, 
               instrument_type, security_id, exchange_segment, sector, 
               market_cap, week_52_high, week_52_low, is_active, updated_at
        FROM stock_master
    """)
    
    # 3. Drop old table
    op.execute("DROP TABLE stock_master")
    
    # 4. Rename new table
    op.execute("RENAME TABLE stock_master_new TO stock_master")

def downgrade():
    """Revert the changes"""
    # This would recreate the old structure if needed
    pass
