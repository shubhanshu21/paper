# Strategy Builder - Python backend for complete strategy construction
# This module builds option strategies based on strategy type and option chain data

from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


def find_atm_strike(spot: float, strikes: List[float]) -> float:
    """
    Find ATM (At-The-Money) strike closest to spot price.
    Uses Dhan/professional convention: ALWAYS prefer the HIGHER strike.
    This is conservative for option sellers.
    """
    if not strikes:
        return round(spot / 50) * 50
    
    # Sort strikes
    sorted_strikes = sorted(strikes)
    
    # Find the strike immediately >= spot (ceiling)
    upper_strike = None
    for s in sorted_strikes:
        if s >= spot:
            upper_strike = s
            break
    
    # If spot is above all strikes, use highest
    if upper_strike is None:
        logger.info(f"[ATM] spot={spot} above all strikes, using highest: {sorted_strikes[-1]}")
        return sorted_strikes[-1]
    
    # If exactly on a strike, return it
    if upper_strike == spot:
        logger.info(f"[ATM] spot={spot} exactly on strike: {upper_strike}")
        return upper_strike
    
    # Always use upper strike (Dhan convention - conservative for sellers)
    logger.info(f"[ATM] spot={spot}, using upper strike: {upper_strike} (Dhan convention)")
    return upper_strike


def find_strike_by_offset(atm: float, offset: int, step: float, strikes: List[float]) -> float:
    """Find strike at given offset from ATM"""
    target = atm + (offset * step)
    if not strikes:
        return target
    return min(strikes, key=lambda x: abs(x - target))


def get_premium_from_chain(strike: float, option_type: str, option_chain: List[Dict]) -> float:
    """Extract premium (LTP) from option chain data"""
    for strike_data in option_chain:
        if strike_data.get('strike') == strike:
            option_data = strike_data.get(option_type.lower(), {})
            # Try different possible field names
            return (
                option_data.get('ltp') or 
                option_data.get('last_price') or 
                option_data.get('lastPrice') or 
                0.0
            )
    return 0.0


def calculate_strike_step(strikes: List[float]) -> float:
    """Calculate the most common interval between consecutive strikes."""
    if len(strikes) < 2:
        return 50.0  # Default for NIFTY
    
    intervals = []
    for i in range(1, len(strikes)):
        diff = abs(strikes[i] - strikes[i-1])
        if diff > 0:
            intervals.append(diff)
    
    if not intervals:
        return 50.0
    
    # Find the most common interval (mode)
    from collections import Counter
    counter = Counter(intervals)
    most_common = counter.most_common(1)[0][0]
    return most_common


