"""
Check current lot sizes in stock_master table
"""

from app import create_app, db
from app.models.stock_master import StockMaster

def check_lot_sizes():
    """Check what lot sizes are currently in the database"""
    app = create_app()
    
    with app.app_context():
        print("\n" + "="*60)
        print("  STOCK_MASTER TABLE - LOT SIZE CHECK")
        print("="*60)
        
        # Check indices
        print("\n📊 INDICES:")
        indices = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'SENSEX']
        for symbol in indices:
            stock = StockMaster.query.filter_by(symbol=symbol).first()
            if stock:
                print(f"  ✓ {symbol:15} -> lot_size = {stock.lot_size}")
            else:
                print(f"  ✗ {symbol:15} -> NOT FOUND IN DB")
        
        # Check top stocks
        print("\n📈 TOP F&O STOCKS:")
        stocks = ['RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK', 'BHARTIARTL', 'ITC', 'SBIN']
        for symbol in stocks:
            stock = StockMaster.query.filter_by(symbol=symbol).first()
            if stock:
                print(f"  ✓ {symbol:15} -> lot_size = {stock.lot_size}")
            else:
                print(f"  ✗ {symbol:15} -> NOT FOUND IN DB")
        
        # Count total entries
        total_count = StockMaster.query.count()
        with_lot_size = StockMaster.query.filter(StockMaster.lot_size.isnot(None), StockMaster.lot_size > 0).count()
        
        print(f"\n📊 SUMMARY:")
        print(f"  Total entries in stock_master: {total_count}")
        print(f"  Entries with lot_size > 0: {with_lot_size}")
        print(f"  Entries missing lot_size: {total_count - with_lot_size}")
        print("="*60)

if __name__ == '__main__':
    check_lot_sizes()
