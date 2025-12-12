import math

try:
    from py_vollib.black_scholes.greeks.analytical import delta as bs_delta
    from py_vollib.black_scholes.greeks.analytical import gamma as bs_gamma
    from py_vollib.black_scholes.greeks.analytical import theta as bs_theta
    from py_vollib.black_scholes.greeks.analytical import vega as bs_vega
    from py_vollib.black_scholes.implied_volatility import implied_volatility
    from py_vollib.black_scholes import black_scholes as bs_price
    _HAS_VOLLIB = True
except Exception:
    _HAS_VOLLIB = False


def _flag(opt_type):
    return 'c' if str(opt_type).upper() == 'CE' else 'p'


def calculate_delta(spot, strike, time_to_expiry, iv, option_type, r=0.05):
    if _HAS_VOLLIB:
        try:
            return float(bs_delta(_flag(option_type), spot, strike, time_to_expiry, r, iv))
        except Exception:
            pass
    return _bs_values(spot, strike, time_to_expiry, r, iv, option_type)['delta']


def calculate_gamma(spot, strike, time_to_expiry, iv, r=0.05):
    if _HAS_VOLLIB:
        try:
            return float(bs_gamma(spot, strike, time_to_expiry, r, iv))
        except Exception:
            pass
    return _bs_values(spot, strike, time_to_expiry, r, iv, 'CE')['gamma']


def calculate_theta(spot, strike, time_to_expiry, iv, option_type, r=0.05):
    if _HAS_VOLLIB:
        try:
            per_year = float(bs_theta(_flag(option_type), spot, strike, time_to_expiry, r, iv))
            return per_year / 365.0
        except Exception:
            pass
    return _bs_values(spot, strike, time_to_expiry, r, iv, option_type)['theta'] / 365.0


def calculate_vega(spot, strike, time_to_expiry, iv, r=0.05):
    # Vega is usually change in price per 1% change in IV (0.01)
    # BS Vega is change per 1 unit (100%) change in IV
    if _HAS_VOLLIB:
        try:
            raw_vega = float(bs_vega(spot, strike, time_to_expiry, r, iv))
            return raw_vega / 100.0
        except Exception:
            pass
    return _bs_values(spot, strike, time_to_expiry, r, iv, 'CE')['vega'] / 100.0


def calculate_implied_volatility(option_price, spot, strike, time_to_expiry, option_type, r=0.05):
    if _HAS_VOLLIB:
        try:
            return float(implied_volatility(option_price, spot, strike, time_to_expiry, r, _flag(option_type)))
        except Exception:
            pass
    # crude fallback: try sigma that minimizes price error (simple search)
    best = None
    best_err = None
    for sigma in (x / 100.0 for x in range(5, 100, 1)):
        p = _bs_values(spot, strike, time_to_expiry, r, sigma, option_type)['premium']
        err = abs(p - option_price)
        if best is None or err < best_err:
            best = sigma
            best_err = err
    return best or 0.25


def calculate_option_fair_value(spot, strike, time_to_expiry, iv, option_type, r=0.05):
    if _HAS_VOLLIB:
        try:
            return float(bs_price(_flag(option_type), spot, strike, time_to_expiry, r, iv))
        except Exception:
            pass
    return _bs_values(spot, strike, time_to_expiry, r, iv, option_type)['premium']


def _nd(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _bs_values(S, K, T, r, sigma, option_type):
    try:
        if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
            return {'premium': 0.0, 'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0}
        d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
        d2 = d1 - sigma * math.sqrt(T)
        Nd1 = _nd(d1)
        Nd2 = _nd(d2)
        pdf_d1 = math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi)
        if str(option_type).upper() == 'CE':
            premium = S * Nd1 - K * math.exp(-r * T) * Nd2
            delta = Nd1
            theta = (-S * pdf_d1 * sigma / (2 * math.sqrt(T)) - r * K * math.exp(-r * T) * Nd2)
        else:
            Nnd1 = 1 - Nd1
            Nnd2 = 1 - Nd2
            premium = K * math.exp(-r * T) * Nnd2 - S * Nnd1
            delta = Nd1 - 1
            theta = (-S * pdf_d1 * sigma / (2 * math.sqrt(T)) + r * K * math.exp(-r * T) * Nnd2)
        gamma = pdf_d1 / (S * sigma * math.sqrt(T))
        vega = S * pdf_d1 * math.sqrt(T)
        return {
            'premium': float(premium),
            'delta': float(delta),
            'gamma': float(gamma),
            'theta': float(theta),
            'vega': float(vega),
        }
    except Exception:
        return {'premium': 0.0, 'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0}

