
from app import create_app, db
from app.models import Position, Order
import sys

# Redirect stdout to a file because PowerShell is truncating/encoding output
sys.stdout = open('db_dump_clean.txt', 'w')

app = create_app()

with app.app_context():
    print("-" * 50)
    print("LATEST POSITIONS DUMP")
    print("-" * 50)
    # Get last 5 positions updated
    positions = Position.query.order_by(Position.last_updated.desc()).limit(5).all()
    if not positions:
        print("No open positions.")
    else:
        for p in positions:
            print(f"ID: {p.id}")
            print(f"Symbol: {p.symbol}")
            print(f"Contract: {p.contract_symbol}")
            print(f"Type: {p.product_type} / {p.option_type or 'EQ'}") 
            print(f"Qty: {p.quantity}")
            print(f"Strike: {p.strike_price}")
            print("-" * 30)

    print("\n" + "-" * 50)
    print("LATEST ORDERS DUMP")
    print("-" * 50)
    orders = Order.query.order_by(Order.id.desc()).limit(5).all()
    for o in orders:
        print(f"ID: {o.id} | Symbol: {o.symbol} | Mode: {o.order_mode}")
        # print(f"   -> Instrument Type: {getattr(o, 'instrument_type', 'N/A')}")
        print(f"   -> Strike: {o.strike_price} | Expiry: {o.expiry_date}")
        print("-" * 30)
