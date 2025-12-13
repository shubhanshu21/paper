"""
Option Analytics Module
Handles Black-Scholes pricing, Greeks, and Strategy Analysis
"""

import math
import logging
from typing import List, Dict, Any
from datetime import datetime, date
from scipy.stats import norm

logger = logging.getLogger(__name__)


class OptionPricing:
    """
    Advanced Option Pricing and Analytics using Black-Scholes Model
    Configured for Indian Market (NSE) with 7% risk-free rate
    """
    
    RISK_FREE_RATE = 0.07  # 7% for Indian market (NSE)
    
    def __init__(self):
        pass
    
    @staticmethod
    def _calculate_d1_d2(S: float, K: float, T: float, r: float, sigma: float):
        """Calculate d1 and d2 for Black-Scholes formula"""
        # Safeguards for domain errors
        if T <= 0 or sigma <= 0 or S <= 0 or K <= 0:
            return 0, 0
        
        try:
            d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
            d2 = d1 - sigma * math.sqrt(T)
            return d1, d2
        except (ValueError, ZeroDivisionError):
            return 0, 0
    
    @staticmethod
    def black_scholes_price(S: float, K: float, T: float, sigma: float, option_type: str, r: float = RISK_FREE_RATE) -> float:
        """
        Calculate option price using Black-Scholes formula
        
        Args:
            S: Spot price
            K: Strike price
            T: Time to expiry (in years)
            sigma: Implied volatility (as decimal, e.g., 0.15 for 15%)
            option_type: 'CE' or 'PE'
            r: Risk-free rate (default 7% for NSE)
        
        Returns:
            Option fair value
        """
        if T <= 0:
            # At expiry, return intrinsic value
            if option_type.upper() in ['CE', 'CALL']:
                return max(0, S - K)
            else:
                return max(0, K - S)
        
        d1, d2 = OptionPricing._calculate_d1_d2(S, K, T, r, sigma)
        
        if option_type.upper() in ['CE', 'CALL']:
            price = S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
        else:  # PUT
            price = K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
        
        return max(0, price)
    
    def generate_chart_data(
        self, 
        spot_price: float, 
        iv: float, 
        expiry_date: str,  # ISO format date string
        strategy_legs: List[Dict[str, Any]],
        lot_size: int = 1
    ) -> Dict[str, Any]:
        """
        Generate complete chart data for option strategy
        
        Args:
            spot_price: Current underlying price
            iv: Implied volatility (as decimal)
            expiry_date: Expiry date in ISO format (YYYY-MM-DD)
            strategy_legs: List of legs with structure:
                [{
                    'position_type': 'LONG' or 'SHORT',
                    'option_type': 'CE' or 'PE',
                    'strike': float,
                    'premium': float,
                    'lots': int
                }]
            lot_size: Contract lot size
        
        Returns:
            Dict with:
                - prices: X-axis price points
                - pnl_expiry: P&L at expiry
                - today_pnl: P&L today (with time value)
                - sd_levels: Standard deviation price levels
        """
        # Calculate time to expiry
        if isinstance(expiry_date, str):
            expiry = datetime.fromisoformat(expiry_date.replace('Z', '+00:00'))
        else:
            expiry = expiry_date
        
        now = datetime.now()
        days_to_expiry = max(1, (expiry - now).days)
        time_to_expiry = days_to_expiry / 365.0
        
        logger.info(f"[Analytics] spot={spot_price}, iv={iv}, days_to_expiry={days_to_expiry}, time_to_expiry={time_to_expiry}")
        
        # Extract strikes for range calculation
        strikes = [leg['strike'] for leg in strategy_legs]
        min_strike = min(strikes) if strikes else spot_price * 0.9
        max_strike = max(strikes) if strikes else spot_price * 1.1
        
        logger.info(f"[Analytics] strikes={strikes}, min_strike={min_strike}, max_strike={max_strike}")
        
        # Detect if index or stock (indices have spot > 10000)
        is_index = spot_price > 10000
        
        # Normalize IV (if passed as percentage like 15 or 100, convert to decimal)
        normalized_iv = iv if iv <= 1.0 else iv / 100.0
        
        # Apply IV floor based on instrument type
        if is_index:
            effective_iv = max(normalized_iv, 0.12)  # Min 12% for indices
            effective_iv = min(effective_iv, 0.50)   # Max 50% for indices
        else:
            effective_iv = max(normalized_iv, 0.20)  # Min 20% for stocks
            effective_iv = min(effective_iv, 0.80)   # Max 80% for stocks
        
        logger.info(f"[Analytics] Normalized IV: raw={iv}, normalized={normalized_iv}, effective={effective_iv}")
        
        # Calculate expected 1σ move (NSE formula)
        # Ensure time_to_expiry is never zero to avoid math domain error
        safe_time = max(time_to_expiry, 1/365.0)  # At least 1 day
        
        sigma_move = spot_price * effective_iv * math.sqrt(safe_time)
        
        logger.info(f"[Analytics] sigma_move={sigma_move:.2f}, safe_time={safe_time:.4f}")
        
        # ========== X-AXIS RANGE: Percentage of spot price (Dhan style) ==========
        # Analyzed from Dhan screenshots:
        # - NIFTY (index): X range is ~±5% of spot
        # - RELIANCE (stock): X range is ~±10% of spot
        
        if is_index:
            range_pct = 0.05  # ±5% for indices
        else:
            range_pct = 0.10  # ±10% for stocks
        
        price_range_low = spot_price * (1 - range_pct)
        price_range_high = spot_price * (1 + range_pct)
        
        # Ensure strikes are included with small buffer
        price_range_low = min(price_range_low, min_strike - (spot_price * 0.01))
        price_range_high = max(price_range_high, max_strike + (spot_price * 0.01))
        
        # Ensure positive values
        price_range_low = max(price_range_low, 1)
        
        logger.info(f"[Analytics] Price range: {price_range_low:.2f} to {price_range_high:.2f}")
        
        # Generate 100 price points
        num_points = 100
        step = (price_range_high - price_range_low) / (num_points - 1)
        prices = [price_range_low + i * step for i in range(num_points)]
        
        # Ensure critical prices (spot, strikes) are included
        critical_prices = set([spot_price] + strikes)
        all_prices = sorted(set(prices) | critical_prices)
        
        # Calculate P&L at Expiry (intrinsic value only)
        pnl_expiry = []
        for price in all_prices:
            total_pnl = 0
            for leg in strategy_legs:
                strike = leg['strike']
                premium = leg['premium']
                lots = leg['lots']
                position = leg['position_type'].upper()
                opt_type = leg['option_type'].upper()
                
                # Intrinsic value at expiry
                if opt_type in ['CE', 'CALL']:
                    intrinsic = max(0, price - strike)
                else:
                    intrinsic = max(0, strike - price)
                
                # P&L calculation
                if position == 'LONG':
                    leg_pnl = (intrinsic - premium) * lots * lot_size
                else:
                    leg_pnl = (premium - intrinsic) * lots * lot_size
                
                total_pnl += leg_pnl
            
            pnl_expiry.append(total_pnl)
        
        # Calculate Today's P&L (with time value using Black-Scholes)
        today_pnl = []
        for price in all_prices:
            total_pnl = 0
            for leg in strategy_legs:
                strike = leg['strike']
                premium = leg['premium']
                lots = leg['lots']
                position = leg['position_type'].upper()
                opt_type = leg['option_type'].upper()
                
                # Determine T for this specific leg
                leg_t = time_to_expiry # Default to global
                if leg.get('expiry'):
                    try:
                        # Handle potential ISO formats
                        l_exp_str = leg['expiry'].replace('Z', '+00:00')
                        if 'T' in l_exp_str:
                            l_exp = datetime.fromisoformat(l_exp_str)
                        else:
                            l_exp = datetime.fromisoformat(l_exp_str)
                        
                        l_days = max(1, (l_exp - now).days)
                        leg_t = l_days / 365.0
                    except:
                        pass # Fallback to global
                
                # Calculate fair value using Black-Scholes
                fair_value = self.black_scholes_price(
                    S=price,
                    K=strike,
                    T=leg_t,
                    sigma=iv,
                    option_type=opt_type,
                    r=self.RISK_FREE_RATE
                )
                
                # P&L calculation
                if position == 'LONG':
                    leg_pnl = (fair_value - premium) * lots * lot_size
                else:
                    leg_pnl = (premium - fair_value) * lots * lot_size
                
                total_pnl += leg_pnl
            
            today_pnl.append(total_pnl)
        
        # Calculate Standard Deviation Levels (vertical lines)
        # σ = Spot × IV × √(T)
        # Using effective_iv (with floors) for more realistic SD bands
        sigma = spot_price * effective_iv * math.sqrt(safe_time)
        
        sd_levels = {
            '-2σ': round(spot_price - 2 * sigma, 2),
            '-1σ': round(spot_price - sigma, 2),
            '+1σ': round(spot_price + sigma, 2),
            '+2σ': round(spot_price + 2 * sigma, 2),
        }
        
        return {
            'prices': [float(p) for p in all_prices],
            'pnl_expiry': [float(p) for p in pnl_expiry],
            'today_pnl': [float(p) for p in today_pnl],
            'sd_levels': sd_levels,
            'time_to_expiry_days': days_to_expiry,
            'current_iv': iv,
        }
