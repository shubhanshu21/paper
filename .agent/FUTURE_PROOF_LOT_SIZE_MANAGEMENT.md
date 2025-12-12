# FUTURE-PROOF LOT SIZE MANAGEMENT

## Problem
NSE changes lot sizes periodically (e.g., NIFTY changed from 25→75 in Nov 2024, will change to 65 in Jan 2026)

## Solution: 3-Tier System

### Tier 1: Database (Primary Source) ✅ IMPLEMENTED
- `stock_master` table has `lot_size` column
- Backend queries database first
- Can be updated via CLI: `flask lot-sizes populate`

### Tier 2: Hardcoded Map (Safety Fallback) ✅ IMPLEMENTED
- `backend/app/routes/option_chain.py` - LOT_SIZE_MAP
- Used only if database has no data
- Easy to update manually

### Tier 3: NSE API Auto-Sync (FUTURE ENHANCEMENT)
Automatically fetch lot sizes from NSE and update database.

## How to Handle Future Changes

### Method 1: Manual Update (Quick Fix)
When NSE announces lot size change:

1. **Update Backend Map:**
   ```python
   # backend/app/routes/option_chain.py
   LOT_SIZE_MAP = {
       'NIFTY': 65,  # Change from 75 to 65 in Jan 2026
       ...
   }
   ```

2. **Update CLI Tool:**
   ```python
   # backend/app/cli/lot_sizes.py
   INDICES_LOT_SIZES = {
       'NIFTY': 65,  # Update here too
       ...
   }
   ```

3. **Run Update:**
   ```bash
   flask lot-sizes populate
   ```

4. **Restart Backend**

### Method 2: Automated NSE Sync (RECOMMENDED)
Create a scheduled job to fetch lot sizes from NSE.

#### Implementation Steps:

1. **Create NSE Lot Size Fetcher:**
```python
# backend/app/services/nse_lot_size_sync.py
import requests
from app.models.stock_master import StockMaster
from app.extensions import db

def fetch_nse_lot_sizes():
    """Fetch current lot sizes from NSE API"""
    try:
        # NSE provides lot sizes in their derivatives page
        url = "https://www.nseindia.com/api/market-data-pre-open?key=FO"
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Accept': 'application/json'
        }
        
        response = requests.get(url, headers=headers)
        data = response.json()
        
        # Parse and update database
        # ... implementation
        
    except Exception as e:
        print(f"Error fetching NSE lot sizes: {e}")

def sync_lot_sizes():
    """Sync lot sizes from NSE to database"""
    lot_sizes = fetch_nse_lot_sizes()
    
    for symbol, lot_size in lot_sizes.items():
        stock = StockMaster.query.filter_by(symbol=symbol).first()
        if stock:
            if stock.lot_size != lot_size:
                print(f"⚠️  {symbol} lot size changed: {stock.lot_size} → {lot_size}")
                stock.lot_size = lot_size
        else:
            # Create new entry
            stock = StockMaster(
                symbol=symbol,
                lot_size=lot_size,
                exchange='NSE'
            )
            db.session.add(stock)
    
    db.session.commit()
```

2. **Add Flask CLI Command:**
```python
# backend/app/__init__.py
@app.cli.command("sync-lot-sizes")
def sync_lot_sizes_command():
    """Sync lot sizes from NSE"""
    from app.services.nse_lot_size_sync import sync_lot_sizes
    sync_lot_sizes()
    click.echo("✅ Lot sizes synced from NSE")
```

3. **Add Scheduled Task (Celery):**
```python
# backend/celery_worker.py
@celery.beat_schedule({
    'sync-lot-sizes-weekly': {
        'task': 'tasks.sync_lot_sizes',
        'schedule': crontab(day_of_week=1, hour=0, minute=0)  # Every Monday midnight
    }
})
def sync_lot_sizes():
    """Weekly sync of lot sizes"""
    from app.services.nse_lot_size_sync import sync_lot_sizes
    sync_lot_sizes()
```

### Method 3: Admin UI (BEST USER EXPERIENCE)
Add admin panel to manage lot sizes.

#### Features:
- View all instruments and lot sizes
- Edit lot sizes manually
- Sync from NSE with one click
- View change history
- Get notifications when NSE lot sizes change

## Current Solution Summary

### ✅ What's Working Now:
1. **Database-Driven**: All lot sizes stored in `stock_master` table
2. **Multi-Variation Matching**: Backend tries multiple symbol variations
3. **Fallback Map**: Hardcoded lot sizes as safety net
4. **Updated to Current NSE Standards**:
   - NIFTY = 75 ✅
   - BANKNIFTY = 15 ✅
   - FINNIFTY = 40 ✅
   - MIDCPNIFTY = 75 ✅

### 📋 Maintenance Checklist

#### When NSE Announces Lot Size Change:
- [ ] Check NSE circular for new lot sizes
- [ ] Update `backend/app/routes/option_chain.py` LOT_SIZE_MAP
- [ ] Update `backend/app/cli/lot_sizes.py` INDICES_LOT_SIZES
- [ ] Run `flask lot-sizes populate`
- [ ] Update frontend defaults if needed
- [ ] Test with real trades
- [ ] Restart backend

#### Monthly Review:
- [ ] Check NSE website for upcoming changes
- [ ] Compare database lot sizes with current NSE data
- [ ] Run `flask lot-sizes check` to verify

## Recommended Next Steps

1. **Immediate (Done ✅)**:
   - Fixed NIFTY lot size to 75
   - All calculations now match Dhan

2. **Short Term (This Week)**:
   - Create NSE lot size sync service
   - Add Flask CLI command for manual sync
   - Document the process

3. **Medium Term (This Month)**:
   - Add admin UI for lot size management
   - Implement change notifications
   - Add lot size history tracking

4. **Long Term (Next Quarter)**:
   - Automated weekly sync via Celery
   - Email alerts for lot size changes
   - API endpoint to fetch lot sizes

## Testing

After any lot size update:
```bash
# 1. Check database
flask lot-sizes check

# 2. Test API
curl -X POST http://localhost:5000/api/v1/option-chain/data \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NIFTY","expiry":"2025-12-16"}' \
  | grep lot_size

# 3. Test strategy calculation
# Use Strategy Builder and verify Max Profit matches Dhan
```

## Important URLs

- NSE Derivatives: https://www.nseindia.com/products-services/indices-derivatives
- NSE Circulars: https://www.nseindia.com/regulations?type=circulars
- Lot Size Info: https://www.nseindia.com/market-data/legend-of-equity-derivatives-segment

## Notes

- NSE typically announces lot size changes 3-6 months in advance
- Changes usually happen at start of new quarter
- Always verify with NSE official circulars before updating
- Test in staging environment before production updates
