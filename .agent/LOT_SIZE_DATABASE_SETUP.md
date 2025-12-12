# Lot Size Database Setup

## Problem
The `stock_master` table was missing or had incorrect lot sizes for NSE indices and F&O stocks, causing:
- ❌ Max Profit showing ₹154 instead of ₹10,818
- ❌ Margin showing ₹160k instead of ₹9.6L
- ❌ POP showing 0.8% instead of 44%

## Solution
Created database management tools to populate and verify lot sizes.

## Commands Available

### 1. Check Current Lot Sizes
```bash
cd backend
flask lot-sizes check
```

This will show:
- Current lot sizes in database for indices (NIFTY, BANKNIFTY, etc.)
- Current lot sizes for top F&O stocks
- Summary of how many entries have lot_size data

### 2. Populate Lot Sizes
```bash
cd backend
flask lot-sizes populate
```

This will:
- Update/Create entries for all NSE indices with correct lot sizes
- Update/Create entries for top 50 F&O stocks
- Commit changes to database

## Lot Sizes Being Set

### Indices
| Symbol | Lot Size |
|--------|----------|
| NIFTY | 50 |
| BANKNIFTY | 15 |
| FINNIFTY | 40 |
| MIDCPNIFTY | 75 |
| SENSEX | 10 |
| BANKEX | 15 |

### Top F&O Stocks (Sample)
| Symbol | Lot Size |
|--------|----------|
| RELIANCE | 250 |
| TCS | 150 |
| HDFCBANK | 550 |
| INFY | 300 |
| ICICIBANK | 1375 |
| BHARTIARTL | 1800 |
| ITC | 1600 |

## Backend Code Updated

### 1. Option Chain API (`app/routes/option_chain.py`)
- Added `LOT_SIZE_MAP` with correct NSE lot sizes
- **Changed default from 1 to 50** (Nifty lot size)
- Queries database first, falls back to map
- Returns `lot_size` in API response

### 2. Strategy Calculator API (`app/routes/strategy_calculator.py`)
- **Changed default from 1 to 50** in both endpoints
- Uses lot_size from frontend (which comes from option chain API)

### 3. CLI Commands (`app/cli/lot_sizes.py`)
- `flask lot-sizes check` - Verify current state
- `flask lot-sizes populate` - Update database

## How to Run

1. **Check current database state:**
   ```powershell
   cd E:\min\Broker\backend
   flask lot-sizes check
   ```

2. **Populate lot sizes:**
   ```powershell
   cd E:\min\Broker\backend
   flask lot-sizes populate
   ```

3. **Verify:**
   ```powershell
   flask lot-sizes check
   ```

## Expected Results After Running

Once populated, Short Straddle @ 26050 should show:
- ✅ **Max Profit**: ₹10,818 (7,710 × 1.5 with fees)
- ✅ **Margin**: ~₹9.6 Lakhs
- ✅ **Net Premium**: ₹7,710 (154.20 × 50)
- ✅ **POP**: ~44%

## Data Flow (All Dynamic, Python-Based)

```
User selects NIFTY
    ↓
Frontend calls /api/v1/option-chain/data
    ↓
Backend checks StockMaster table for lot_size
    ↓
Fallback to LOT_SIZE_MAP if not in DB
    ↓
Returns: {symbol: "NIFTY", lot_size: 50, strikes: [...]}
    ↓
Frontend passes lot_size to strategy calculator
    ↓
Backend Black-Scholes calculations use lot_size = 50
    ↓
Returns accurate: margin, profit, POP
    ↓
Frontend displays backend values (NO frontend calculations)
```

## Files Modified

1. ✅ `backend/app/routes/option_chain.py` - Lot size mapping + default
2. ✅ `backend/app/routes/strategy_calculator.py` - Default changed to 50
3. ✅ `backend/app/cli/lot_sizes.py` - New CLI commands
4. ✅ `backend/app/cli/__init__.py` - Package init
5. ✅ `backend/app/__init__.py` - Registered CLI commands
6. ✅ `backend/scripts/populate_lot_sizes.py` - Standalone script (optional)
7. ✅ `backend/scripts/check_lot_sizes.py` - Check script (optional)

## Notes

- StockMaster table already has `lot_size` column (no migration needed)
- Backend now has smart defaults, so frontend doesn't calculate anything
- All calculations remain in Python (Black-Scholes, margin, Greeks, etc.)
