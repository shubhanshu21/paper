"""
Quick script to create test positions for ALL users
"""
from app import create_app, db
from app.models import User, Portfolio, Position, PositionTrade
from datetime import datetime
import uuid

app = create_app()
with app.app_context():
    users = User.query.all()
    
    print(f"\n{'='*60}")
    print(f"Creating test positions for {len(users)} users")
    print(f"{'='*60}\n")
    
    for user in users:
        print(f"User: {user.email} (ID: {user.id})")
        
        # Get or create portfolio
        portfolio = Portfolio.query.filter_by(user_id=user.id).first()
        if not portfolio:
            portfolio = Portfolio(
                id=str(uuid.uuid4()),
                user_id=user.id,
                portfolio_name='Main Portfolio',
                cash_balance=1000000,
            )
            db.session.add(portfolio)
            db.session.flush()
            print(f"  Created portfolio: {portfolio.id}")
        
        # Check existing positions
        existing = Position.query.filter_by(user_id=user.id).all()
        print(f"  Existing positions: {len(existing)}")
        
        # Create a test position if none exist
        if len(existing) == 0:
            test_position = Position(
                id=str(uuid.uuid4()),
                user_id=user.id,
                portfolio_id=portfolio.id,
                symbol='NIFTY',
                exchange='NSE',
                product_type='INTRADAY',
                position_type='LONG',
                buy_quantity=50,
                sell_quantity=0,
                average_buy_price=19500.0,
                average_sell_price=0,
                current_price=19520.0,
                quantity=50,
                realized_pnl=0,
                unrealized_pnl=1000,
                total_pnl=1000,
                opened_at=datetime.utcnow(),
            )
            db.session.add(test_position)
            print(f"  ✅ Created NIFTY position: 50 qty @ 19500")
            
            # Create position trade
            trade = PositionTrade(
                id=str(uuid.uuid4()),
                position_id=test_position.id,
                user_id=user.id,
                order_id=99999,  # Dummy order ID
                symbol='NIFTY',
                side='BUY',
                quantity=50,
                price=19500.0,
                trade_value=975000.0,
                timestamp=datetime.utcnow(),
                is_square_off=False,
            )
            db.session.add(trade)
        else:
            for pos in existing:
                print(f"  - {pos.symbol}: Net={pos.get_net_quantity()}")
    
    db.session.commit()
    print(f"\n{'='*60}")
    print(f"✅ Complete! All users now have positions")
    print(f"{'='*60}\n")
