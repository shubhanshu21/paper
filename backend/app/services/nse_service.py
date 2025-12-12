
import requests
import logging
import json
import time
import random
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class NseService:
    BASE_URL = "https://www.nseindia.com"
    API_CONTRACT_INFO = "https://www.nseindia.com/api/option-chain-contract-info"
    API_OPTION_CHAIN_V3 = "https://www.nseindia.com/api/option-chain-v3"
    API_OPTION_CHAIN_V3 = "https://www.nseindia.com/api/option-chain-v3"
    API_INDEX_URL = "https://www.nseindia.com/api/allIndices"
    API_GAINERS_URL = "https://www.nseindia.com/api/live-analysis-variations?index=gainers"
    API_LOSERS_URL = "https://www.nseindia.com/api/live-analysis-variations?index=loosers" 
    API_MOST_ACTIVE_URL = "https://www.nseindia.com/api/live-analysis-most-active-securities?index=value"
    API_MARKET_STATUS_URL = "https://www.nseindia.com/api/marketStatus"
    
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15'
    ]

    def __init__(self):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': self.USER_AGENTS[0],
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'sec-ch-ua': '"Google Chrome";v="125", "Chromium";v="125", "Not.A/Brand";v="24"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'Referer': 'https://www.nseindia.com/'
        }
        self.session.headers.update(self.headers)
        self._init_session()

    def _init_session(self):
        """Initialize session by visiting homepage to get cookies"""
        logger.info("Initializing NSE session...")
        
        for ua in self.USER_AGENTS:
            try:
                self.session.headers.update({'User-Agent': ua})
                # Update platform hint based on UA (simple heuristic)
                if 'Macintosh' in ua:
                    self.session.headers.update({'sec-ch-ua-platform': '"macOS"'})
                elif 'Windows' in ua:
                    self.session.headers.update({'sec-ch-ua-platform': '"Windows"'})
                
                resp = self.session.get(self.BASE_URL, timeout=10)
                
                if resp.status_code == 200:
                    logger.info(f"NSE Session initialized via homepage. User-Agent: {ua[:30]}...")
                    return
                elif resp.status_code == 403:
                    logger.warning(f"Homepage 403 with UA: {ua[:20]}... Trying next.")
                    time.sleep(1)
                else:
                    logger.warning(f"Homepage returned {resp.status_code}. Trying next.")
            
            except Exception as e:
                logger.error(f"Error checking UA {ua[:20]}...: {e}")
        
        logger.error("Failed to initialize NSE session with all User-Agents.")

    def _fetch(self, url: str, params: Optional[Dict] = None) -> Optional[Dict[str, Any]]:
        """Fetch data from NSE API with retries"""
        max_retries = 2
        for i in range(max_retries):
            try:
                resp = self.session.get(url, params=params, timeout=10)
                if resp.status_code == 200:
                    return resp.json()
                elif resp.status_code == 401:
                    logger.warning("NSE Session expired (401), re-initializing...")
                    self._init_session()
                    time.sleep(1) # wait a bit
                    continue
                else:
                    logger.warning(f"NSE API Failed: {resp.status_code} for {url}")
                    # If 403, might need to rotate UA or wait
                    if resp.status_code == 403:
                        time.sleep(2)
                        return None
            except Exception as e:
                logger.error(f"Error fetching from {url}: {e}")
                time.sleep(1)
        return None

    def get_option_chain(self, symbol: str, expiry: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get option chain data for a symbol.
        Uses NSE V3 API.
        """
        symbol = symbol.upper()
        # Determine type
        is_index = symbol in ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY']
        asset_type = 'Indices' if is_index else 'equities'
        
        logger.info(f"[NSE SERVICE] get_option_chain called for symbol={symbol}, expiry={expiry}")
        
        # If expiry not provided, fetch it (V3 likely needs it, or strictly for optimization)
        if not expiry:
            expiries = self.get_expiry_dates(symbol)
            if expiries:
                expiry = expiries[0]
                logger.info(f"[NSE SERVICE] Auto-selected expiry: {expiry}")
            else:
                logger.warning(f"[NSE SERVICE] No expiries found for {symbol}")
                return None
        
        params = {
            'symbol': symbol,
            'type': asset_type,
            'expiry': expiry
        }
        
        logger.info(f"[NSE SERVICE] Fetching from NSE API with params: {params}")
        data = self._fetch(self.API_OPTION_CHAIN_V3, params)
        
        if not data:
            logger.error(f"[NSE SERVICE] No data received from NSE API")
            return None
        
        logger.info(f"[NSE SERVICE] NSE API response received, top-level keys: {list(data.keys())}")
        return self._process_option_chain(data, symbol, expiry)


    def get_quote(self, symbol: str) -> Dict:
        """Get quote for equity or index"""
        symbol = symbol.upper()
        # Indices
        if symbol in ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'INDIA VIX']:
            return self.get_index_quote(symbol)
            
        # Equity
        # Try quote-equity API directly: /api/quote-equity?symbol=SBIN
        url = f"https://www.nseindia.com/api/quote-equity?symbol={symbol}"
        data = self._fetch(url)
        if data:
            price_info = data.get('priceInfo', {})
            return {
                'lastPrice': price_info.get('lastPrice') or data.get('lastPrice', 0),
                'change': price_info.get('change') or data.get('change', 0),
                'pChange': price_info.get('pChange') or data.get('pChange', 0),
                'timestamp': data.get('metadata', {}).get('lastUpdateTime')
            }
        # Fallback to option chain if quote fails
        oc = self.get_option_chain(symbol)
        if oc:
             return {
                'lastPrice': oc.get('spot_price', 0),
                'timestamp': oc.get('timestamp')
             }
        return {}

    def get_index_quote(self, symbol: str) -> Dict:
        """Get quote for an index from allIndices API"""
        try:
            data = self._fetch(self.API_INDEX_URL)
            if not data or 'data' not in data:
                return {}
                
            # data['data'] is a list of indices
            # Find the matching symbol
            match = next((x for x in data['data'] if x.get('indexSymbol') == symbol or x.get('index') == symbol), None)
            
            if match:
                return {
                    'lastPrice': match.get('last'),
                    'change': match.get('variation'),
                    'pChange': match.get('percentChange'),
                    'timestamp': data.get('timestamp')
                }
            return {}
        except Exception as e:
            logger.error(f"Error fetching index quote for {symbol}: {e}")
            return {}

    def get_expiry_dates(self, symbol: str) -> list:
        """Get list of expiry dates using contract-info API"""
        symbol = symbol.upper()
        params = {'symbol': symbol}
        
        data = self._fetch(self.API_CONTRACT_INFO, params)
        if not data:
            return []
            
        return data.get('expiryDates', [])

    def _default_spot(self, symbol):
        """Helper to get spot price if quote fails"""
        try:
            oc = self.get_option_chain(symbol)
            return oc.get('spot_price', 0.0) if oc else 0.0
        except Exception:
            return 0.0

    def get_option_contract_details(self, contract_symbol: str) -> Dict:
        """
        Get details for a specific option contract.
        Since we don't have direct contract API, we might need to parse symbol
        Symbol format ex: NIFTY 21 DEC 21000 CE (Dhan format?)
        NSE Format is different.
        For now, returning empty to avoid errors in tasks.
        User can implement specific scraping if needed.
        """
        return {
            'premium': 0.0,
            'oi': 0,
            'volume': 0,
            'implied_volatility': 0.0
        }

    def _process_option_chain(self, data: Dict, symbol: str, expiry: Optional[str]) -> Dict:
        """Process NSE JSON to match application needs"""
        logger.info(f"[NSE SERVICE] _process_option_chain called for {symbol}, expiry={expiry}")
        
        # Checks
        records = data.get('records', {})
        if not records:
            logger.error(f"[NSE SERVICE] No 'records' key in NSE response")
            return {}
        
        logger.info(f"[NSE SERVICE] Records keys: {list(records.keys())}")
        
        expiry_dates = records.get('expiryDates', [])
        logger.info(f"[NSE SERVICE] Available expiries: {expiry_dates[:5] if expiry_dates else 'None'}... (showing first 5)")
        
        # If expiry not provided, pick nearest? Or return structure with all?
        # The frontend/routes usually ask for a specific expiry.
        if not expiry and expiry_dates:
            expiry = expiry_dates[0]
            logger.info(f"[NSE SERVICE] Auto-selected expiry: {expiry}")
        
        # V3 logic: if 'filtered' exists, use it
        filtered_obj = data.get('filtered', {})
        if filtered_obj and 'data' in filtered_obj:
             filtered_data = filtered_obj['data'] or []
             logger.info(f"[NSE SERVICE] Using filtered data, count: {len(filtered_data)}")
        else:
             # Filter for specific expiry manually from records
             raw_data = records.get('data', []) or []
             logger.info(f"[NSE SERVICE] Filtering {len(raw_data)} strikes for expiry={expiry}")
             
             # Convert expiry format for comparison if needed
             # NSE API might return expiryDate as "16-12-2025" but we send "16-Dec-2025"
             filtered_data = []
             for d in raw_data:
                 strike_expiry = d.get('expiryDate') or d.get('expiryDates')
                 if strike_expiry == expiry:
                     filtered_data.append(d)
             
             logger.info(f"[NSE SERVICE] Filtered strikes count: {len(filtered_data)}")
        
        # CRITICAL: Extract spot price from underlyingValue
        spot_price = records.get('underlyingValue', 0)
        timestamp = records.get('timestamp')
        
        logger.info(f"[NSE SERVICE] EXTRACTED SPOT PRICE: {spot_price} from underlyingValue")
        logger.info(f"[NSE SERVICE] Timestamp: {timestamp}")
        
        # Calculate time to expiry in years
        time_to_expiry = self._calculate_time_to_expiry(expiry) if expiry else 0.01
        risk_free_rate = 0.07  # 7% risk-free rate for India (approximate)
        
        # Transform to format: { strikes: [...] } where strikes has call/put dicts
        strikes = []
        for i, item in enumerate(filtered_data):
            if not item: continue
            
            strike_price = item.get('strikePrice')
            ce_data = item.get('CE', {})
            pe_data = item.get('PE', {})
            
            if i == 0: # Log first item only
                 # logger.info(f"DEBUG RAW CE KEYS: {list(ce_data.keys())}")
                 # logger.info(f"DEBUG RAW CE IV param: {ce_data.get('impliedVolatility')}")
                 pass

            # Helper to map NSE usage to Dhan usage (keys) and calculate delta
            def map_entry(entry, option_type):
                if not entry: return None
                
                iv = entry.get('impliedVolatility', 0)
                # Safely parse IV to float
                try:
                    iv = float(iv) if iv is not None else 0.0
                except (ValueError, TypeError):
                    iv = 0.0
                
                # If IV is 0 but we have a price, try to calculate IV
                last_price = entry.get('lastPrice') or 0.0
                if i == 0: 
                    # logger.info(f"DEBUG FALLBACK CHECK: iv={iv}, last_price={last_price}, spot={spot_price}, tte={time_to_expiry}")
                    pass
                    
                if (iv == 0 or iv is None) and last_price > 0 and spot_price > 0 and time_to_expiry > 0:
                     try:
                         # Use last price as the option price
                         # if i == 0: logger.info("DEBUG: Entering fallback IV Calc")
                         iv = self._calculate_iv(last_price, spot_price, strike_price, time_to_expiry, risk_free_rate, option_type)
                         # Convert back to percentage for consistency if using logic elsewhere, 
                         # but _calculate_greeks expects decimal.
                         # Wait, _calculate_greeks expects 'iv / 100.0' passed to it if coming from API (which is usually pct e.g. 15.5)
                         # Our _calculate_iv returns decimal (e.g. 0.155).
                         # So we should convert it to percentage here so the downstream logic works (it divides by 100)
                         iv = iv * 100.0 
                     except Exception as e:
                         # logger.warning(f"IV Calc failed: {e}")
                         pass

                # Calculate Greeks
                greeks = {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}
                if iv and spot_price and strike_price and time_to_expiry > 0:
                    try: 
                        greeks = self._calculate_greeks(
                            spot_price, strike_price, time_to_expiry, 
                            risk_free_rate, iv / 100.0, option_type
                        )
                    except Exception as e:
                        # logger.warning(f"Greeks calc failed for {strike_price} {option_type}: {e}")
                        pass
                
                return {
                    'last_price': entry.get('lastPrice', 0),
                    'change': entry.get('change', 0),
                    'pChange': entry.get('pChange', 0),
                    'oi': entry.get('openInterest', 0),
                    'volume': entry.get('totalTradedVolume', 0),
                    'iv': iv,
                    'delta': greeks.get('delta', 0),
                    'gamma': greeks.get('gamma', 0),
                    'theta': greeks.get('theta', 0),
                    'vega': greeks.get('vega', 0),
                    'rho': greeks.get('rho', 0),
                    # extra fields
                    'bid_price': entry.get('bidprice', 0),
                    'ask_price': entry.get('askPrice', 0),
                    'identifier': entry.get('identifier')
                }

            strikes.append({
                'strike': strike_price,
                'call': map_entry(ce_data, 'call'),
                'put': map_entry(pe_data, 'put')
            })
            
        return {
            'symbol': symbol,
            'expiry': expiry,
            'spot_price': spot_price,
            'strikes': strikes,
            'timestamp': timestamp
        }

    def _calculate_time_to_expiry(self, expiry_str: str) -> float:
        """Calculate time to expiry in years"""
        try:
            from datetime import datetime
            # NSE format: "27-Dec-2024" or similar
            expiry_date = datetime.strptime(expiry_str, '%d-%b-%Y')
            now = datetime.now()
            days_to_expiry = (expiry_date - now).days
            return max(days_to_expiry / 365.0, 0.001)  # At least 0.001 year
        except Exception as e:
            logger.warning(f"Error calculating time to expiry: {e}")
            return 0.01  # Default to 3.65 days

    def _calculate_greeks(self, S: float, K: float, T: float, r: float, sigma: float, option_type: str) -> Dict[str, float]:
        """
        Calculate Option Greeks using Black-Scholes-Merton formulae.
        S: Spot Price
        K: Strike Price
        T: Time to Expiry (years)
        r: Risk-free interest rate
        sigma: Implied Volatility (decimal)
        option_type: 'call' or 'put'
        """
        import math
        from scipy.stats import norm

        greeks = {'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0, 'rho': 0.0}

        try:
            if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
                return greeks

            d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
            d2 = d1 - sigma * math.sqrt(T)

            N_d1 = norm.cdf(d1)
            N_d2 = norm.cdf(d2)
            n_d1 = norm.pdf(d1) # Standard normal probability density function

            # Common Greeks (Gamma and Vega are same for Call and Put)
            greeks['gamma'] = n_d1 / (S * sigma * math.sqrt(T))
            greeks['vega'] = S * math.sqrt(T) * n_d1 / 100.0 # Divided by 100 to get change per 1% change in IV

            if option_type == 'call':
                greeks['delta'] = N_d1
                greeks['rho'] = K * T * math.exp(-r * T) * N_d2 / 100.0 # Divided by 100 for 1% rate change
                
                # Theta calculation for Call
                term1 = -(S * sigma * n_d1) / (2 * math.sqrt(T))
                term2 = -r * K * math.exp(-r * T) * N_d2
                greeks['theta'] = (term1 + term2) / 365.0 # Per day decay
                
            else: # put
                greeks['delta'] = N_d1 - 1.0
                greeks['rho'] = -K * T * math.exp(-r * T) * norm.cdf(-d2) / 100.0

                # Theta calculation for Put
                term1 = -(S * sigma * n_d1) / (2 * math.sqrt(T))
                term2 = r * K * math.exp(-r * T) * norm.cdf(-d2)
                greeks['theta'] = (term1 + term2) / 365.0

            # Rounding for UI
            # Rounding for UI and ensure native float for JSON
            for k in greeks:
                greeks[k] = float(round(greeks[k], 4))

            return greeks

        except Exception as e:
            logger.warning(f"Error calculating Greeks: {e}")
            return greeks

    def _calculate_iv(self, price: float, S: float, K: float, T: float, r: float, option_type: str) -> float:
        """
        Calculate Implied Volatility using Newton-Raphson method.
        """
        import math
        from scipy.stats import norm

        sigma = 0.5  # Initial guess
        max_iter = 100
        tol = 1e-5

        for i in range(max_iter):
            d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
            d2 = d1 - sigma * math.sqrt(T)
            
            if option_type == 'call':
                price_est = S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
                vega = S * math.sqrt(T) * norm.pdf(d1)
            else:
                price_est = K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
                vega = S * math.sqrt(T) * norm.pdf(d1)
            
            diff = price_est - price
            
            if abs(diff) < tol:
                return sigma
            
            if abs(vega) < 1e-8: # Avoid division by zero
                break
                
            sigma = sigma - diff / vega
            
        return 0.0 # Failed to converge

    def get_option_greeks(self, contract_symbol: str) -> Dict:
        """
        Get option greeks for a specific contract.
        In a real scenario, this would fetch live data or re-calculate.
        For now, we return a stub or try to calculate if we have context.
        """
        # Context-free calculation is hard without S, T, sigma. 
        # Returning neutral values or 0.
        return {
            'delta': 0.0,
            'gamma': 0.0,
            'theta': 0.0,
            'vega': 0.0,
            'rho': 0.0,
            'iv': 0.0
        }

    def calculate_option_margin(self, data: Dict, mode: str) -> float:
        """Stub for margin calculation"""
        # Simple Mock: Premium * Lot * Lots * (some multiplier for short?)
        premium = float(data.get('premium', 0))
        lot_size = int(data.get('lot_size', 1))
        num_lots = int(data.get('num_lots', 1))
        
        base = premium * lot_size * num_lots
        if mode == 'SHORT':
            # Margin for shorting is usually higher (span + exposure)
            # Mocking as 5x premium or min 100k per lot?
             return 100000.0 * num_lots
        return base

    def get_expired_options_data(self, symbol: str, expiry_date: str) -> list:
        """Stub for expired data"""
        # Assuming 'svc' is an instance of a service that has get_historical_data
        # and 'days' is a parameter that needs to be defined or derived.
        # This line seems misplaced or incomplete in this context.
        # For now, keeping it as a stub as per original intent.
        return []

    def get_historical_data(self, symbol, from_date=None, to_date=None, exchange="NSE"):
        """
        Fetch historical data using yfinance (Yahoo Finance) as a reliable source
        for real market data without using mock data.
        """
        try:
            import yfinance as yf
            import pandas as pd
            import math
            symbol = symbol.upper()
            
            # Map common indices to Yahoo tickers
            if symbol in ['NIFTY', 'NIFTY 50', 'NSE:NIFTY']:
                yf_symbol = '^NSEI'
            elif symbol in ['BANKNIFTY', 'NIFTY BANK']:
                yf_symbol = '^NSEBANK'
            elif symbol == 'SENSEX':
                yf_symbol = '^BSESN'
            elif symbol == 'INDIA VIX':
                yf_symbol = '^INDIAVIX'
            else:
                # Assume NSE equity if not an index
                # Handle standard tickers, remove any existing suffixes just in case
                clean_sym = symbol.replace('.NSE', '').replace('.BSE', '')
                yf_symbol = f"{clean_sym}.NS"
                
            ticker = yf.Ticker(yf_symbol)
            
            # Default to 1 month if no dates provided, or calculate period
            # yfinance calls are faster with period='1mo', '1y' etc
            hist = ticker.history(period="3mo")
            
            if hist.empty:
                logger.warning(f"No history found for {yf_symbol}")
                return []
                
            out = []
            # hist is a pandas DataFrame
            # Fill NaNs to avoid JSON serialization errors (NaN is not valid JSON)
            hist = hist.fillna(0)
            
            # Index is DatetimeIndex
            for date, row in hist.iterrows():
                try:
                    # date is Timestamp
                    def safe_float(v):
                        try: 
                            f = float(v)
                            if math.isnan(f) or math.isinf(f): return 0.0
                            return f
                        except: return 0.0
                    
                    def safe_int(v):
                        try: return int(v)
                        except: return 0

                    out.append({
                        'date': date.isoformat(),
                        'open': safe_float(row['Open']),
                        'high': safe_float(row['High']),
                        'low': safe_float(row['Low']),
                        'close': safe_float(row['Close']),
                        'volume': safe_int(row['Volume']),
                        'symbol': symbol
                    })
                except Exception as row_err:
                     logger.warning(f"Error parsing row for {symbol}: {row_err}")
                     continue
                
            # Sort by date ascending
            return out

        except Exception as e:
            logger.error(f"Error fetching historical data via yfinance for {symbol}: {e}")
            return []

    def marketfeed_ltp_by_symbols(self, symbols: list) -> dict:
        """Stub for marketfeed ltp"""
        out = {}
        for s in symbols:
            # Try to get quote? Too slow. Just mock or return 0.
            out[s] = 0.0
        return out

    def get_top_gainers(self, exchange='NSE', limit=10):
        """Fetch top gainers from NSE"""
        try:
            # Update headers for market data
            self.session.headers.update({
                'Referer': 'https://www.nseindia.com/market-data/top-gainers-loosers'
            })
            
            data = self._fetch(self.API_GAINERS_URL)
            if not data:
                return []
            
            # Prioritize NIFTY
            source = data.get('NIFTY') or data.get('NIFTY 50') or {}
            items = source.get('data', [])
            
            if not items:
                 # Try other keys
                 for k in ['NIFTY', 'BANKNIFTY', 'SECURITIES', 'FO']:
                     s = data.get(k, {})
                     if s and 'data' in s and s['data']:
                         items = s['data']
                         break
            
            if not items and 'data' in data:
                items = data['data']
                
            # Helper for pChange
            def get_pct(item):
                try:
                    return float(item.get('pChange') or item.get('perChange') or 0.0)
                except:
                    return 0.0

            sorted_items = sorted(items, key=get_pct, reverse=True)
            return sorted_items[:limit]
        except Exception as e:
            logger.error(f"Error fetching top gainers: {e}")
            return []

    def get_top_losers(self, exchange='NSE', limit=10):
        """Fetch top losers from NSE"""
        try:
            self.session.headers.update({
                'Referer': 'https://www.nseindia.com/market-data/top-gainers-loosers'
            })
            
            data = self._fetch(self.API_LOSERS_URL)
            if not data:
                return []
            
            source = data.get('NIFTY') or data.get('NIFTY 50') or {}
            items = source.get('data', [])
            
            if not items:
                 for k in ['NIFTY', 'BANKNIFTY', 'FO']: 
                     s = data.get(k, {})
                     if s and 'data' in s and s['data']:
                         items = s['data']
                         break

            def get_pct(item):
                try:
                    return float(item.get('pChange') or item.get('perChange') or 0.0)
                except:
                    return 0.0

            sorted_items = sorted(items, key=get_pct) # Ascending
            return sorted_items[:limit]
        except Exception as e:
            logger.error(f"Error fetching top losers: {e}")
            return []
            
    def get_most_active(self, exchange='NSE', limit=10):
        """Fetch most active securities by value"""
        try:
            self.session.headers.update({
                'Referer': 'https://www.nseindia.com/market-data/most-active-securities'
            })
            
            data = self._fetch(self.API_MOST_ACTIVE_URL)
            if not data:
                return []
            
            items = data.get('data', [])
            if not items and 'securities' in data:
                 items = data['securities'].get('data', [])
            
            return items[:limit]
        except Exception as e:
            logger.error(f"Error fetching most active: {e}")
            return []

    def get_instruments_master(self, exchange='NSE'):
        return []

    def marketfeed_quote(self, grouped_ids: dict):
        return {}

    def marketfeed_ltp(self, grouped_ids: dict):
        return {}
        
    def marketfeed_ohlc(self, grouped_ids: dict):
        return {}

    def get_market_status(self):
        """Fetch market status from NSE"""
        try:
            self.session.headers.update({
                'Referer': 'https://www.nseindia.com/'
            })
            
            data = self._fetch(self.API_MARKET_STATUS_URL)
            if not data:
                return {'status': 'closed', 'timestamp': datetime.now().isoformat()}

            # Find the primary market status object
            market_state = None
            if 'marketState' in data and isinstance(data['marketState'], list):
                # Find 'Capital Market'
                for state in data['marketState']:
                    if state.get('market') == 'Capital Market':
                        market_state = state
                        break
                if not market_state:
                    market_state = data['marketState'][0] if data['marketState'] else {}
            
            if not market_state:
                 return {'status': 'closed', 'timestamp': datetime.now().isoformat()}

            status = str(market_state.get('marketStatus') or 'closed').lower()
            
            return {
                'status': 'open' if 'open' in status else 'closed',
                'timestamp': data.get('timestamp') or datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Error fetching market status: {e}")
            return {'status': 'closed', 'timestamp': datetime.now().isoformat()}
