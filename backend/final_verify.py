
import sys
import os
import logging

# Configure logging to write to a file
logging.basicConfig(filename='verification_results.log', level=logging.INFO, format='%(message)s')

# Add the backend directory to sys.path to find 'app'
sys.path.append(os.path.abspath(os.path.join(os.getcwd(), 'app')))

from app import create_app, db
from app.services.order_service import order_service
from app.services.position_service import position_service
from app.models import User, Order, Position
from datetime import datetime

app = create_app()

def verify():
    with app.app_context():
        logging.info("STARTING VERIFICATION...")
        
        # 1. Get a User
        user = User.query.first()
        if not user:
            logging.error("FAIL: No user found in database.")
            return

        logging.info(f"Using User ID: {user.id}")

        # 2. Simulate the Frontend Payload for a SELL Order (Option Leg)
        # This payload matches what StrategyExecutionModal.tsx sends now
        expiry_val = "2025-12-26"
        payload = {
            'symbol': 'NIFTY',
            'order_type': 'LIMIT',
            'order_mode': 'SELL',         # <--- Crucial Fix: 'order_mode' instead of 'order_side'
            'quantity': 50,
            'price': 120.5,
            'product_type': 'INTRADAY',
            'validity': 'DAY',
            'exchange': 'NSE',
            'segment': 'FNO',
            'instrument_type': 'OPTIONS',
            'strike_price': 25500,        # <--- Option Field
            'option_type': 'PE',          # <--- Option Field
            'expiry_date': expiry_val     # <--- Option Field
        }

        logging.info(f"Simulating Order Payload: {payload}")

        try:
            # 3. Call the Service (This runs Validation + Execution + Position Creation)
            result = order_service.place_order(user.id, payload)
            
            # 4. Check Order Result
            order_id = result['orderId']
            display_sym = result.get('display_symbol', 'MISSING')
            side = result.get('side', 'MISSING')
            
            logging.info(f"Order Placed. ID: {order_id}")
            logging.info(f"Result Display Symbol: '{display_sym}'")
            logging.info(f"Result Side: '{side}'")

            # VALIDATION 1: Check Display Symbol Format
            # Expected: "NIFTY 26 DEC 25500 PE" (depending on date formatting logic)
            if "25500 PE" in display_sym and "DEC" in display_sym:
                logging.info("PASSED: Order Display Symbol contains correct Strike and formatting.")
            else:
                logging.error(f"FAILED: Order Display Symbol is malformed. Got: {display_sym}")

            # VALIDATION 2: Check Side
            if side == 'SELL':
                logging.info("PASSED: Order Side is correctly processed as SELL.")
            else:
                logging.error(f"FAILED: Order Side is {side}, expected SELL.")

            # 5. Check Database for Order
            db_order = Order.query.get(order_id)
            if db_order.strike_price == 25500 and db_order.option_type == 'PE':
                logging.info("PASSED: Database Order record has correct Strike and Option Type.")
            else:
                logging.error("FAILED: Database Order record is missing option details.")

            # 6. Check Position Logic
            # We expect a position specifically for 'NIFTY 25500 PE'
            # NOT just 'NIFTY'
            status, positions = position_service.get_all_open_positions(user.id)
            
            target_pos = None
            for p in positions:
                # We look for the one matching our order
                if p['symbol'] == 'NIFTY' and p.get('strike_price') == 25500:
                    target_pos = p
                    break
            
            if target_pos:
                logging.info("PASSED: Found specific Position for NIFTY 25500 PE.")
                logging.info(f"Position Display: {target_pos.get('display_symbol')}")
                logging.info(f"Position Contract: {target_pos.get('contract_symbol')}")
                logging.info(f"Position Type: {target_pos.get('product_type')}") # Should be OPTIONS
            else:
                logging.error("FAILED: Could not find a specific position for this option. It might have been merged into a generic symbol.")
                logging.info("Existing Positions:")
                for p in positions:
                     logging.info(f" - {p.get('display_symbol')} | Strike: {p.get('strike_price')}")

        except Exception as e:
            logging.error(f"EXCEPTION during verification: {e}")
            import traceback
            logging.error(traceback.format_exc())

if __name__ == "__main__":
    verify()
