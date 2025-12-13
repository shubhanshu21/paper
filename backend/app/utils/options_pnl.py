from app.utils.options_calculator import calculate_option_fair_value


def _price_range(spot, strike, points=101, is_index=None):
    """Generate price range for payoff calculation.
    Uses Dhan-style percentage ranges:
    - Indices: ±5% of spot
    - Stocks: ±10% of spot
    """
    base = float(spot or 0)
    if base <= 0:
        base = float(strike or 0)
    if base <= 0:
        base = 100.0
    
    # Detect if index based on spot price if not specified
    if is_index is None:
        is_index = base > 10000
    
    # Use percentage-based span like Dhan
    if is_index:
        span = 0.05  # ±5% for indices
    else:
        span = 0.10  # ±10% for stocks
    
    lo = max(1.0, base * (1.0 - span))
    hi = base * (1.0 + span)
    
    # Ensure strike is included
    strike_val = float(strike or 0)
    if strike_val > 0:
        lo = min(lo, strike_val - (base * 0.01))
        hi = max(hi, strike_val + (base * 0.01))
    
    step = (hi - lo) / (points - 1)
    return [lo + i * step for i in range(points)]


def _call_intrinsic(price, strike):
    return max(0.0, float(price) - float(strike))


def _put_intrinsic(price, strike):
    return max(0.0, float(strike) - float(price))


def calculate_option_payoff(position_type, option_type, strike, spot, premium, lots, lot_size=1):
    prices = _price_range(spot, strike)
    out = []
    multiplier = int(lots) * int(lot_size)
    for p in prices:
        if str(option_type).upper() in ['CE', 'CALL']:
            intrinsic = _call_intrinsic(p, strike)
        else:
            intrinsic = _put_intrinsic(p, strike)
        if str(position_type).upper() in ['LONG', 'BUY']:
            pnl = (intrinsic - float(premium)) * multiplier
        else:
            pnl = (float(premium) - intrinsic) * multiplier
        out.append({'price': float(p), 'pnl': float(pnl)})
    return out


def _combine_payoffs(legs, prices, lot_size=1):
    # Initialize total PnL array
    total = [0.0] * len(prices)
    
    for leg in legs:
        # Determine position and option type with robust fallbacks
        action = str(leg.get('action', '')).upper()
        pos = str(leg.get('position_type', '')).upper()
        
        # If position_type not strictly set, derive from action
        if not pos and action:
            if 'BUY' in action or 'LONG' in action:
                pos = 'LONG'
            else:
                pos = 'SHORT'
        
        # Default to SHORT if still unknown (standard for writing strategies)
        if pos not in ['LONG', 'SHORT']:
            # Fallback based on typical usage
            pos = 'SHORT'
            
        opt = str(leg.get('option_type', '')).upper()
        if 'CALL' in opt or 'CE' in opt:
            opt = 'CE'
        elif 'PUT' in opt or 'PE' in opt:
            opt = 'PE'
            
        strike = float(leg.get('strike', 0))
        premium = float(leg.get('premium', 0))
        lots = int(leg.get('lots') or leg.get('quantity') or 1)
        
        multiplier = lots * int(lot_size)

        # Calculate PnL for this leg across all prices
        for i, p in enumerate(prices):
            intrinsic = 0.0
            if opt == 'CE':
                intrinsic = max(0.0, float(p) - strike)
            else:
                intrinsic = max(0.0, strike - float(p))
            
            leg_pnl = 0.0
            if pos == 'LONG':
                leg_pnl = (intrinsic - premium) * multiplier
            else:
                leg_pnl = (premium - intrinsic) * multiplier
                
            total[i] += leg_pnl
            
    return total



