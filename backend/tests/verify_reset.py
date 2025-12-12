
import sys
import os
from datetime import datetime
import uuid

# Add backend to path (parent directory of tests)
current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(current_dir)
sys.path.append(backend_dir)

from app import create_app, db
from app.models import User, Portfolio, Order, Position, Transaction, TradeNote, PortfolioSnapshot
from app.models.role import Role
from app.services.portfolio_service import portfolio_service

app = create_app('development')

def log(msg):
    log_file = os.path.join(current_dir, 'verify_reset.log')
    with open(log_file, 'a') as f:
        f.write(str(msg) + '\n')
    print(msg)

def verify_reset():
    log_file = os.path.join(current_dir, 'verify_reset.log')
    # Clear log file
    with open(log_file, 'w') as f:
        f.write("Starting verification...\n")

    with app.app_context():
        try:
            # Ensure Role exists
            log("Checking role...")
            role = db.session.get(Role, 'user')
            if not role:
                log("Creating 'user' role...")
                role = Role(id='user', name='User', description='Standard user')
                db.session.add(role)
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    log("Role creation failed (maybe exists).")
            log("Role checked.")

            log("Setting up test user...")
            email = f"reset_test_{uuid.uuid4().hex[:8]}@example.com"
            user = User(
                email=email,
                password_hash='hash',
                full_name='Reset Test',
                starting_balance=100000.0
            )
            db.session.add(user)
            db.session.commit()
            
            user_id = user.id
            log(f"Created user {user_id}")
            
            # Try to create Portfolio
            log("Attempting to create Portfolio...")
            portfolio = Portfolio(
                user_id=user_id,
                portfolio_name='Main Portfolio',
                cash_balance=50000.0,
                total_invested=50000.0,
                total_value=100000.0,
                total_pnl=0.0
            )
            db.session.add(portfolio)
            try:
                db.session.commit()
                log("Portfolio created.")
            except Exception as e:
                db.session.rollback()
                log(f"Portfolio creation failed (likely exists): {e}")
            
            # Fetch Portfolio with fresh query
            db.session.remove()
            portfolio = Portfolio.query.filter_by(user_id=user_id, portfolio_name='Main Portfolio').first()
            
            if not portfolio:
                log("CRITICAL: Portfolio not found even after creation attempt.")
                # Try to find ANY portfolio for this user
                all_p = Portfolio.query.filter_by(user_id=user_id).all()
                log(f"Any portfolios? {[p.id for p in all_p]}")
                return

            log(f"Portfolio found: {portfolio.id}")
            
            # Update values to ensure they are what we expect for the test
            portfolio.cash_balance = 50000.0
            portfolio.total_invested = 50000.0
            portfolio.total_value = 100000.0
            portfolio.total_pnl = 0.0
            db.session.commit()
            log("Portfolio values updated.")
                
        except Exception as e:
            log(f"Setup failed: {e}")
            import traceback
            with open(log_file, 'a') as f:
                traceback.print_exc(file=f)
            return

        # Create Dummy Data
        log("Creating dummy data...")
        
        try:
            # Order
            order = Order(
                user_id=user_id,
                symbol='RELIANCE',
                order_type='MARKET',
                order_side='BUY',
                quantity=10,
                price=2500.0,
                status='FILLED'
            )
            db.session.add(order)
            
            # Position
            pos = Position(
                user_id=user_id,
                symbol='RELIANCE',
                quantity=10,
                average_buy_price=2500.0,
                current_price=2500.0
            )
            db.session.add(pos)
            
            # Transaction
            txn = Transaction(
                user_id=user_id,
                transaction_type='BUY',
                symbol='RELIANCE',
                quantity=10,
                price=2500.0,
                total_value=25000.0,
                balance_after=75000.0
            )
            db.session.add(txn)
            
            # TradeNote
            note = TradeNote(
                user_id=user_id,
                symbol='RELIANCE',
                note_content='Test note',
                sentiment='bullish'
            )
            db.session.add(note)
            
            db.session.commit()
            
            # Verify data exists
            assert Order.query.filter_by(user_id=user_id).count() == 1
            assert Position.query.filter_by(user_id=user_id).count() == 1
            assert Transaction.query.filter_by(user_id=user_id).count() == 1
            assert TradeNote.query.filter_by(user_id=user_id).count() == 1
            log("Dummy data created and verified.")
            
            # Perform Reset
            log("Resetting portfolio...")
            success = portfolio_service.reset_portfolio(user_id)
            
            if not success:
                log("Reset failed!")
                return
                
            log("Reset successful. Verifying cleanup...")
            
            # Verify Cleanup
            orders_count = Order.query.filter_by(user_id=user_id).count()
            positions_count = Position.query.filter_by(user_id=user_id).count()
            txns_count = Transaction.query.filter_by(user_id=user_id).count()
            notes_count = TradeNote.query.filter_by(user_id=user_id).count()
            
            log(f"Orders: {orders_count}")
            log(f"Positions: {positions_count}")
            log(f"Transactions: {txns_count}")
            log(f"Notes: {notes_count}")
            
            assert orders_count == 0
            assert positions_count == 0
            assert txns_count == 0
            assert notes_count == 0
            
            # Verify Balance
            p = Portfolio.query.filter_by(user_id=user_id).first()
            log(f"Cash Balance: {p.cash_balance}")
            log(f"Total Value: {p.total_value}")
            
            assert p.cash_balance == 100000.0
            assert p.total_value == 100000.0
            
            log("VERIFICATION PASSED: Account reset functionality is working correctly.")
            
            # Cleanup user
            db.session.delete(p)
            db.session.delete(user)
            db.session.commit()
            
        except Exception as e:
            log(f"Verification failed: {e}")
            import traceback
            with open(log_file, 'a') as f:
                traceback.print_exc(file=f)

if __name__ == "__main__":
    verify_reset()
