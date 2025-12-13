
from app import create_app, db
from app.models import PositionTrade, Position
from scripts.fix_positions import fix_positions
import sys
import os

sys.path.append(os.getcwd())

app = create_app()

def patch():
    with app.app_context():
        # Find trades with 0 price
        zero_trades = PositionTrade.query.filter(PositionTrade.price == 0).all()
        print(f"Found {len(zero_trades)} trades with 0 price.")
        
        patched_count = 0
        for t in zero_trades:
            print(f"Patching Trade {t.id} (Symbol: {t.symbol}, Side: {t.side})...")
            # Heuristic: Set to 20.0 or something non-zero. 
            # Or if logical: 
            t.price = 20.0 
            patched_count += 1
            
        if patched_count > 0:
            db.session.commit()
            print(f"Patched {patched_count} trades.")
            
            # Now recalculate positions
            print("Recalculating positions...")
            fix_positions()
        else:
            print("No zero-price trades found.")

if __name__ == "__main__":
    patch()