def _combine_payoffs_today(legs, prices, days_to_expiry=1, current_iv=0.15, lot_size=1):
    # Initialize total PnL array
    total = [0.0] * len(prices)
    
    # Time in years
    t = max(0.001, float(days_to_expiry) / 365.0)
    
    for leg in legs:
        # Determine position and option type with robust fallbacks
        action = str(leg.get('action', '')).upper()
        pos = str(leg.get('position_type', '')).upper()
        
        # If position_type not strictly set, derive from action
        if not pos and action:
            pos = 'LONG' if ('BUY' in action or 'LONG' in action) else 'SHORT'
        if pos not in ['LONG', 'SHORT']: pos = 'SHORT'
            
        opt = str(leg.get('option_type', '')).upper()
        if 'CALL' in opt or 'CE' in opt: opt = 'CE'
        elif 'PUT' in opt or 'PE' in opt: opt = 'PE'
            
        strike = float(leg.get('strike', 0))
        premium = float(leg.get('premium', 0))
        lots = int(leg.get('lots') or leg.get('quantity') or 1)
        
        multiplier = lots * int(lot_size)

        # Calculate PnL for this leg across all prices using Black Scholes
        for i, p in enumerate(prices):
            # Fair Value of option at price p
            # We assume constant IV across strike/skew for simplicity (flat surface)
            fair_value = calculate_option_fair_value(float(p), strike, t, current_iv, opt)
            
            leg_pnl = 0.0
            if pos == 'LONG':
                leg_pnl = (fair_value - premium) * multiplier
            else:
                leg_pnl = (premium - fair_value) * multiplier
                
            total[i] += leg_pnl
            
    return total


def generate_payoff_chart_data(holdings, current_iv=0.15, days_to_expiry=1, lot_size=1):
    if not holdings:
        return {'prices': [], 'pnl': [], 'pnl_today': [], 'max_profit': 0.0, 'max_loss': 0.0, 'breakeven_points': [], 'net_cost': 0.0, 'required_margin': 0.0, 'sd_levels': {}}
    
    import math
    
    # Extract key price points (Strikes + Spot)
    strikes = sorted(list(set([float(h.get('strike', 0)) for h in holdings])))
    spot = float(holdings[0].get('spot') or 0)
    
    # Detect if index or stock (indices have spot > 10000)
    is_index = spot > 10000
    
    # ========== SD-BASED PRICE RANGE CALCULATION (Dhan/Sensibull Style) ==========
    # Formula: σ = Spot × IV × √(DTE / 365)
    # Using 365 calendar days (industry standard for option time decay)
    
    # Apply IV floor based on instrument type
    if is_index:
        effective_iv = max(current_iv, 0.12)  # Min 12% for indices (typical VIX floor)
    else:
        effective_iv = max(current_iv, 0.20)  # Min 20% for stocks (higher volatility)
    
    # Calculate expected 1σ move
    time_factor = math.sqrt(max(1, days_to_expiry) / 365.0)
    sigma_move = spot * effective_iv * time_factor
    
    # SD Levels for chart bands
    sd_levels = {
        '-2σ': round(spot - 2 * sigma_move, 2),
        '-1σ': round(spot - sigma_move, 2),
        '+1σ': round(spot + sigma_move, 2),
        '+2σ': round(spot + 2 * sigma_move, 2),
    }
    
    # ========== X-AXIS RANGE: Percentage of spot price (Dhan style) ==========
    # Analyzed from Dhan screenshots:
    # - NIFTY (index): X range is ~±5% of spot
    # - RELIANCE (stock): X range is ~±10% of spot
    
    if is_index:
        range_pct = 0.05  # ±5% for indices
    else:
        range_pct = 0.10  # ±10% for stocks
    
    lo = spot * (1 - range_pct)
    hi = spot * (1 + range_pct)
    
    # Ensure strikes are included with small buffer
    if strikes:
        min_strike = min(strikes)
        max_strike = max(strikes)
        lo = min(lo, min_strike - (spot * 0.01))
        hi = max(hi, max_strike + (spot * 0.01))
    
    # Ensure positive values
    lo = max(lo, 1)
    
    # ========== GENERATE PRICE SERIES ==========
    points = 100
    step = (hi - lo) / (points - 1)
    prices = [lo + i * step for i in range(points)]
    
    # IMPORTANT: Ensure EXACT Strike prices and Spot are in the series to capture sharp peaks
    critical_prices = set(strikes)
    if spot > 0: critical_prices.add(spot)
    
    # Merge critical prices into the list and resort
    full_prices = sorted(list(set(prices) | critical_prices))
    
    # Calculate Expiry PnL
    pnl = _combine_payoffs(holdings, full_prices, lot_size=lot_size)
    
    # Calculate Today's PnL
    pnl_today = _combine_payoffs_today(holdings, full_prices, days_to_expiry, current_iv, lot_size=lot_size)
    
    # Recalculate theoretical limits
    max_profit = calculate_max_profit(holdings, lot_size=lot_size)
    max_loss = calculate_max_loss(holdings, lot_size=lot_size)
    be = calculate_breakeven_points_from_series(full_prices, pnl)

    # Calculate net cost (initial premium paid/received)
    net_cost = 0.0
    for h in holdings:
        premium = float(h.get('premium', 0))
        lots = int(h.get('lots') or h.get('quantity') or 1)
        pos = str(h.get('position_type', '')).upper()
        if not pos and h.get('action'):
            pos = 'LONG' if h.get('action').lower() == 'buy' else 'SHORT'
        
        multiplier = lots * int(lot_size)
        
        if pos in ['LONG', 'BUY']:
            net_cost -= premium * multiplier # Premium paid is a cost
        else:
            net_cost += premium * multiplier # Premium received is a credit
    
    margin_data = calculate_margin(holdings, lot_size, current_iv, days_to_expiry)
    
    return {
        'prices': [float(x) for x in full_prices],
        'pnl': [float(y) for y in pnl],
        'pnl_today': [float(y) for y in pnl_today],
        'max_profit': max_profit,
        'max_loss': max_loss,
        'breakeven_points': be,
        'net_cost': net_cost,
        'required_margin': float(margin_data['final_margin']),
        'margin_breakdown': margin_data,
        'sd_levels': sd_levels  # SD price levels for chart bands
    }


