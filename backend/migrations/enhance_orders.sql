-- Enhanced Order Model Migration Script
-- India Stock Market Specific

-- Add new columns to orders table
ALTER TABLE orders 
ADD COLUMN segment VARCHAR(20) DEFAULT NULL,
ADD COLUMN instrument_type VARCHAR(20) DEFAULT 'STOCK',
ADD COLUMN order_side VARCHAR(10) NOT NULL DEFAULT 'BUY',
ADD COLUMN product_type VARCHAR(20) DEFAULT NULL,
ADD COLUMN filled_quantity FLOAT DEFAULT 0,
ADD COLUMN remaining_quantity FLOAT DEFAULT 0,
ADD COLUMN trigger_price FLOAT DEFAULT NULL,
ADD COLUMN average_fill_price FLOAT DEFAULT NULL,
ADD COLUMN validity VARCHAR(10) DEFAULT 'DAY',
ADD COLUMN expires_at DATETIME DEFAULT NULL,
ADD COLUMN exchange_order_id VARCHAR(50) DEFAULT NULL,
ADD COLUMN exchange_status VARCHAR(20) DEFAULT NULL,
ADD COLUMN modified_at DATETIME DEFAULT NULL,
ADD COLUMN modified_by VARCHAR(36) DEFAULT NULL;

-- Add financial fields
ALTER TABLE orders 
ADD COLUMN total_value DECIMAL(15,2) DEFAULT NULL,
ADD COLUMN brokerage DECIMAL(10,2) DEFAULT NULL,
ADD COLUMN taxes DECIMAL(10,2) DEFAULT NULL,
ADD COLUMN net_amount DECIMAL(15,2) DEFAULT NULL;

-- Add options specific fields
ALTER TABLE orders 
ADD COLUMN strike_price DECIMAL(12,2) DEFAULT NULL,
ADD COLUMN expiry_date DATE DEFAULT NULL,
ADD COLUMN option_type VARCHAR(5) DEFAULT NULL,
ADD COLUMN lot_size INT DEFAULT NULL;

-- Add futures specific fields
ALTER TABLE orders 
ADD COLUMN contract_code VARCHAR(20) DEFAULT NULL,
ADD COLUMN contract_month VARCHAR(10) DEFAULT NULL;

-- Add risk and metadata fields
ALTER TABLE orders 
ADD COLUMN risk_category VARCHAR(20) DEFAULT NULL,
ADD COLUMN notes TEXT DEFAULT NULL;

-- Migrate data from order_mode to order_side
UPDATE orders 
SET order_side = order_mode 
WHERE order_mode IS NOT NULL;

-- Set default values for existing records
UPDATE orders 
SET 
    instrument_type = 'STOCK',
    product_type = 'DELIVERY',
    filled_quantity = COALESCE(filled_quantity, 0),
    remaining_quantity = COALESCE(quantity, 0) - COALESCE(filled_quantity, 0),
    validity = 'DAY'
WHERE instrument_type IS NULL OR product_type IS NULL;

-- Update filled_quantity for executed orders
UPDATE orders 
SET filled_quantity = quantity,
    remaining_quantity = 0
WHERE status IN ('EXECUTED', 'FILLED', 'COMPLETED');

-- Add new indexes
CREATE INDEX idx_order_user_status ON orders (user_id, status);
CREATE INDEX idx_order_symbol_type ON orders (symbol, instrument_type);

-- Drop the old order_mode column (after migration)
-- ALTER TABLE orders DROP COLUMN order_mode;

-- Drop the old limit_price column (after migration)
-- ALTER TABLE orders DROP COLUMN limit_price;
