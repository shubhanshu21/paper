
from app import create_app, db
from app.models import PositionTrade, Position
import sys
import os

sys.path.append(os.getcwd())

app = create_app()

def inspect():
    with app.app_context():
        # Find positions with avg price 0 but qty > 0
        positions = Position.query.filter(Position.quantity != 0).all()
        for pos in positions:
            avg_buy = float(pos.average_buy_price or 0)
            avg_sell = float(pos.average_sell_price or 0)
            
            # Identify suspicious positions
            if (avg_buy == 0 and pos.buy_quantity > 0) or (avg_sell == 0 and pos.sell_quantity > 0):
                print(f"SUSPICIOUS POSITION: {pos.contract_symbol or pos.symbol}")
                print(f"  ID: {pos.id}")
                print(f"  Qty: {pos.quantity} (Buy: {pos.buy_quantity}, Sell: {pos.sell_quantity})")
                print(f"  Avg Buy: {avg_buy}, Avg Sell: {avg_sell}")
                
                # List Trades
                trades = PositionTrade.query.filter_by(position_id=pos.id).order_by(PositionTrade.timestamp).all()
                print("  TRADES:")
                for t in trades:
                    print(f"    [{t.timestamp}] {t.side} {t.quantity} @ {t.price} (Order: {t.order_id})")
                print("-" * 50)

if __name__ == "__main__":
    inspect()
