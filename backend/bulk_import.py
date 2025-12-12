#!/usr/bin/env python3
"""
Bulk CSV Import - All Rows at Once
Simple and efficient bulk insert for StockMaster
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import requests
from app import create_app, db
from app.models.stock_master import StockMaster
from app.utils.logger import get_logger

logger = get_logger('bulk_import')

def bulk_import_all():
    try:
        app = create_app()
        with app.app_context():
            # Clear existing data
            logger.info("Clearing existing data...")
            StockMaster.query.delete()
            db.session.commit()
            
            # Download CSV
            logger.info("Downloading CSV...")
            url = "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
            response = requests.get(url, timeout=300)
            response.raise_for_status()
            
            # Read entire CSV at once
            logger.info("Reading CSV data...")
            df = pd.read_csv(pd.StringIO(response.text))
            
            logger.info(f"Total records to import: {len(df)}")
            logger.info(f"CSV columns: {list(df.columns)}")
            
            # Prepare data for bulk insert
            records = []
            for index, row in df.iterrows():
                if index % 1000 == 0:
                    logger.info(f"Preparing record {index}/{len(df)}")
                
                # Map CSV to our simplified StockMaster structure
                record = {
                    'symbol': str(row.get('SYMBOL_NAME', '')).strip() if pd.notna(row.get('SYMBOL_NAME')) else None,
                    'isin': str(row.get('ISIN', '')).strip() if pd.notna(row.get('ISIN')) else None,
                    'exchange': map_exchange(str(row.get('EXCH_ID', '')).strip()) if pd.notna(row.get('EXCH_ID')) else None,
                    'company_name': str(row.get('DISPLAY_NAME', '')).strip() if pd.notna(row.get('DISPLAY_NAME')) else str(row.get('SYMBOL_NAME', '')).strip() if pd.notna(row.get('SYMBOL_NAME')) else None,
                    'segment': str(row.get('SEGMENT', '')).strip() if pd.notna(row.get('SEGMENT')) else None,
                    'instrument_type': str(row.get('INSTRUMENT_TYPE', '')).strip() if pd.notna(row.get('INSTRUMENT_TYPE')) else None,
                    'security_id': int(row.get('SECURITY_ID', 0)) if pd.notna(row.get('SECURITY_ID')) and str(row.get('SECURITY_ID')).strip() else None,
                    'exchange_segment': create_exchange_segment(row) if pd.notna(row.get('EXCH_ID')) and pd.notna(row.get('SEGMENT')) else None,
                    'is_active': True
                }
                
                # Only add if we have essential fields
                if record['symbol'] and record['exchange']:
                    records.append(record)
            
            logger.info(f"Prepared {len(records)} valid records for bulk insert")
            
            # Bulk insert using SQLAlchemy core
            logger.info("Starting bulk insert...")
            
            # Use raw SQL for maximum performance
            insert_sql = """
            INSERT INTO stock_master (
                symbol, isin, exchange, company_name, segment, 
                instrument_type, security_id, exchange_segment, is_active
            ) VALUES (
                :symbol, :isin, :exchange, :company_name, :segment,
                :instrument_type, :security_id, :exchange_segment, :is_active
            )
            """
            
            # Execute bulk insert in batches
            batch_size = 5000
            total_inserted = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                db.session.execute(db.text(insert_sql), batch)
                db.session.commit()
                
                total_inserted += len(batch)
                logger.info(f"Inserted {total_inserted}/{len(records)} records")
            
            # Verify results
            final_count = StockMaster.query.count()
            logger.info(f"✅ Bulk import completed! Total records: {final_count}")
            
            return True
            
    except Exception as e:
        logger.error(f"Error in bulk import: {e}")
        import traceback
        traceback.print_exc()
        return False

def map_exchange(exch_id):
    """Map EXCH_ID to exchange name"""
    exchange_map = {
        '0': 'NSE',
        '1': 'BSE', 
        '2': 'MCX',
        '3': 'NFO',
        '4': 'BFO',
        '5': 'CDS',
        '6': 'NCDEX'
    }
    return exchange_map.get(exch_id, 'UNKNOWN')

def create_exchange_segment(row):
    """Create exchange_segment from exchange and segment"""
    exch_id = str(row.get('EXCH_ID', '')).strip()
    segment = str(row.get('SEGMENT', '')).strip()
    
    exchange = map_exchange(exch_id)
    if exchange and segment:
        return f"{exchange}_{segment}"
    return None

if __name__ == "__main__":
    success = bulk_import_all()
    sys.exit(0 if success else 1)
