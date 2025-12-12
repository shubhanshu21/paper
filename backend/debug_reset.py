import sys
import os

# Ensure backend dir is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from run import app
    from app.services.portfolio_service import portfolio_service
    from app.models import User
    from app.extensions import db
except ImportError as e:
    print(f"Import Error: {e}")
    sys.exit(1)

with app.app_context():
    print("App Context pushed.")
    user = User.query.first()
    if not user:
        print("No user found")
        sys.exit(1)
        
    print(f"User: {user.email} (ID: {user.id})")
    print("Calling reset_portfolio...")
    try:
        res = portfolio_service.reset_portfolio(user.id, start_balance=100000)
        print(f"Result: {res}")
        if res:
             print("Reset logic successful.")
        else:
             print("Reset logic returned False (failed).")
    except Exception as e:
        print("Exception during execution:")
        import traceback
        traceback.print_exc()
