"""
Service to automatically fetch and update NSE lot sizes.
Auto-updates market_config.json and database from NSE official CSV.
"""
import os
import json
import logging
import csv
import requests
import io
import time
from app.extensions import db
from app.models.stock_master import StockMaster

logger = logging.getLogger(__name__)

NSE_LOT_SIZE_URL = "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv"

def fetch_and_update_lot_sizes():
    """
    Downloads the latest lot size CSV from NSE and updates the system.
    Returns: (bool, message)
    """
    try:
        logger.info("[MARKET CONFIG] Fetching latest lot sizes from NSE...")
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(NSE_LOT_SIZE_URL, headers=headers, timeout=10)
        
        if response.status_code != 200:
            msg = f"Failed to download NSE CSV. Status: {response.status_code}"
            logger.error(f"[MARKET CONFIG] {msg}")
            return False, msg
            
        content = response.content.decode('utf-8-sig', errors='ignore').strip()
        
        # Extremely permissve parser
        try:
            lines = [l for l in content.splitlines() if l.strip()]
            
            # Find header row
            header_row = 0
            s_idx = 1 # Default symbol index
            l_idx = 2 # Default lot index
            
            for i, line in enumerate(lines[:20]):
                clean_line = line.upper().replace('"', '')
                if 'SYMBOL' in clean_line:
                    header_row = i
                    parts = clean_line.split(',')
                    for idx, part in enumerate(parts):
                        if 'SYMBOL' in part: s_idx = idx
                        if 'LOT' in part: l_idx = idx
                    break
            
            new_lot_sizes = {}
            for line in lines[header_row+1:]:
                if not line.strip(): continue
                parts = line.split(',')
                
                if len(parts) <= max(s_idx, l_idx): continue
                
                symbol = parts[s_idx].strip().upper().replace('"', '')
                lot_str = parts[l_idx].strip().replace('"', '')
                
                if not symbol or 'SYMBOL' in symbol: continue
                
                try:
                    lot = int(lot_str)
                    new_lot_sizes[symbol] = lot
                except ValueError:
                    continue
                    
            logger.info(f"[MARKET CONFIG] Parsed {len(new_lot_sizes)} instruments from NSE CSV")
            
            if not new_lot_sizes:
                return False, "Parsed 0 instruments"
                
        except Exception as e:
            return False, f"Parser Error: {e}"
        
        # Update market_config.json
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'config', 'market_config.json')
        
        current_config = {}
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    current_config = json.load(f)
            except: pass
        
        if 'lot_sizes' not in current_config:
            current_config['lot_sizes'] = {}
            
        updated_count = 0
        for symbol, lot in new_lot_sizes.items():
            current_config['lot_sizes'][symbol] = lot
            updated_count += 1
            if symbol in ['NIFTY', 'BANKNIFTY', 'RELIANCE']:
                 logger.info(f"[MARKET CONFIG] Found: {symbol} = {lot}")

        current_config['metadata'] = {
            "description": "NSE Market Configuration",
            "last_updated": time.strftime("%Y-%m-%d"),
            "source": "NSE Official CSV Auto-Sync"
        }
        
        with open(config_path, 'w') as f:
            json.dump(current_config, f, indent=4)
            
        # Update Database
        db_updated = 0
        from app import create_app
        app = create_app() # Ensure app context
        
        with app.app_context():
            for symbol, lot in new_lot_sizes.items():
                stock = StockMaster.query.filter_by(symbol=symbol).first()
                if stock:
                    if stock.lot_size != lot:
                        stock.lot_size = lot
                        db_updated += 1
                else:
                    new_stock = StockMaster(symbol=symbol, lot_size=lot, exchange='NSE')
                    db.session.add(new_stock)
                    db_updated += 1
            db.session.commit()
        
        msg = f"Success. Json Updated: {updated_count}, DB Updated: {db_updated}"
        logger.info(f"[MARKET CONFIG] {msg}")
        return True, msg
        
    except Exception as e:
        logger.error(f"[MARKET CONFIG] Error updating lot sizes: {e}")
        return False, str(e)

if __name__ == "__main__":
    fetch_and_update_lot_sizes()
