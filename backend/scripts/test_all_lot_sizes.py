"""
Test all instruments to check lot sizes
"""

from app import create_app
from app.models.stock_master import StockMaster
import requests
import json

def test_all_instruments():
    app = create_app()
    
    with app.app_context():
        print("\n" + "="*80)
        print("  COMPREHENSIVE LOT SIZE TEST FOR ALL INSTRUMENTS")
        print("="*80)
        
        # Test Indices
        print("\n📊 TESTING INDICES:")
        indices = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'SENSEX', 'BANKEX']
        
        for symbol in indices:
            # Check Database
            stock = StockMaster.query.filter_by(symbol=symbol).first()
            db_lot = stock.lot_size if stock and stock.lot_size else "NOT FOUND"
            
            # Test API
            try:
                response = requests.post(
                    'http://localhost:5000/api/v1/option-chain/data',
                    json={'symbol': symbol, 'expiry': '2025-12-16'},
                    timeout=5
                )
                if response.status_code == 200:
                    data = response.json()
                    api_lot = data.get('lot_size', 'N/A')
                    api_symbol = data.get('symbol', 'N/A')
                    has_strikes = len(data.get('strikes', []))
                    
                    status = "✓" if api_lot and api_lot > 0 else "✗"
                    print(f"  {status} {symbol:15} | DB: {str(db_lot):10} | API: {str(api_lot):10} | Strikes: {has_strikes}")
                else:
                    print(f"  ✗ {symbol:15} | DB: {str(db_lot):10} | API: ERROR {response.status_code}")
            except Exception as e:
                print(f"  ✗ {symbol:15} | DB: {str(db_lot):10} | API: ERROR {str(e)[:30]}")
        
        # Test Top Stocks
        print("\n📈 TESTING TOP F&O STOCKS:")
        stocks = ['RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK', 'ITC', 'SBIN', 'BHARTIARTL']
        
        for symbol in stocks:
            # Check Database
            stock = StockMaster.query.filter_by(symbol=symbol).first()
            db_lot = stock.lot_size if stock and stock.lot_size else "NOT FOUND"
            
            # Test API
            try:
                response = requests.post(
                    'http://localhost:5000/api/v1/option-chain/data',
                    json={'symbol': symbol, 'expiry': '2025-12-19'},
                    timeout=5
                )
                if response.status_code == 200:
                    data = response.json()
                    api_lot = data.get('lot_size', 'N/A')
                    has_strikes = len(data.get('strikes', []))
                    
                    status = "✓" if api_lot and api_lot > 0 else "✗"
                    print(f"  {status} {symbol:15} | DB: {str(db_lot):10} | API: {str(api_lot):10} | Strikes: {has_strikes}")
                else:
                    print(f"  ✗ {symbol:15} | DB: {str(db_lot):10} | API: ERROR {response.status_code}")
            except Exception as e:
                print(f"  ✗ {symbol:15} | DB: {str(db_lot):10} | API: ERROR {str(e)[:30]}")
        
        # Summary from Database
        print("\n📊 DATABASE SUMMARY:")
        total = StockMaster.query.count()
        with_lot = StockMaster.query.filter(StockMaster.lot_size.isnot(None), StockMaster.lot_size > 0).count()
        print(f"  Total instruments in DB: {total}")
        print(f"  Instruments with lot_size: {with_lot}")
        
        # Show all instruments with lot_size
        print("\n📋 ALL INSTRUMENTS WITH LOT SIZE IN DATABASE:")
        instruments = StockMaster.query.filter(
            StockMaster.lot_size.isnot(None), 
            StockMaster.lot_size > 0
        ).order_by(StockMaster.symbol).limit(30).all()
        
        for inst in instruments:
            print(f"  • {inst.symbol:20} lot_size: {inst.lot_size:5}")
        
        print("\n" + "="*80)

if __name__ == '__main__':
    test_all_instruments()
