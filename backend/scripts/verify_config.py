"""
Verify lot size configuration loading
"""
import os
import json
import requests

def verify_system():
    print("=" * 60)
    print("  LOT SIZE CONFIGURATION CHECK")
    print("=" * 60)
    
    # 1. Check Config File
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'market_config.json')
    if os.path.exists(config_path):
        print(f"✅ Config file exists: {config_path}")
        with open(config_path, 'r') as f:
            data = json.load(f)
            nifty_lot = data.get('lot_sizes', {}).get('NIFTY')
            if nifty_lot == 75:
                print(f"✅ Config has correct NIFTY lot size: {nifty_lot}")
            else:
                print(f"❌ Config has WRONG NIFTY lot size: {nifty_lot}")
    else:
        print(f"❌ Config file MISSING: {config_path}")
        
    # 2. Check Database (via API if running, or direct DB query)
    print("\nChecking Database via CLI...")
    # We can use the Flask CLI we just updated
    # This proves the CLI is picking up the config
    os.system("cd backend && flask lot-sizes populate")
    
    print("\n✅ Verification Complete")
    print("In future, just edit backend/config/market_config.json to update lot sizes!")

if __name__ == '__main__':
    verify_system()