def calculate_max_profit(strategy_holdings, lot_size=1):
    # Calculate net quantity for Calls and Puts
    # Long = +1, Short = -1
    net_calls = 0
    net_puts = 0
    
    for h in strategy_holdings:
        pos = h.get('position_type', '').upper()
        if not pos and h.get('action'):
             pos = 'LONG' if h.get('action').lower() == 'buy' else 'SHORT'
             
        opt = h.get('option_type', '').upper()
        if not opt and h.get('type'):
            opt = h.get('type', '').upper()
            
        if opt in ['CALL', 'CE']: opt = 'CE'
        elif opt in ['PUT', 'PE']: opt = 'PE'
        
        qty = int(h.get('lots') or h.get('quantity') or 1)
        sign = 1 if pos in ['LONG', 'BUY'] else -1
        
        if opt == 'CE':
            net_calls += qty * sign
        elif opt == 'PE':
            net_puts += qty * sign

    # If net calls > 0, unlimited upside profit
    if net_calls > 0:
        return 'Unlimited'
    
    # Check graph peaks at strikes and other critical points
    strikes = sorted(list(set([float(h.get('strike', 0)) for h in strategy_holdings])))
    if not strikes: return 0.0
    
    # Add spot
    spot = float(strategy_holdings[0].get('spot') or strikes[0])
    
    # For short strategies (strangle, straddle), max profit is usually at ATM/spot
    # Check: strikes, spot, between strikes, near strikes
    check_prices = []
    check_prices.extend(strikes)  # All strikes
    check_prices.append(spot)  # Spot price
    
    # Add points between strikes (important for short strategies)
    for i in range(len(strikes) - 1):
        mid = (strikes[i] + strikes[i+1]) / 2.0
        check_prices.append(mid)
    
    # Add near-strike points
    for s in strikes:
        check_prices.append(s - 0.1)
        check_prices.append(s + 0.1)
    
    # Add wider range for long strategies
    if net_calls < 0 or net_puts < 0:  # Short strategy
        # Add more points around spot
        check_prices.append(spot - 100)
        check_prices.append(spot + 100)
    else:  # Long strategy
        check_prices.append(strikes[0] * 0.5)  # Far OTM
        check_prices.append(strikes[-1] * 1.5)  # Far ITM
    
    # Calculate PnL at these points
    pnl_values = _combine_payoffs(strategy_holdings, check_prices, lot_size=lot_size)
    
    return float(max(pnl_values))


