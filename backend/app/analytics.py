"""
Option Analytics Module
Handles Black-Scholes pricing, Greeks, and Strategy Analysis
"""

import math
from typing import List, Dict, Any
from datetime import datetime, date
from scipy.stats import norm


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
        if T <= 0 or sigma <= 0:
            return 0, 0
            
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
        d2 = d1 - sigma * math.sqrt(T)
        return d1, d2
    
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
        
        # Extract strikes for range calculation
        strikes = [leg['strike'] for leg in strategy_legs]
        min_strike = min(strikes)
        max_strike = max(strikes)
        
        # Generate price range (±50% from spot, covering all strikes)
        price_range_low = min(spot_price * 0.5, min_strike * 0.8)
        price_range_high = max(spot_price * 1.5, max_strike * 1.2)
        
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
        sigma = spot_price * iv * math.sqrt(time_to_expiry)
        
        sd_levels = {
            '-2σ': spot_price - 2 * sigma,
            '-1σ': spot_price - sigma,
            '+1σ': spot_price + sigma,
            '+2σ': spot_price + 2 * sigma,
        }
        
        return {
            'prices': [float(p) for p in all_prices],
            'pnl_expiry': [float(p) for p in pnl_expiry],
            'today_pnl': [float(p) for p in today_pnl],
            'sd_levels': sd_levels,
            'time_to_expiry_days': days_to_expiry,
            'current_iv': iv,
        }
