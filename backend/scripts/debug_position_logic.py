
from app import create_app, db
from app.models import User, Portfolio, Position, Order
from app.services.order_service import OrderService
from datetime import datetime, date

app = create_app()

with app.app_context():
    # Setup
    user_id = 'test_pnl_user'
    # Clean up
    Order.query.filter_by(user_id=user_id).delete()
    Position.query.filter_by(user_id=user_id).delete()
    Portfolio.query.filter_by(user_id=user_id).delete()
    User.query.filter_by(id=user_id).delete()
    db.session.commit()

    # Create User & Portfolio
    user = User(id=user_id, username='tester', email='test@example.com', password_hash='abc')
    db.session.add(user)
    portfolio = Portfolio(id='test_pnl_port', user_id=user_id, cash_balance=100000)
    db.session.add(portfolio)
    db.session.commit()

    # Create Order (Short Option)
    # NIFTY 16 DEC 26200 CE
    symbol = "NIFTY"
    strike = 26200
    opt_type = "CE"
    expiry = date(2025, 12, 16)
    quantity = 75
    price = 20.0

    print(f"Placing Order: Sell {quantity} @ {price}")
    
    order = Order(
        id='test_order_1',
        user_id=user_id,
        symbol=symbol,
        quantity=quantity,
        price=price,
        order_type='LIMIT',
        order_mode='SELL',
        placed_at=datetime.utcnow(),
        status='NEW',
        strike_price=strike,
        option_type=opt_type,
        expiry_date=expiry,
        product_type='OPTIONS',
        instrument_type='OPTIONS'
    )
    db.session.add(order)
    db.session.commit()

    # Execute
    print("Executing Order...")
    svc = OrderService()
    svc.execute_order(order.id)

    # Check Position
    pos = Position.query.filter_by(user_id=user_id, symbol=symbol).first()
    if pos:
        print(f"Position Found: {pos.display_symbol}")
        print(f"Net Qty: {pos.get_net_quantity()}")
        print(f"Avg Sell Price: {pos.average_sell_price}")
        print(f"Sell Qty: {pos.sell_quantity}")
        print(f"Unrealized PnL: {pos.unrealized_pnl}")
        
        if float(pos.average_sell_price) == 0:
            print("ERROR: Avg Sell Price is 0!")
        else:
            print("SUCCESS: Avg Sell Price is correct.")
            
        if float(pos.average_sell_price) == 20.0:
            print("SUCCESS: Matches order price.")
    else:
        print("ERROR: Position not found.")
