"""
Trading calculations utility for paper trading (₹0 commission)
Educational purpose - shows actual brokerage/tax calculations
"""
from decimal import Decimal, ROUND_HALF_UP

# Paper trading mode - actual charges are 0 but calculations are shown
PAPER_TRADING_MODE = True

# Brokerage rates (in percentage)
EQUITY_DELIVERY_RATE = Decimal('0.03')  # 0.03%
INTRADAY_RATE = Decimal('0.05')  # 0.05%
MIN_BROKERAGE = Decimal('20')  # ₹20 minimum

# Tax rates
STT_RATE = Decimal('0.1')  # 0.1% on sell
GST_RATE = Decimal('18')  # 18% on brokerage
STAMP_DUTY_RATE = Decimal('0.015')  # 0.015% on buy

def calculate_brokerage(value, order_type='delivery', is_paper_trading=True):
    """
    Calculate brokerage charges
    
    Args:
        value (float/Decimal): Order value (quantity * price)
        order_type (str): 'delivery' or 'intraday'
        is_paper_trading (bool): True for paper trading (returns 0)
    
    Returns:
        dict: {
            'brokerage_amount': Calculated brokerage,
            'actual_charge': 0 for paper trading,
            'rate': Applicable rate,
            'is_paper_trading': Boolean flag
        }
    """
    value = Decimal(str(value))
    
    # Determine rate based on order type
    if order_type.lower() == 'intraday':
        rate = INTRADAY_RATE
    else:  # delivery
        rate = EQUITY_DELIVERY_RATE
    
    # Calculate brokerage (percentage of value)
    calculated_brokerage = (value * rate / Decimal('100')).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    
    # Apply minimum brokerage
    brokerage_amount = max(calculated_brokerage, MIN_BROKERAGE)
    
    # For paper trading, actual charge is 0 but we show the calculation
    actual_charge = Decimal('0') if is_paper_trading else brokerage_amount
    
    return {
        'brokerage_amount': float(brokerage_amount),
        'actual_charge': float(actual_charge),
        'rate': float(rate),
        'min_brokerage': float(MIN_BROKERAGE),
        'is_paper_trading': is_paper_trading,
        'notes': 'Paper trading mode - ₹0 commission, educational display only'
    }

def calculate_taxes(value, transaction_type='buy'):
    """
    Calculate all applicable taxes
    
    Args:
        value (float/Decimal): Order value (quantity * price)
        transaction_type (str): 'buy' or 'sell'
    
    Returns:
        dict: Breakdown of all taxes
            {
                'stt': Securities Transaction Tax (0.1% on sell only),
                'stamp_duty': Stamp duty (0.015% on buy only),
                'gst': GST on brokerage (18%),
                'total_taxes': Sum of all taxes,
                'breakdown': Detailed breakdown of each tax
            }
    """
    value = Decimal(str(value))
    
    taxes = {
        'stt': Decimal('0'),
        'stamp_duty': Decimal('0'),
        'gst': Decimal('0')
    }
    
    # STT - only on sell
    if transaction_type.lower() == 'sell':
        taxes['stt'] = (value * STT_RATE / Decimal('100')).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    
    # Stamp duty - only on buy
    if transaction_type.lower() == 'buy':
        taxes['stamp_duty'] = (value * STAMP_DUTY_RATE / Decimal('100')).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    
    # GST on brokerage (18% of calculated brokerage)
    brokerage_calc = calculate_brokerage(value, order_type='delivery')
    brokerage_amount = Decimal(str(brokerage_calc['brokerage_amount']))
    taxes['gst'] = (brokerage_amount * GST_RATE / Decimal('100')).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    
    total_taxes = taxes['stt'] + taxes['stamp_duty'] + taxes['gst']
    
    return {
        'stt': {
            'amount': float(taxes['stt']),
            'rate': float(STT_RATE),
            'applicable_on': 'sell',
            'description': 'Securities Transaction Tax'
        },
        'stamp_duty': {
            'amount': float(taxes['stamp_duty']),
            'rate': float(STAMP_DUTY_RATE),
            'applicable_on': 'buy',
            'description': 'Stamp Duty'
        },
        'gst': {
            'amount': float(taxes['gst']),
            'rate': float(GST_RATE),
            'applicable_on': 'brokerage',
            'description': 'GST on Brokerage'
        },
        'total_taxes': float(total_taxes),
        'breakdown': {
            'stt_percent': float(STT_RATE),
            'stamp_duty_percent': float(STAMP_DUTY_RATE),
            'gst_percent': float(GST_RATE),
            'total_tax_percentage': float(STT_RATE + STAMP_DUTY_RATE)
        }
    }

