
from app import create_app, db
from app.models import Order, Position
import sys

app = create_app()

with app.app_context():
    print("-" * 50)
    print("ANALYZING LATEST ORDERS (Checking for BUY/SELL bug)")
    print("-" * 50)
    orders = Order.query.order_by(Order.id.desc()).limit(5).all()
    if not orders:
        print("No orders found.")
    for o in orders:
        print(f"ID: {o.id} | Symbol: {o.symbol} | Mode: {o.order_mode} | Type: {o.option_type} | Strike: {o.strike_price} | Expiry: {o.expiry_date}")
        if o.contract_symbol:
            print(f"   -> Stored Contract Symbol: {o.contract_symbol}")
        else:
            print(f"   -> Stored Contract Symbol: [NONE/NULL]")

    print("\n" + "-" * 50)
    print("ANALYZING LATEST POSITIONS (Checking for Display Format)")
    print("-" * 50)
    positions = Position.query.order_by(Position.last_updated.desc()).limit(5).all()
    if not positions:
        print("No positions found.")
    for p in positions:
        net_qty = int(p.buy_quantity or 0) - int(p.sell_quantity or 0)
        print(f"Symbol: {p.symbol} | Net Qty: {net_qty} | Side: {p.position_type} | Option: {p.option_type} | Strike: {p.strike_price}")
        if p.contract_symbol:
            print(f"   -> Stored Contract Symbol: {p.contract_symbol}")
        else:
            print(f"   -> Stored Contract Symbol: [NONE/NULL]")
            
    print("-" * 50)