def calculate_max_loss(strategy_holdings, lot_size=1):
    net_calls = 0
    net_puts = 0
    
    for h in strategy_holdings:
        pos = h.get('position_type', '').upper()
        if not pos and h.get('action'):
             pos = 'LONG' if h.get('action').lower() == 'buy' else 'SHORT'
             
        opt = h.get('option_type', '').upper()
        if not opt and h.get('type'):
            opt = h.get('type', '').upper()
            
        if opt in ['CALL', 'CE']: opt = 'CE'
        elif opt in ['PUT', 'PE']: opt = 'PE'
        
        qty = int(h.get('lots') or h.get('quantity') or 1)
        sign = 1 if pos in ['LONG', 'BUY'] else -1
        
        if opt == 'CE':
            net_calls += qty * sign
        elif opt == 'PE':
            net_puts += qty * sign
            
    # Unlimited Loss Conditions:
    # 1. Net Short Calls (net_calls < 0) -> Loss as price goes up
    if net_calls < 0:
        return 'Unlimited'
        
    # 2. Net Short Puts (net_puts < 0) -> Loss as price goes down (to 0)
    # Usually displayed as Unlimited or 'Strike - Premium' if treating 0 as floor. 
    # Standard practice often says Unlimited for Short Put in simple tools.
    if net_puts < 0:
        return 'Unlimited'

    # If capped, find min of graph
    strikes = sorted(list(set([float(h.get('strike', 0)) for h in strategy_holdings])))
    if not strikes: return 0.0
    
    check_prices = strikes + [s + 0.1 for s in strikes] + [s - 0.1 for s in strikes]
    spot = float(strategy_holdings[0].get('spot') or strikes[0])
    check_prices.append(spot)
    
    pnl_values = _combine_payoffs(strategy_holdings, check_prices, lot_size=lot_size)
    
    return float(min(pnl_values))


def calculate_breakeven_points(strategy_holdings):
    data = generate_payoff_chart_data(strategy_holdings)
    return data['breakeven_points']


def calculate_breakeven_points_from_series(prices, pnl):
    out = []
    for i in range(1, len(prices)):
        y1 = pnl[i - 1]
        y2 = pnl[i]
        if y1 == 0.0:
            out.append(float(prices[i - 1]))
        elif y1 * y2 < 0:
            x1 = float(prices[i - 1])
            x2 = float(prices[i])
            m = (y2 - y1) / (x2 - x1)
            if m != 0:
                x0 = x1 - y1 / m
                out.append(float(x0))
    return out


