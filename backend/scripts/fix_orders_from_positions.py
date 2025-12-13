
from app import create_app, db
from app.models import Position, PositionTrade, Order
import sys
import os

sys.path.append(os.getcwd())

app = create_app()

def fix_orders():
    with app.app_context():
        print("Starting Order Fix from Positions...")
        
        # optimized: join way
        # But simpler: Loop positions.
        positions = Position.query.filter(Position.strike_price.isnot(None)).all()
        print(f"Found {len(positions)} Option Positions.")
        
        updated_count = 0
        
        for pos in positions:
            if not pos.strike_price or not pos.option_type:
                continue
                
            trades = PositionTrade.query.filter_by(position_id=pos.id).all()
            for t in trades:
                order = Order.query.get(t.order_id)
                if order:
                    changed = False
                    if not order.strike_price:
                        order.strike_price = pos.strike_price
                        changed = True
                    if not order.option_type:
                        order.option_type = pos.option_type
                        changed = True
                    if not order.expiry_date:
                        order.expiry_date = pos.expiry_date
                        changed = True
                    if not order.contract_symbol:
                        order.contract_symbol = pos.contract_symbol or pos.symbol
                        changed = True
                        
                    if changed:
                        print(f"Fixing Order {order.id} for {pos.symbol} {pos.strike_price} {pos.option_type}")
                        updated_count += 1
        
        if updated_count > 0:
            db.session.commit()
            print(f"Successfully updated {updated_count} orders.")
        else:
            print("No orders needed fixing.")

if __name__ == "__main__":
    fix_orders()
