from app.utils.options_calculator import calculate_option_fair_value


def _price_range(spot, strike, points=101, span=0.5): # Increased span to 50%
    base = float(spot or 0)
    if base <= 0:
        base = float(strike or 0)
    if base <= 0:
        base = 100.0
    lo = max(0.0, base * (1.0 - span))
    hi = base * (1.0 + span)
    
    # Ensure range covers all strikes in strategy if possible
    # (logic would require passing strategy legs, but broadening span is a good heuristic)
    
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
        return {'prices': [], 'pnl': [], 'pnl_today': [], 'max_profit': 0.0, 'max_loss': 0.0, 'breakeven_points': [], 'net_cost': 0.0, 'required_margin': 0.0}
    
    # Extract key price points (Strikes + Spot)
    strikes = sorted(list(set([float(h.get('strike', 0)) for h in holdings])))
    spot = float(holdings[0].get('spot') or 0)
    
    # Define range
    if strikes:
        min_strike = min(strikes)
        max_strike = max(strikes)
        center = spot if spot > 0 else (min_strike + max_strike) / 2
        
        # Ensure range is wide enough to show PnL shape (e.g. +/- 50% or fixed distance)
        # Use simple heuristic: 20% beyond extremes
        lo = min(center * 0.7, min_strike * 0.8)
        hi = max(center * 1.3, max_strike * 1.2)
    else:
        lo = spot * 0.8
        hi = spot * 1.2
        if lo == hi: lo, hi = 90, 110 # Fallback
        
    # Generate prices series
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
    
    margin_data = calculate_margin(holdings, lot_size)
    
    return {
        'prices': [float(x) for x in full_prices],
        'pnl': [float(y) for y in pnl],
        'pnl_today': [float(y) for y in pnl_today],
        'max_profit': max_profit,
        'max_loss': max_loss,
        'breakeven_points': be,
        'net_cost': net_cost,
        'required_margin': float(margin_data['final_margin']),
        'margin_breakdown': margin_data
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
    
    # If net puts > 0, profit capped by stock going to 0, effectively unlimited for display
    # (Technically strike - premium, but usually shown as Max Profit for Long Put)
    # Actually for Long Put max profit is Strike - Premium. It is FINITE.
    # But checking if profit can be infinite? Only Long Calls have truly infinite profit.
    # However, for strategies like Long Straddle (Long Call + Long Put), profit is unlimited on upside.
    
    # If net calls are negative, upside profit is capped (Short Call).
    # If net puts are negative, downside profit is capped (Short Put).

    # If NO uncapped side, max profit is the peak of the graph
    # We need to scan the graph peaks
    
    # BUT, we must ensure graph covers the peaks.
    # Strategy PnL is piecewise linear. Max profit is either at one of the strikes or at infinity.
    
    # Check graph peaks at strikes
    strikes = sorted(list(set([float(h.get('strike', 0)) for h in strategy_holdings])))
    if not strikes: return 0.0
    
    # Add a point between strikes and far out
    check_prices = strikes + [s + 0.1 for s in strikes] + [s - 0.1 for s in strikes]
    
    # Add Spot
    spot = float(strategy_holdings[0].get('spot') or strikes[0])
    check_prices.append(spot)
    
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


def calculate_margin(holdings, lot_size=1):
    """
    Estimate strategy margin requirements (Approximate for NSE).
    """
    
    total_margin = 0.0
    
    if not holdings:
        return {'final_margin': 0.0, 'overall_margin': 0.0, 'hedge_benefit': 0.0}

    # Group by Type
    calls = []
    puts = []
    
    spot = float(holdings[0].get('spot', 0)) or 100.0 # Fallback
    
    for h in holdings:
        pos = h.get('position_type', '').upper()
        if not pos and h.get('action'):
             pos = 'LONG' if h.get('action').lower() == 'buy' else 'SHORT'
        # Fallbacks
        if 'BUY' in str(h.get('action')).upper(): pos = 'LONG'
        if 'SELL' in str(h.get('action')).upper(): pos = 'SHORT'

        opt = h.get('option_type', '').upper()
        if 'CALL' in opt or 'CE' in opt: opt = 'CE'
        elif 'PUT' in opt or 'PE' in opt: opt = 'PE'
        
        qty = int(h.get('lots') or h.get('quantity') or 1)
        strike = float(h.get('strike', 0))
        premium = float(h.get('premium', 0))
        
        item = {'strike': strike, 'qty': qty, 'pos': pos, 'premium': premium}
        
        if opt == 'CE':
            calls.append(item)
        elif opt == 'PE':
            puts.append(item)

    # Helper to calc spread margin
    def calc_side_margin(legs):
        # Separate Longs and Shorts
        shorts = sorted([l for l in legs if l['pos'] == 'SHORT'], key=lambda x: x['strike'])
        longs = sorted([l for l in legs if l['pos'] == 'LONG'], key=lambda x: x['strike'])
        
        side_margin = 0.0
        
        # 1. Match Shorts with Longs (Spreads)
        
        # Working copies with mutable qty
        active_longs = [{'strike': l['strike'], 'qty': l['qty']} for l in longs]
        
        for s in shorts:
            sqty = s['qty']
            
            # Try to find a long to pair
            while sqty > 0:
                # Find available long
                found_long = None
                for l in active_longs:
                    if l['qty'] > 0:
                        found_long = l
                        break
                
                if found_long:
                    # Hedge found
                    match_qty = min(sqty, found_long['qty'])
                    
                    # Calculate Spread Risk (Strike Diff)
                    strike_diff = abs(s['strike'] - found_long['strike'])
                    
                    spread_margin = strike_diff * match_qty * lot_size
                    
                    # Cap margin at Naked margin (if strike diff is huge, defined risk might be > span)
                    naked_est = (spot * 0.15 * match_qty * lot_size) 
                    side_margin += min(spread_margin, naked_est)
                    
                    sqty -= match_qty
                    found_long['qty'] -= match_qty
                else:
                    break
                    
            if sqty > 0:
                # Naked Short Margin (Span + Exp) ~ 20% of Spot (Conservative)
                
                contract_value = spot * lot_size * sqty
                naked_margin = contract_value * 0.18 # 18% estimate
                
                # Minimum floor per lot (e.g. 80k)
                floor = 80000.0 * sqty
                
                side_margin += max(naked_margin, floor)
            
        return side_margin

    # Calculate for Calls and Puts
    total_margin += calc_side_margin(calls)
    total_margin += calc_side_margin(puts)
    
    # Store result
    return {
        'final_margin': float(total_margin),
        'overall_margin': float(total_margin * 1.5), # Fake 'naked' comparison
        'hedge_benefit': 0.0
    }
