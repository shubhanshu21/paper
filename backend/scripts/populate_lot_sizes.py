"""
Populate lot sizes for NSE indices and F&O stocks
Run this script to update the stock_master table with correct lot sizes
"""

from app import create_app, db
from app.models.stock_master import StockMaster
import logging

logger = logging.getLogger(__name__)

# NSE Lot Sizes (as of 2024)
# Source: NSE F&O Segment - https://www.nseindia.com/

INDICES_LOT_SIZES = {
    'NIFTY': 50,
    'BANKNIFTY': 15,
    'FINNIFTY': 40,
    'MIDCPNIFTY': 75,
    'SENSEX': 10,
    'BANKEX': 15,
}

# Top 50 F&O Stocks Lot Sizes (by market cap and liquidity)
# These are the most actively traded stocks with options
STOCK_LOT_SIZES = {
    # Large Cap - Low Lot Sizes (High Price Stocks)
    'RELIANCE': 250,
    'TCS': 150,
    'HDFCBANK': 550,
    'INFY': 300,
    'ICICIBANK': 1375,
    'BHARTIARTL': 1800,
    'ITC': 1600,
    'KOTAKBANK': 400,
    'LT': 400,
    'AXISBANK': 1200,
    'SBIN': 1500,
    'MARUTI': 100,
    'ASIANPAINT': 150,
    'NESTLEIND': 25,
    'HDFCLIFE': 1000,
    'TITAN': 300,
    'BAJFINANCE': 125,
    'SUNPHARMA': 700,
    'WIPRO': 1200,
    'ULTRACEMCO': 100,
    'TATASTEEL': 2500,
    'M&M': 400,
    'NTPC': 4500,
    'POWERGRID': 4200,
    'JSWSTEEL': 1200,
    'HINDALCO': 1875,
    'TATAMOTORS': 2250,
    'ADANIENT': 400,
    'ADANIPORTS': 900,
    'TECHM': 600,
    'HCLTECH': 550,
    'ONGC': 4200,
    'INDUSINDBK': 600,
    'COALINDIA': 3000,
    'BAJAJFINSV': 400,
    'BAJAJ-AUTO': 150,
    'DIVISLAB': 150,
    'GRASIM': 500,
    'DRREDDY': 125,
    'CIPLA': 700,
    'BPCL': 2100,
    'EICHERMOT': 225,
    'HEROMOTOCO': 100,
    'BRITANNIA': 200,
    'HINDUNILVR': 300,
    'APOLLOHOSP': 100,
    'SHREECEM': 50,
    'PIDILITIND': 300,
    'TATACONSUM': 1000,
}

def populate_lot_sizes():
    """Populate lot sizes in stock_master table"""
    app = create_app()
    
    with app.app_context():
        try:
            # Update Indices
            indices_updated = 0
            for symbol, lot_size in INDICES_LOT_SIZES.items():
                stock = StockMaster.query.filter_by(symbol=symbol).first()
                if stock:
                    stock.lot_size = lot_size
                    indices_updated += 1
                    logger.info(f"Updated {symbol}: lot_size = {lot_size}")
                else:
                    # Create new entry for index
                    new_stock = StockMaster(
                        symbol=symbol,
                        company_name=f"{symbol} Index",
                        exchange='NSE',
                        exchange_segment='IDX_I',
                        instrument_type='INDEX',
                        lot_size=lot_size,
                        is_active=True
                    )
                    db.session.add(new_stock)
                    indices_updated += 1
                    logger.info(f"Created {symbol}: lot_size = {lot_size}")
            
            # Update Stocks
            stocks_updated = 0
            for symbol, lot_size in STOCK_LOT_SIZES.items():
                stock = StockMaster.query.filter_by(symbol=symbol).first()
                if stock:
                    stock.lot_size = lot_size
                    stocks_updated += 1
                    logger.info(f"Updated {symbol}: lot_size = {lot_size}")
                else:
                    # Create new entry for stock
                    new_stock = StockMaster(
                        symbol=symbol,
                        company_name=symbol,
                        exchange='NSE',
                        exchange_segment='NSE_EQ',
                        instrument_type='EQUITY',
                        lot_size=lot_size,
                        is_active=True
                    )
                    db.session.add(new_stock)
                    stocks_updated += 1
                    logger.info(f"Created {symbol}: lot_size = {lot_size}")
            
            # Commit all changes
            db.session.commit()
            
            print(f"\n✅ Successfully populated lot sizes!")
            print(f"   - Indices updated/created: {indices_updated}")
            print(f"   - Stocks updated/created: {stocks_updated}")
            print(f"   - Total: {indices_updated + stocks_updated}")
            
            # Verify
            print(f"\n🔍 Verification:")
            nifty = StockMaster.query.filter_by(symbol='NIFTY').first()
            if nifty:
                print(f"   NIFTY lot_size: {nifty.lot_size} (Expected: 50)")
            
            reliance = StockMaster.query.filter_by(symbol='RELIANCE').first()
            if reliance:
                print(f"   RELIANCE lot_size: {reliance.lot_size} (Expected: 250)")
                
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error populating lot sizes: {e}")
            print(f"\n❌ Error: {e}")
            raise

if __name__ == '__main__':
    print("=" * 60)
    print("  NSE Lot Size Population Script")
    print("=" * 60)
    print("\nPopulating lot sizes for indices and F&O stocks...")
    populate_lot_sizes()
    print("\n✅ Done!")
    print("=" * 60)
