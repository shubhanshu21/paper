
from app import create_app, db
from app.models import Position
from datetime import date
import sys
import os

sys.path.append(os.getcwd())

app = create_app()

def force_fix():
    with app.app_context():
        # Target: NIFTY 16 DEC 26200 CE
        # Need to match exact DB fields. 
        # Expiry might be date object.
        target_expiry = date(2025, 12, 16)
        
        pos = Position.query.filter_by(
            symbol='NIFTY',
            strike_price=26200,
            option_type='CE',
            expiry_date=target_expiry
        ).first()
        
        if pos:
            print(f"Found Position: {pos.id}")
            print(f"  Current Avg Sell: {pos.average_sell_price}")
            print(f"  Current Sell Qty: {pos.sell_quantity}")
            
            # Force Fix
            if float(pos.average_sell_price or 0) == 0:
                print("  Updating Avg Sell Price to 28.65 (Current Market)...")
                pos.average_sell_price = 28.65
                
                # Update PnL
                cp = float(pos.current_price or 28.65)
                net = pos.get_net_quantity() # Should be -75
                if net < 0:
                    pos.unrealized_pnl = (float(pos.average_sell_price) - cp) * abs(net)
                
                pos.total_pnl = float(pos.realized_pnl or 0) + float(pos.unrealized_pnl)
                
                db.session.commit()
                print("  Updated successfully.")
            else:
                print("  Avg Sell Price is not 0. No update needed.")
        else:
            print("Position not found matching criteria.")
            # List all positions to debug
            all_pos = Position.query.all()
            print(f"Listing {len(all_pos)} total positions:")
            for p in all_pos:
                print(f"  {p.symbol} {p.strike_price} {p.option_type} {p.expiry_date}")

if __name__ == "__main__":
    force_fix()