def calculate_margin(holdings, lot_size=1, iv=0.15, days_to_expiry=1):
    """
    NSE-style SPAN Margin Logic (Scenario Analysis).
    """
    if not holdings:
        return {
            'final_margin': 0.0,
            'overall_margin': 0.0,
            'hedge_benefit': 0.0,
            'margin_breakdown': {'overall_margin': 0.0, 'hedge_benefit': 0.0, 'final_margin': 0.0}
        }

    spot = float(holdings[0].get('spot') or 0)
    
    # Standardize legs
    legs = []
    for h in holdings:
        l_type = 'CE' if str(h.get('option_type')).upper() in ['CE', 'CALL'] else 'PE'
        pos = str(h.get('position_type', '')).upper().strip()
        if not pos:
             # Fallback
             act = str(h.get('action', '')).upper()
             pos = 'SHORT' if 'SELL' in act else 'LONG'
        
        qty = int(h.get('lots') or h.get('quantity') or 1)
        legs.append({
            'type': l_type,
            'pos': pos,
            'strike': float(h.get('strike') or 0),
            'qty': qty
        })

    # Detect if this is an index (NIFTY, BANKNIFTY) vs stock
    # Heuristic: Indices have spot > 10,000 (NIFTY ~24000, BANKNIFTY ~52000)
    # Stocks typically have spot < 5,000 (RELIANCE ~1550, TCS ~4000, etc.)
    is_index = spot > 10000
    
    # Different margin rates for indices vs stocks
    if is_index:
        exposure_rate = 0.02   # 2% for indices
        span_min_rate = 0.05   # 5% for indices (total ~7%)
    else:
        exposure_rate = 0.03   # 3% for stocks
        span_min_rate = 0.065  # 6.5% for stocks (total ~9.5%)
    
    # --- 1. EXPOSURE MARGIN ---
    exposure_margin = 0.0
    for leg in legs:
        if leg['pos'] == 'SHORT':
            contract_val = spot * float(lot_size) * leg['qty']
            exposure_margin += contract_val * exposure_rate

    # --- 2. SPAN MARGIN (Scenario Analysis) ---
    # We simulate 16 scenarios (Price vs Volatility) to find worst case loss
    
    # Professional Dynamic Parameters (Adaptive to VIX/IV)
    # For stocks, use higher PSR (Price Scan Range) than indices
    daily_vol = max(iv, 0.15) / 16.0  # Floor IV at 15% for stocks
    two_day_vol = daily_vol * 1.414   # sqrt(2)
    
    # NSE typically covers ~6 Sigma of 2-day vol or a fixed floor
    # For stocks: 15% floor (higher than 8.5% for indices)
    calculated_psr = two_day_vol * 6.0
    psr_pct = max(0.15, calculated_psr)  # Floor at 15% for stocks
    
    # 2. Volatility Scan Range (VSR): Risk of IV expansion
    vsr_pct = max(0.06, iv * 0.30)  # Min 6%, or 30% of current IV
    
    scenarios = []
    # Price steps: -1, -0.67, -0.33, 0, 0.33, 0.67, 1 (of PSR)
    price_steps = [-1.0, -0.67, -0.33, 0.0, 0.33, 0.67, 1.0]
    # Vol steps: Up, Down
    vol_steps = [1.0, -1.0] # +VSR, -VSR to IV (Standard SPAN tests both)
    
    # Helper for Theoretical Price
    t = max(days_to_expiry / 365.0, 0.0001)
    
    def get_leg_val(lg, s_spot, s_iv):
        # Corrected Argument Order: spot, strike, time, iv, option_type, r
        return calculate_option_fair_value(s_spot, lg['strike'], t, s_iv, lg['type'], 0.0)

    # Base Portfolio Value (Mark-to-Market baseline)
    base_portfolio_val = 0.0
    for leg in legs:
        val = get_leg_val(leg, spot, iv) * float(lot_size) * leg['qty']
        if leg['pos'] == 'LONG':
            base_portfolio_val += val
        else:
            base_portfolio_val -= val

    worst_loss = 0.0

    for p_step in price_steps:
        for v_step in vol_steps:
            sim_spot = spot * (1 + (psr_pct * p_step))
            sim_iv = iv * (1 + (vsr_pct * v_step))
            
            sim_val = 0.0
            for leg in legs:
                 # Recalculate Option Price
                 price = get_leg_val(leg, sim_spot, sim_iv)
                 notional = price * float(lot_size) * leg['qty']
                 
                 if leg['pos'] == 'LONG':
                     sim_val += notional
                 else:
                     sim_val -= notional
            
            # PnL = New - Old
            pnl = sim_val - base_portfolio_val
            
            if pnl < worst_loss:
                worst_loss = pnl

    span_margin = abs(worst_loss)
    
    # Minimum SPAN Floor (Short Option Minimum)
    # Uses dynamic rate based on index vs stock
    short_qty = sum(l['qty'] for l in legs if l['pos'] == 'SHORT')
    if short_qty > 0:
        min_per_lot = spot * float(lot_size) * span_min_rate
        span_margin = max(span_margin, short_qty * min_per_lot)

    final_margin = span_margin + exposure_margin
    
    # Overall Margin (Gross Estimation for UI)
    naked_span_sum = 0.0
    for leg in legs:
        if leg['pos'] == 'SHORT':
             notional = spot * float(lot_size) * leg['qty']
             # Naked loss estimate
             naked_span_sum += (notional * 0.14)
    
    overall_gross = naked_span_sum
    
    # Logic Update: If strategy is Purely Short (no Longs to hedge), Overall should match Final
    # (Brokers consider Correlation as base risk, not 'Hedge Benefit')
    has_long = any(l['pos'] == 'LONG' for l in legs)
    if not has_long:
        overall_gross = final_margin
    elif overall_gross < final_margin:
        overall_gross = final_margin

    hedge_benefit = max(0.0, overall_gross - final_margin)

    # Store result
    return {
        'final_margin': float(final_margin),
        'overall_margin': float(overall_gross),
        'hedge_benefit': float(hedge_benefit),
        'margin_breakdown': {
            'overall_margin': float(overall_gross),
            'hedge_benefit': float(hedge_benefit),
            'final_margin': float(final_margin)
        }
    }