def calculate_net_amount(value, transaction_type='buy', quantity=1, price=None):
    """
    Calculate net amount after brokerage and taxes
    
    Args:
        value (float/Decimal): Order value (quantity * price)
        transaction_type (str): 'buy' or 'sell'
        quantity (int): Number of shares
        price (float): Price per share
    
    Returns:
        dict: {
            'gross_value': Original order value,
            'brokerage': Brokerage charges,
            'taxes': All taxes breakdown,
            'total_charges': Total of brokerage + taxes,
            'net_amount': Final amount after all charges,
            'transaction_type': buy/sell,
            'actual_cash_impact': Amount actually debited/credited (paper trading = 0 charges)
        }
    """
    value = Decimal(str(value))
    
    # Get brokerage and taxes
    brokerage_calc = calculate_brokerage(value, order_type='delivery')
    taxes_calc = calculate_taxes(value, transaction_type=transaction_type)
    
    brokerage = Decimal(str(brokerage_calc['brokerage_amount']))
    total_taxes = Decimal(str(taxes_calc['total_taxes']))
    total_charges = brokerage + total_taxes
    
    # Calculate net amount
    if transaction_type.lower() == 'buy':
        # For buy: add all charges
        net_amount = value + total_charges
        actual_cash_impact = value  # Paper trading: 0 charges
    else:  # sell
        # For sell: subtract all charges
        net_amount = value - total_charges
        actual_cash_impact = value  # Paper trading: 0 charges
    
    return {
        'gross_value': float(value),
        'quantity': quantity,
        'price_per_share': float(price) if price else float(value / Decimal(str(quantity))),
        'brokerage': {
            'calculated': float(brokerage),
            'actual_charge': float(brokerage_calc['actual_charge']),
            'rate': float(brokerage_calc['rate'])
        },
        'taxes': {
            'stt': float(taxes_calc['stt']['amount']),
            'stamp_duty': float(taxes_calc['stamp_duty']['amount']),
            'gst': float(taxes_calc['gst']['amount']),
            'total': float(total_taxes)
        },
        'total_charges': float(total_charges),
        'total_charges_actual': 0.0,  # Paper trading mode
        'net_amount': float(net_amount),
        'actual_cash_impact': float(actual_cash_impact),
        'transaction_type': transaction_type.lower(),
        'paper_trading_mode': True,
        'summary': {
            'gross': float(value),
            'charges': float(total_charges),
            'actual_charges': 0.0,
            'net': float(net_amount)
        }
    }

def get_order_cost_breakdown(quantity, price, transaction_type='buy', order_type='delivery'):
    """
    Get complete cost breakdown for an order (user-friendly format)
    
    Args:
        quantity (int): Number of shares
        price (float): Price per share
        transaction_type (str): 'buy' or 'sell'
        order_type (str): 'delivery' or 'intraday'
    
    Returns:
        dict: Complete breakdown with all details
    """
    value = Decimal(str(quantity * price))
    
    brokerage_calc = calculate_brokerage(value, order_type=order_type)
    taxes_calc = calculate_taxes(value, transaction_type=transaction_type)
    net_calc = calculate_net_amount(value, transaction_type=transaction_type, quantity=quantity, price=price)
    
    if transaction_type.lower() == 'buy':
        direction = 'Debit from wallet'
        amount_text = 'You will pay'
    else:
        direction = 'Credit to wallet'
        amount_text = 'You will receive'
    
    return {
        'order_summary': {
            'transaction_type': transaction_type.upper(),
            'order_type': order_type.upper(),
            'quantity': quantity,
            'price_per_share': float(price),
            'total_value': float(value),
            'direction': direction
        },
        'charges_breakdown': {
            'brokerage': {
                'rate': f"{brokerage_calc['rate']}%",
                'min_charge': f"₹{brokerage_calc['min_brokerage']}",
                'calculated_charge': f"₹{brokerage_calc['brokerage_amount']}",
                'actual_charge': f"₹{brokerage_calc['actual_charge']}",
                'note': 'Paper trading - educational display'
            },
            'taxes': {
                'stt': f"₹{taxes_calc['stt']['amount']} (0.1% on sell)" if transaction_type.lower() == 'sell' else 'N/A',
                'stamp_duty': f"₹{taxes_calc['stamp_duty']['amount']} (0.015% on buy)" if transaction_type.lower() == 'buy' else 'N/A',
                'gst': f"₹{taxes_calc['gst']['amount']} (18% on brokerage)",
                'total_taxes': f"₹{taxes_calc['total_taxes']}"
            }
        },
        'amount_details': {
            'gross_amount': f"₹{net_calc['gross_value']}",
            'total_charges': f"₹{net_calc['total_charges']} (calculated)",
            'actual_charges': f"₹{net_calc['total_charges_actual']} (paper trading)",
            'net_amount': f"₹{net_calc['net_amount']}",
            'actual_cash_impact': f"₹{net_calc['actual_cash_impact']} (in paper trading)",
            'message': amount_text
        },
        'paper_trading_note': 'This is paper trading with ₹0 commission. Charges shown are for educational purposes only.'
    }


if __name__ == "__main__":
    # Example usage
    print("=" * 60)
    print("BUY ORDER EXAMPLE: 10 shares @ ₹500")
    print("=" * 60)
    buy_breakdown = get_order_cost_breakdown(
        quantity=10,
        price=500,
        transaction_type='buy',
        order_type='delivery'
    )
    import json
    print(json.dumps(buy_breakdown, indent=2))
    
    print("\n" + "=" * 60)
    print("SELL ORDER EXAMPLE: 10 shares @ ₹550")
    print("=" * 60)
    sell_breakdown = get_order_cost_breakdown(
        quantity=10,
        price=550,
        transaction_type='sell',
        order_type='delivery'
    )
    print(json.dumps(sell_breakdown, indent=2))
