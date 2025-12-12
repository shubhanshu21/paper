# LOT SIZE FIX - COMPLETE SUMMARY

## Issue
Max Profit showing **₹2,617.50** instead of **₹3,926.25** for MIDCPNIFTY Short Strangle

## Root Cause
Backend was using **lot_size = 50** (Nifty) instead of **lot_size = 75** (MIDCPNIFTY)

## Math Verification
```
Strategy: Sell 26200 CE @ 28.65 + Sell 25900 PE @ 23.7
Total Premium = 52.35

WRONG (lot_size = 50): 52.35 × 50 = ₹2,617.50 ❌
CORRECT (lot_size = 75): 52.35 × 75 = ₹3,926.25 ✅
```

## Fixes Applied

### 1. Backend - Improved Symbol Matching (`option_chain.py`)
```python
LOT_SIZE_MAP = {
    'NIFTY': 50,
    'NIFTY50': 50,
    'BANKNIFTY': 15,
    'FINNIFTY': 40,
    'MIDCPNIFTY': 75,      # ✅ Added
    'MIDCAP': 75,          # ✅ Added
    'NIFTYMIDCAP': 75,     # ✅ Added
    'SENSEX': 10,
    'BANKEX': 15
}

# Normalize symbol (remove spaces, uppercase)
normalized_symbol = symbol.upper().replace(' ', '').replace('_', '')
lot_size = LOT_SIZE_MAP.get(normalized_symbol, 50)
```

### 2. Backend - Fixed Max Profit Calculation (`options_pnl.py`)
```python
# Now checks:
- All strikes
- Spot price
- Midpoints between strikes  ← CRITICAL for short strategies
- Near-strike points
- Range around spot
```

### 3. Database - Added MIDCPNIFTY
```bash
flask lot-sizes populate
```
Added MIDCPNIFTY with lot_size = 75

### 4. Frontend - Defaults Changed
- `StrategyBuilder.tsx`: lot_size = 1 → 50
- `OptionChainWithSearch.tsx`: fallback 1 → 50

### 5. Added Debug Logging
Backend now logs:
```
[OPTION CHAIN] Symbol: MIDCPNIFTY, Normalized: MIDCPNIFTY, Mapped lot_size: 75
```

## Testing Checklist

Test each index with their correct lot sizes:

| Index | Lot Size | Test Strategy | Expected Max Profit |
|-------|----------|---------------|---------------------|
| NIFTY | 50 | Short Straddle 26050 | (84.15+70.05) × 50 = ₹7,710 |
| MIDCPNIFTY | 75 | Short Strangle 26200/25900 | (28.65+23.7) × 75 = ₹3,926.25 |
| BANKNIFTY | 15 | Any | Premium × 15 |
| FINNIFTY | 40 | Any | Premium × 40 |

## Verification Steps

1. **Check Backend Logs:**
   - Look for `[OPTION CHAIN]` logs showing symbol and lot_size
   - Verify correct lot_size for each index

2. **Test API Response:**
   ```bash
   # Check option chain API returns correct lot_size
   curl http://localhost:5000/api/v1/option-chain/data \
     -d '{"symbol":"MIDCPNIFTY","expiry":"2025-12-16"}'
   
   # Should return: "lot_size": 75
   ```

3. **Frontend Verification:**
   - Select MIDCPNIFTY in option chain
   - Create short strangle strategy
   - Verify Max Profit = Premium × 75

## Files Modified

### Backend (3 files)
1. ✅ `backend/app/routes/option_chain.py` - Symbol normalization + expanded mapping
2. ✅ `backend/app/utils/options_pnl.py` - Fixed max_profit calculation
3. ✅ `backend/app/cli/lot_sizes.py` - Added MIDCPNIFTY

### Frontend (3 files) 
1. ✅ `frontend/src/components/PayoffChart.tsx` - Complete rewrite
2. ✅ `frontend/src/components/StrategyBuilder.tsx` - Default 50
3. ✅ `frontend/src/components/OptionChainWithSearch.tsx` - Fallback 50

### Database
1. ✅ Populated with `flask lot-sizes populate`

## Expected Behavior Now

1. **NIFTY** → lot_size = 50
2. **MIDCPNIFTY** → lot_size = 75
3. **BANKNIFTY** → lot_size = 15
4. **FINNIFTY** → lot_size = 40

All calculations (Max Profit, Margin, P&L) will use **correct lot sizes**!

## If Still Wrong

Check backend logs for:
```
[OPTION CHAIN] Symbol: <SYMBOL>, Normalized: <NORMALIZED>, Mapped lot_size: <SIZE>
```

If lot_size is still wrong, it means:
- Symbol name doesn't match mapping (check what symbol is being sent)
- Need to add variation to LOT_SIZE_MAP
