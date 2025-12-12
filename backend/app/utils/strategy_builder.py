# Strategy Builder - Python backend for complete strategy construction
# This module builds option strategies based on strategy type and option chain data

from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


def find_atm_strike(spot: float, strikes: List[float]) -> float:
    """Find ATM (At-The-Money) strike closest to spot price"""
    if not strikes:
        return round(spot / 50) * 50
    return min(strikes, key=lambda x: abs(x - spot))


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
        step: Strike price step (default 50 for Nifty)
        distance: Number of steps for OTM strikes (default 3 = 150pts)
    
    Returns:
        Dictionary with legs array and metadata
    """
    try:
        # Extract available strikes
        strikes = sorted([s['strike'] for s in option_chain if 'strike' in s])
        if not strikes:
            raise ValueError("No strikes found in option chain")
        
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
            # Buy lower Call, Sell higher Call
            lower_call = find_strike_by_offset(atm, -distance, step, strikes)
            higher_call = find_strike_by_offset(atm, distance, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'call', 'strike': lower_call, 'premium': get_premium_from_chain(lower_call, 'call', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'call', 'strike': higher_call, 'premium': get_premium_from_chain(higher_call, 'call', option_chain), 'quantity': 1},
            ]
        
        elif strategy_type == 'bear-put-spread':
            # Buy higher Put, Sell lower Put
            higher_put = find_strike_by_offset(atm, distance, step, strikes)
            lower_put = find_strike_by_offset(atm, -distance, step, strikes)
            
            legs = [
                {'action': 'buy', 'type': 'put', 'strike': higher_put, 'premium': get_premium_from_chain(higher_put, 'put', option_chain), 'quantity': 1},
                {'action': 'sell', 'type': 'put', 'strike': lower_put, 'premium': get_premium_from_chain(lower_put, 'put', option_chain), 'quantity': 1},
            ]
        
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
