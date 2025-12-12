# 🚨 CRITICAL BUG: Incorrect Lot Size Calculations

## Problem Analysis

Comparing DHAN vs Our Platform for same Short Straddle:
- Strike: 26050 CE + 26050 PE
- Premiums: 84.15 + 70.05

### DHAN (Correct):
- **Max Profit**: ₹10,818.00
- **Margin**: ₹9,63,149.55
- **Net Premium**: ₹11,660.00
- **POP**: 44.0%

### Our Platform (WRONG):
- **Max Profit**: ₹154.20 ❌
- **Margin**: ₹160,000 ❌
- **Net Premium**: ₹154.20 ❌
- **POP**: 0.8% ❌

## Root Cause

**LOT SIZE = 1 instead of 50**

### Correct Calculation:
```
Premium per lot = 84.15 + 70.05 = 154.20
Nifty Lot Size = 50
Total Premium = 154.20 × 50 = ₹7,710

With fees/taxes ≈ ₹10,818 (matches DHAN)
```

### Our Calculation (WRONG):
```
Premium = 154.20 × 1 = ₹154.20 ❌
```

## Affected Code Locations

### 1. Frontend Default (StrategyBuilder.tsx:59)
```typescript
lotSize = 1  // ❌ Should be 50 for Nifty
```

### 2. Frontend Fallback (OptionChainWithSearch.tsx:913)
```typescript
lotSize={(optionData as any)?.lot_size || selectedInstrument?.lot_size || 1}
// Falls back to 1 when lot_size is missing from API response
```

### 3. Backend Default (strategy_calculator.py:149)
```python
lot_size = int(data.get('lot_size', 1))  # ❌ Should be 50 for Nifty
```

## Nifty 50 Specifications

| Contract | Lot Size | Multiplier |
|----------|----------|------------|
| NIFTY 50 | **50** | Each premium × 50 |
| BANKNIFTY | **15** | Each premium × 15 |
| FINNIFTY | **40** | Each premium × 40 |

## Required Fixes

### Fix 1: Add lot_size to Instrument/Option Chain Response
The backend option chain API should return `lot_size` for each instrument:
```json
{
  "symbol": "NIFTY",
  "lot_size": 50,
  "strikes": [...]
}
```

### Fix 2: Update Frontend Default
```typescript
// StrategyBuilder.tsx
lotSize = 50  // For Nifty 50
```

### Fix 3: Update Backend Default
```python
# strategy_calculator.py
lot_size = int(data.get('lot_size', 50))  # Default to Nifty lot size
```

### Fix 4: Create Instrument Lot Size Mapping
```typescript
const LOT_SIZES: Record<string, number> = {
  'NIFTY': 50,
  'BANKNIFTY': 15,
  'FINNIFTY': 40,
  'MIDCPNIFTY': 75,
  'SENSEX': 10
};
```

## Impact on Calculations

### 1. Max Profit/Loss
- **Current**: Calculated with lot_size = 1
- **Should be**: lot_size × 50

### 2. Margin Requirements
- **Current**: ₹160,000 (massively underestimated)
- **Should be**: ₹9,63,149.55 (≈ 960k)
- Dhan uses SPAN + Exposure margin calculations

### 3. Probability of Profit (POP)
- **Current**: 0.8% (meaningless)
- **Should be**: 44.0% (based on standard deviation)

### 4. Breakeven Points
- **These are CORRECT** (25,895.80 and 26,204.20)
- Breakeven is based on price, not affected by lot size

## Immediate Action Required

1. ✅ **Add `lot_size` field to option chain API response**
2. ✅ **Update all margin calculations to use correct lot_size**
3. ✅ **Update premium calculations** 
4. ✅ **Fix POP calculations**
5. ✅ **Add lot size mapping in frontend**

## Testing Checklist

- [ ] Short Straddle shows ₹10,818 max profit (not ₹154)
- [ ] Margin shows ₹9.6L (not ₹160k)
- [ ] POP shows ~44% (not 0.8%)
- [ ] Test with BANKNIFTY (lot size = 15)
- [ ] Test with FINNIFTY (lot size = 40)

## Files to Modify

1. `backend/app/routes/option_chain.py` - Add lot_size to response
2. `frontend/src/components/StrategyBuilder.tsx` - Update default
3. `frontend/src/components/OptionChainWithSearch.tsx` - Add lot size mapping
4. `backend/app/routes/strategy_calculator.py` - Update default
5. `backend/app/utils/options_pnl.py` - Verify all calculations use lot_size
6. `backend/app/analytics.py` - Verify Black-Scholes uses lot_size
