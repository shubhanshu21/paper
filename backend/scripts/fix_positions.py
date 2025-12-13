
from app import create_app, db
from app.models import Position, PositionTrade
import sys

# Ensure backend directory is in path for imports
import os
sys.path.append(os.getcwd())

app = create_app()

def fix_positions():
    with app.app_context():
        print("Starting Position Fix...")
        positions = Position.query.all()
        print(f"Found {len(positions)} positions.")

        updated_count = 0
        for pos in positions:
            trades = PositionTrade.query.filter_by(position_id=pos.id).order_by(PositionTrade.timestamp).all()
            if not trades:
                print(f"Skipping {pos.symbol} (No trades found)")
                continue

            # Recalculate
            buy_qty = 0
            sell_qty = 0
            avg_buy = 0.0
            avg_sell = 0.0
            
            realized_pnl = 0.0

            # Logic matching Position.add_trade but strictly replayed
            for t in trades:
                qty = int(t.quantity or 0)
                price = float(t.price or 0)
                side = str(t.side).upper()

                if side == 'BUY':
                    # PnL logic: Closing Short?
                    close_short_qty = min(qty, max(0, sell_qty - buy_qty))
                    if close_short_qty > 0:
                        realized_pnl += (avg_sell - price) * close_short_qty
                    
                    # Update Avg Buy
                    new_bq = buy_qty + qty
                    if new_bq > 0:
                        avg_buy = ((avg_buy * buy_qty) + (price * qty)) / new_bq
                    buy_qty = new_bq

                elif side == 'SELL':
                    # PnL logic: Closing Long?
                    close_long_qty = min(qty, max(0, buy_qty - sell_qty))
                    if close_long_qty > 0:
                        realized_pnl += (price - avg_buy) * close_long_qty
                    
                    # Update Avg Sell
                    new_sq = sell_qty + qty
                    if new_sq > 0:
                        avg_sell = ((avg_sell * sell_qty) + (price * qty)) / new_sq
                    sell_qty = new_sq

            # Update Position
            old_avg_buy = float(pos.average_buy_price or 0)
            old_avg_sell = float(pos.average_sell_price or 0)
            
            # Detect change
            if abs(old_avg_buy - avg_buy) > 0.01 or abs(old_avg_sell - avg_sell) > 0.01:
                print(f"Fixing {pos.symbol}:")
                print(f"  Avg Buy: {old_avg_buy} -> {avg_buy}")
                print(f"  Avg Sell: {old_avg_sell} -> {avg_sell}")
                
                pos.average_buy_price = avg_buy
                pos.average_sell_price = avg_sell
                pos.buy_quantity = buy_qty
                pos.sell_quantity = sell_qty
                pos.quantity = buy_qty - sell_qty
                pos.realized_pnl = realized_pnl
                
                # Update Unrearlized PnL based on current price
                cp = float(pos.current_price or 0)
                net_qty = buy_qty - sell_qty
                if net_qty >= 0:
                    pos.unrealized_pnl = (cp - avg_buy) * net_qty
                else:
                    pos.unrealized_pnl = (avg_sell - cp) * abs(net_qty)
                
                pos.total_pnl = realized_pnl + float(pos.unrealized_pnl)
                
                updated_count += 1
        
        if updated_count > 0:
            db.session.commit()
            print(f"Successfully updated {updated_count} positions.")
        else:
            print("No positions needed fixing.")

if __name__ == "__main__":
    fix_positions()
