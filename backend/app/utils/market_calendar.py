"""
Indian Stock Market Calendar Utility
"""
from datetime import datetime, time, date
from dateutil.relativedelta import relativedelta
from pytz import timezone

# Indian Standard Time
IST = timezone('Asia/Kolkata')

# Fixed Indian market holidays
FIXED_HOLIDAYS = {
    'Republic Day': (1, 26),
    'Independence Day': (8, 15),
    'Gandhi Jayanti': (10, 2),
    'Christmas': (12, 25)
}

# Pre-calculated holidays for next 5 years (2023-2027)
INDIAN_MARKET_HOLIDAYS = {
    2023: [
        date(2023, 1, 26),  # Republic Day
        date(2023, 3, 7),   # Holi
        date(2023, 4, 7),   # Good Friday
        date(2023, 8, 15),  # Independence Day
        date(2023, 10, 2),  # Gandhi Jayanti
        date(2023, 11, 12), # Diwali
        date(2023, 12, 25)  # Christmas
    ],
    2024: [
        date(2024, 1, 26),  # Republic Day
        date(2024, 3, 25),  # Holi
        date(2024, 3, 29),  # Good Friday
        date(2024, 8, 15),  # Independence Day
        date(2024, 10, 2),  # Gandhi Jayanti
        date(2024, 10, 31), # Diwali
        date(2024, 12, 25)  # Christmas
    ],
    2025: [
        date(2025, 2, 26),  # Maha Shivratri
        date(2025, 3, 14),  # Holi
        date(2025, 3, 31),  # Id-Ul-Fitr
        date(2025, 4, 10),  # Shri Mahavir Jayanti
        date(2025, 4, 18),  # Good Friday
        date(2025, 8, 15),  # Independence Day
        date(2025, 10, 2),  # Gandhi Jayanti
        date(2025, 10, 21), # Diwali
        date(2025, 12, 25)  # Christmas
    ],
    2026: [
        date(2026, 1, 26),  # Republic Day
        date(2026, 3, 4),   # Holi
        date(2026, 4, 3),   # Good Friday
        date(2026, 5, 1),   # Maharashtra Day
        date(2026, 10, 2),  # Gandhi Jayanti
        date(2026, 10, 23), # Dussehra
        date(2026, 11, 11), # Diwali
        date(2026, 11, 27), # Guru Nanak Jayanti
        date(2026, 12, 25)  # Christmas
    ]
}

# Market hours (9:15 AM to 3:30 PM IST)
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)

def is_trading_day(check_date=None):
    """
    Check if a given date is a trading day (not weekend or holiday)
    
    Args:
        check_date (date): Date to check (defaults to today)
    
    Returns:
        bool: True if trading day, False otherwise
    """
    if check_date is None:
        check_date = datetime.now(IST).date()
    
    # Check weekend
    if check_date.weekday() >= 5:  # Saturday (5) or Sunday (6)
        return False
    
    # Check fixed holidays
    for holiday, (month, day) in FIXED_HOLIDAYS.items():
        if check_date.month == month and check_date.day == day:
            return False

    # Check variable holidays
    year = check_date.year
    if year in INDIAN_MARKET_HOLIDAYS:
        if check_date in INDIAN_MARKET_HOLIDAYS[year]:
            return False
    
    return True

def is_market_open():
    """
    Check if market is currently open
    
    Returns:
        tuple: (bool, str) - (True if open, next open time if closed)
    """
    now = datetime.now(IST)
    today = now.date()
    current_time = now.time()
    
    # Check if trading day
    if not is_trading_day(today):
        # Find next trading day
        next_day = today + relativedelta(days=+1)
        while not is_trading_day(next_day):
            next_day += relativedelta(days=+1)
        
        next_open = datetime.combine(next_day, MARKET_OPEN).astimezone(IST)
        return False, next_open
    
    # Check market hours
    if current_time < MARKET_OPEN:
        next_open = datetime.combine(today, MARKET_OPEN).astimezone(IST)
        return False, next_open
    elif current_time > MARKET_CLOSE:
        next_day = today + relativedelta(days=+1)
        while not is_trading_day(next_day):
            next_day += relativedelta(days=+1)
        
        next_open = datetime.combine(next_day, MARKET_OPEN).astimezone(IST)
        return False, next_open
    
    return True, None

# Example usage
if __name__ == "__main__":
    print(f"Is today a trading day? {is_trading_day()}")
    market_open, next_open = is_market_open()
    print(f"Is market open now? {market_open}")
    if not market_open:
        print(f"Next market open at: {next_open}")