def build_strategy(
    strategy_type: str,
    spot: float,
    option_chain: List[Dict],
    step: float = 50.0,
    distance: int = 3
) -> Dict[str, Any]:
    """
    Build complete strategy with strikes and premiums from option chain.
    
    Args:
        strategy_type: Type of strategy (e.g., 'short-strangle', 'iron-condor')
        spot: Current spot price
        option_chain: List of strike data with call/put info
        step: Strike price step (default 50 for Nifty) - will be auto-corrected if needed
        distance: Number of steps for OTM strikes (default 3 = 150pts)
    
    Returns:
        Dictionary with legs array and metadata
    """
    try:
        # Extract available strikes
        strikes = sorted([s['strike'] for s in option_chain if 'strike' in s])
        if not strikes:
            raise ValueError("No strikes found in option chain")
        
        # FIXED: Auto-calculate step from option chain to handle stocks correctly
        actual_step = calculate_strike_step(strikes)
        if abs(actual_step - step) > 10:  # If provided step differs significantly
            logger.warning(f"Step mismatch: provided={step}, calculated={actual_step}. Using calculated step.")
            step = actual_step
        
        atm = find_atm_strike(spot, strikes)
        logger.info(f"Building {strategy_type}: spot={spot}, atm={atm}, step={step}")
        
        legs = []
        
        # Strategy construction based on type
        if strategy_type == 'short-strangle':
            # Sell OTM Call + Sell OTM Put
            call_strike = find_strike_by_offset(atm, distance, step, strikes)
            put_strike = find_strike_by_offset(atm, -distance, step, strikes)
            
            call_premium = get_premium_from_chain(call_strike, 'call', option_chain)
            put_premium = get_premium_from_chain(put_strike, 'put', option_chain)
            
            logger.info(f"Short Strangle: ATM={atm}, Call={call_strike} (${call_premium}), Put={put_strike} (${put_premium})")
            
            legs = [
                {
                    'action': 'sell',  # FIXED: was 'buy'
                    'type': 'call',
                    'strike': call_strike,
                    'premium': call_premium,
                    'quantity': 1
                },
                {
                    'action': 'sell',  # FIXED: was 'buy'
                    'type': 'put',
                    'strike': put_strike,
                    'premium': put_premium,
                    'quantity': 1
                }
            ]
        
        elif strategy_type == 'long-strangle':
            # Buy OTM Call + Buy OTM Put
            call_strike = find_strike_by_offset(atm, distance, step, strikes)
            put_strike = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {
                    'action': 'buy',
                    'type': 'call',
                    'strike': call_strike,
                    'premium': get_premium_from_chain(call_strike, 'call', option_chain),
                    'quantity': 1
                },
                {
                    'action': 'buy',
                    'type': 'put',
                    'strike': put_strike,
                    'premium': get_premium_from_chain(put_strike, 'put', option_chain),
                    'quantity': 1
                }
            ]
        
        elif strategy_type == 'short-straddle':
            # Sell ATM Call + Sell ATM Put
            legs = [
                {
                    'action': 'sell',
                    'type': 'call',
                    'strike': atm,
                    'premium': get_premium_from_chain(atm, 'call', option_chain),
                    'quantity': 1
                },
                {
                    'action': 'sell',
                    'type': 'put',
                    'strike': atm,
                    'premium': get_premium_from_chain(atm, 'put', option_chain),
                    'quantity': 1
                }
            ]
        
        elif strategy_type == 'long-straddle':
            # Buy ATM Call + Buy ATM Put
            legs = [
                {
                    'action': 'buy',
                    'type': 'call',
                    'strike': atm,
                    'premium': get_premium_from_chain(atm, 'call', option_chain),
                    'quantity': 1
                },
                {
                    'action': 'buy',
                    'type': 'put',
                    'strike': atm,
                    'premium': get_premium_from_chain(atm, 'put', option_chain),
                    'quantity': 1
                }
            ]
        
        elif strategy_type == 'iron-condor':
            # Buy far OTM Call, Sell near OTM Call, Sell near OTM Put, Buy far OTM Put
            far_call = find_strike_by_offset(atm, distance * 2, step, strikes)
            near_call = find_strike_by_offset(atm, distance, step, strikes)
            near_put = find_strike_by_offset(atm, -distance, step, strikes)
            far_put = find_strike_by_offset(atm, -distance * 2, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'call', 'strike': far_call, 'premium': get_premium_from_chain(far_call, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'call', 'strike': near_call, 'premium': get_premium_from_chain(near_call, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'put', 'strike': near_put, 'premium': get_premium_from_chain(near_put, 'put', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'put', 'strike': far_put, 'premium': get_premium_from_chain(far_put, 'put', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'bull-call-spread':
            # Buy ATM/ITM Call, Sell OTM Call - Debit spread, bullish
            # Standard: Buy lower strike (ITM/ATM), Sell higher strike (OTM)
            buy_call = atm  # Buy ATM
            sell_call = find_strike_by_offset(atm, distance, step, strikes)  # Sell OTM
            
            legs = [
                {'action': 'buy', 'type': 'call', 'strike': buy_call, 'premium': get_premium_from_chain(buy_call, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'call', 'strike': sell_call, 'premium': get_premium_from_chain(sell_call, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'bear-put-spread':
            # Buy ATM/ITM Put, Sell OTM Put - Debit spread, bearish
            # Standard: Buy higher strike (ATM), Sell lower strike (OTM)
            buy_put = atm  # Buy ATM
            sell_put = find_strike_by_offset(atm, -distance, step, strikes)  # Sell OTM
            
            legs = [
                {'action': 'buy', 'type': 'put', 'strike': buy_put, 'premium': get_premium_from_chain(buy_put, 'put', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'put', 'strike': sell_put, 'premium': get_premium_from_chain(sell_put, 'put', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'iron-butterfly':
            # Sell ATM Call + Sell ATM Put + Buy OTM Call + Buy OTM Put
            otm_call = find_strike_by_offset(atm, distance, step, strikes)
            otm_put = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {'action': 'sell', 'type': 'call', 'strike': atm, 'premium': get_premium_from_chain(atm, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'put', 'strike': atm, 'premium': get_premium_from_chain(atm, 'put', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'call', 'strike': otm_call, 'premium': get_premium_from_chain(otm_call, 'call', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'put', 'strike': otm_put, 'premium': get_premium_from_chain(otm_put, 'put', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'bull-put-spread':
            # Sell higher Put (ATM), Buy lower Put (OTM) - Credit spread
            higher_put = atm  # ATM or slightly OTM
            lower_put = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {'action': 'sell', 'type': 'put', 'strike': higher_put, 'premium': get_premium_from_chain(higher_put, 'put', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'put', 'strike': lower_put, 'premium': get_premium_from_chain(lower_put, 'put', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'bear-call-spread':
            # Sell lower Call (ATM), Buy higher Call (OTM) - Credit spread
            lower_call = atm  # ATM or slightly OTM
            higher_call = find_strike_by_offset(atm, distance, step, strikes)
            
            legs = [
                {'action': 'sell', 'type': 'call', 'strike': lower_call, 'premium': get_premium_from_chain(lower_call, 'call', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'call', 'strike': higher_call, 'premium': get_premium_from_chain(higher_call, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'call-ratio-spread':
            # Buy 1 ATM Call, Sell 2 OTM Calls
            otm_call = find_strike_by_offset(atm, distance, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'call', 'strike': atm, 'premium': get_premium_from_chain(atm, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'call', 'strike': otm_call, 'premium': get_premium_from_chain(otm_call, 'call', option_chain), 'quantity': 2},
            ]
        
        elif strategy_type == 'put-ratio-spread':
            # Buy 1 ATM Put, Sell 2 OTM Puts
            otm_put = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'put', 'strike': atm, 'premium': get_premium_from_chain(atm, 'put', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'put', 'strike': otm_put, 'premium': get_premium_from_chain(otm_put, 'put', option_chain), 'quantity': 2},
            ]
        
        elif strategy_type == 'long-call-butterfly':
            # Buy 1 ITM Call, Sell 2 ATM Calls, Buy 1 OTM Call
            itm_call = find_strike_by_offset(atm, -distance, step, strikes)
            otm_call = find_strike_by_offset(atm, distance, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'call', 'strike': itm_call, 'premium': get_premium_from_chain(itm_call, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'call', 'strike': atm, 'premium': get_premium_from_chain(atm, 'call', option_chain), 'quantity': 2},
                {'action': 'buy', 'type': 'call', 'strike': otm_call, 'premium': get_premium_from_chain(otm_call, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'naked-call':
            # Sell 1 OTM Call
            otm_call = find_strike_by_offset(atm, distance, step, strikes)
            
            legs = [
                {'action': 'sell', 'type': 'call', 'strike': otm_call, 'premium': get_premium_from_chain(otm_call, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'naked-put':
            # Sell 1 OTM Put
            otm_put = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {'action': 'sell', 'type': 'put', 'strike': otm_put, 'premium': get_premium_from_chain(otm_put, 'put', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'calendar-spread':
            # Calendar spread requires different expiries - currently not supported
            # Returning placeholder with same expiry
            logger.warning("Calendar spread requires different expiries. Using same expiry as placeholder.")
            legs = [
                {'action': 'sell', 'type': 'call', 'strike': atm, 'premium': get_premium_from_chain(atm, 'call', option_chain), 'quantity': 1},
                {'action': 'buy', 'type': 'call', 'strike': atm, 'premium': get_premium_from_chain(atm, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'custom':
            # Custom strategy - return empty legs, user adds manually
            legs = []
        
        else:
            raise ValueError(f"Unsupported strategy type: {strategy_type}")
        
        logger.info(f"Built strategy with {len(legs)} legs")
        
        return {
            'legs': legs,
            'metadata': {
                'strategy_type': strategy_type,
                'spot': spot,
                'atm_strike': atm,
                'step': step
            }
        }
        
    except Exception as e:
        logger.error(f"Error building strategy {strategy_type}: {str(e)}")
        raise
