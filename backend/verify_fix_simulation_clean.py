
import sys
import os
from datetime import datetime, date

# Add the backend directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.getcwd(), 'app')))

from app import create_app, db
from app.services.order_service import order_service
from app.services.position_service import position_service
from app.models import User
import time

app = create_app()

def run_verification():
    with app.app_context():
        print("-" * 50)
        print("VERIFICATION START")
        print("-" * 50)

        user = User.query.first()
        if not user:
            print("ERROR: No user found.")
            return

        # NIFTY 25000 CE, SELL
        expiry_str = "2025-12-26"
        payload = {
            'symbol': 'NIFTY',
            'order_type': 'LIMIT',
            'order_mode': 'SELL',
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

        print("Sending Payload:")
        print(payload)

        try:
            # Execute
            order_response = order_service.place_order(user.id, payload)
            
            print("\nOrder Created ID:", order_response['orderId'])
            print("Display Symbol:", order_response.get('display_symbol'))
            print("Contract Symbol:", order_response.get('contractSymbol'))
            print("Side:", order_response.get('side'))
            
            if "26 DEC 25000 CE" in order_response.get('display_symbol', ''):
                print("[PASS] Display Symbol format is correct.")
            else:
                print("[FAIL] Display Symbol format is INVALID.")

            if order_response.get('side') == 'SELL':
                print("[PASS] Order Side is SELL.")
            else:
                print("[FAIL] Order Side is NOT SELL.")

            # Positions
            status, positions = position_service.get_all_open_positions(user.id)
            
            found = False
            for p in positions:
                if p['symbol'] == 'NIFTY' and p.get('strike_price') == 25000.0 and p.get('option_type') == 'CE':
                    print("\nFound Position:")
                    print("Display Symbol:", p.get('display_symbol'))
                    print("Net Qty:", p.get('net_quantity'))
                    
                    if "26 DEC 25000 CE" in p.get('display_symbol', ''):
                        print("[PASS] Position Display Symbol is correct.")
                    else:
                        print("[FAIL] Position Display Symbol is INVALID.")
                    found = True
                    break
            
            if not found:
                print("[FAIL] Position not found.")
                # print all for debug
                print("All positions:", [p.get('display_symbol') for p in positions])

        except Exception as e:
            print("ERROR:", str(e))
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    run_verification()
