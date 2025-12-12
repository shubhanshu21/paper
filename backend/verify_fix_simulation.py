
import sys
import os
from datetime import datetime, date

# Add the backend directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.getcwd(), 'app')))

from app import create_app, db
from app.services.order_service import order_service
from app.services.position_service import position_service
from app.models import User

app = create_app()

def run_verification():
    with app.app_context():
        print("\n" + "="*60)
        print("VERIFYING FIX: END-TO-END ORDER FLOW SIMULATION")
        print("="*60)

        # 1. Setup User
        user = User.query.first()
        if not user:
            print("ERROR: No user found. Cannot run test.")
            return
        print(f"User: {user.username} (ID: {user.id})")

        # 2. Simulate Frontend Payload (Short Strangle Leg example)
        # NIFTY 25000 CE, SELL
        expiry_str = "2025-12-26" # Future date
        payload = {
            'symbol': 'NIFTY',
            'order_type': 'LIMIT',
            'order_mode': 'SELL', # This was the key frontend fix
            'quantity': 50,
            'price': 150.0,
            'product_type': 'INTRADAY',
            'validity': 'DAY',
            'exchange': 'NSE',
            'instrument_type': 'OPTIONS',
            'strike_price': 25000,
            'option_type': 'CE',
            'expiry_date': expiry_str
        }

        print("\n[Step 1] Sending Order Payload (simulating Frontend):")
        print(payload)

        try:
            # 3. Process Order (Backend logic)
            # This uses validation.py internally, so it tests the validation fix too
            order_response = order_service.place_order(user.id, payload)
            
            print("\n[Step 2] Order Processed Successfully!")
            print(f"Order ID: {order_response['orderId']}")
            
            # 4. Verify Order Data structure
            print("\n[Step 3] Verifying Order Display Data:")
            print(f"Display Symbol: '{order_response.get('display_symbol')}'")
            print(f"Contract Symbol: '{order_response.get('contractSymbol')}'")
            print(f"Side: {order_response.get('side')}")
            
            if "26 DEC 25000 CE" in order_response.get('display_symbol', ''):
                print("✅ CHECK PASSED: Display Symbol contains formatted date and strike.")
            else:
                print("❌ CHECK FAILED: Display Symbol is incorrect.")

            if order_response.get('side') == 'SELL':
                print("✅ CHECK PASSED: Order Side is SELL.")
            else:
                print(f"❌ CHECK FAILED: Order Side is {order_response.get('side')}.")

            # 5. Verify Position Creation
            # The order_service.place_order calls execute_order which creates/updates positions
            print("\n[Step 4] Checking Positions:")
            status, positions = position_service.get_all_open_positions(user.id)
            
            # Find the position corresponding to this order
            found = False
            for p in positions:
                # Check for matching contract
                if p['symbol'] == 'NIFTY' and p.get('strike_price') == 25000.0 and p.get('option_type') == 'CE':
                    print(f"\nFound Matching Position for {p['display_symbol']}:")
                    print(f" - Display Symbol: {p.get('display_symbol')}")
                    print(f" - Net Qty: {p.get('net_quantity')}")
                    print(f" - Type: {p.get('option_type')}")
                    print(f" - Strike: {p.get('strike_price')}")
                    
                    if "26 DEC 25000 CE" in p.get('display_symbol', ''):
                        print("✅ CHECK PASSED: Position Display Symbol is correct.")
                    else:
                        print("❌ CHECK FAILED: Position Display Symbol is incorrect.")
                        
                    found = True
                    break
            
            if not found:
                print("❌ CHECK FAILED: Could not find the specific option position.")
                print("Listing all positions for debug:")
                for p in positions:
                    print(f" - {p.get('display_symbol')} ({p.get('net_quantity')})")

        except Exception as e:
            print(f"\n❌ FATAL ERROR TEST FAILED: {str(e)}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    run_verification()