def get_strategy_pnl_at_price(legs, price, lot_size=1):
    """Calculate total PnL of strategy at a specific price at expiry"""
    total_pnl = 0.0
    for leg in legs:
        action = str(leg.get('action', '')).upper()
        pos = 'LONG' if 'BUY' in action or 'LONG' in action else 'SHORT'
        
        opt = str(leg.get('option_type', '')).upper() # CE or PE
        if 'CALL' in opt or 'CE' in opt: opt = 'CE'
        else: opt = 'PE'
            
        strike = float(leg.get('strike', 0))
        premium = float(leg.get('premium', 0))
        lots = int(leg.get('lots') or leg.get('quantity') or 1)
        multiplier = lots * int(lot_size)
        
        intrinsic = 0.0
        if opt == 'CE':
            intrinsic = max(0.0, price - strike)
        else:
            intrinsic = max(0.0, strike - price)
            
        if pos == 'LONG':
            total_pnl += (intrinsic - premium) * multiplier
        else:
            total_pnl += (premium - intrinsic) * multiplier
            
    return total_pnl

def calculate_pop(legs, spot_price, iv, days_to_expiry, breakeven_points, lot_size=1):
    """
    Calculate Probability of Profit (POP) using Black-Scholes distribution.
    Assumes log-normal distribution of prices.
    """
    try:
        from scipy.stats import norm
        import math
        
        if not breakeven_points or days_to_expiry <= 0 or spot_price <= 0:
            return 0.0
            
        # Time to expiry in years
        t = days_to_expiry / 365.0
        
        # Calculate volatility-adjusted drift
        # Risk-free rate assumption (NSE typically 6-7%, but often omitted for short term)
        r = 0.0 # simplified
        
        # Sigma * sqrt(t)
        vol = iv * math.sqrt(t)
        if vol == 0: return 0.0
        
        # Function to get probability of price being below X
        # P(S_t < X) = N(d2)
        # d2 = (ln(X/S) - (r - 0.5*sigma^2)t) / (sigma*sqrt(t))
        # Note: Standard BS uses ln(S/X), so we flip for X/S
        def prob_below(price_target):
            # d2 = (math.log(spot_price / price_target) + (r - 0.5 * iv**2) * t) / vol
            # Prob(Spot > Target) = N(d2)
            # Prob(Spot < Target) = 1 - N(d2) = N(-d2)
            d2 = (math.log(spot_price / price_target) + (r - 0.5 * iv**2) * t) / vol
            return norm.cdf(-d2)

        # Sort BPs
        bps = sorted(list(set(breakeven_points)))
        
        # Create intervals: (-inf, bp1), (bp1, bp2), ..., (bpn, +inf)
        intervals = []
        intervals.append((-float('inf'), bps[0]))
        for i in range(len(bps)-1):
            intervals.append((bps[i], bps[i+1]))
        intervals.append((bps[-1], float('inf')))
        
        total_prob = 0.0
        
        for low, high in intervals:
            # Check if this interval is profitable
            test_price = 0
            if low == -float('inf'):
                test_price = bps[0] - 0.1 # Just below lowest BP
                if test_price < 0: test_price = 0
            elif high == float('inf'):
                test_price = bps[-1] + 0.1 # Just above highest BP
            else:
                test_price = (low + high) / 2.0
                
            pnl = get_strategy_pnl_at_price(legs, test_price, lot_size)
            
            if pnl > 0:
                # Add probability mass of this interval
                prob_high = 1.0 if high == float('inf') else prob_below(high)
                prob_low = 0.0 if low == -float('inf') else prob_below(low)
                
                total_prob += max(0.0, prob_high - prob_low)
                
        return min(max(total_prob * 100.0, 0.0), 100.0) # percentage
        
    except Exception as e:
        print(f"Error calculating POP: {e}")
        return 0.0
