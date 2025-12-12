"""
Input validation utilities for production-grade security.
FIX #2: Comprehensive input validation
"""

import re
from typing import Any, Dict, List, Tuple, Optional

class ValidationError(ValueError):
    """Custom validation error with detailed messages"""
    pass


class OrderValidator:
    """Validates order data according to business rules"""
    
    # Constants for order validation
    MIN_QUANTITY = 1
    MAX_QUANTITY = 1_000_000  # Max 1 million shares per order
    MIN_PRICE = 0.01
    MAX_PRICE = 1_000_000  # Max 1 million per share
    MAX_ORDER_VALUE = 10_000_000_000  # Max 10 billion per order
    
    VALID_ORDER_TYPES = {'LIMIT', 'MARKET'}
    VALID_ORDER_MODES = {'BUY', 'SELL'}
    
    @classmethod
    def validate_symbol(cls, symbol: str) -> str:
        """
        Validate and sanitize stock symbol.
        
        Args:
            symbol: Stock symbol string
            
        Returns:
            Sanitized symbol (uppercase, alphanumeric + dash)
            
        Raises:
            ValidationError: If symbol is invalid
        """
        if not symbol:
            raise ValidationError("Symbol cannot be empty")
        
        if not isinstance(symbol, str):
            raise ValidationError("Symbol must be a string")
        
        symbol = str(symbol).strip().upper()
        
        if len(symbol) < 1 or len(symbol) > 20:
            raise ValidationError("Symbol must be between 1-20 characters")
        
        # Allow alphanumeric and dash/underscore
        if not re.match(r'^[A-Z0-9\-_&]{1,20}$', symbol):
            raise ValidationError("Symbol contains invalid characters")
        
        return symbol
    
    @classmethod
    def validate_quantity(cls, quantity: Any) -> int:
        """
        Validate order quantity.
        
        Args:
            quantity: Quantity value
            
        Returns:
            Validated integer quantity
            
        Raises:
            ValidationError: If quantity is invalid
        """
        try:
            qty = int(quantity)
        except (ValueError, TypeError):
            raise ValidationError("Quantity must be an integer")
        
        if qty < cls.MIN_QUANTITY:
            raise ValidationError(f"Quantity must be at least {cls.MIN_QUANTITY}")
        
        if qty > cls.MAX_QUANTITY:
            raise ValidationError(f"Quantity cannot exceed {cls.MAX_QUANTITY:,}")
        
        return qty
    
    @classmethod
    def validate_price(cls, price: Any) -> float:
        """
        Validate order price.
        
        Args:
            price: Price value
            
        Returns:
            Validated float price
            
        Raises:
            ValidationError: If price is invalid
        """
        try:
            p = float(price)
        except (ValueError, TypeError):
            raise ValidationError("Price must be a number")
        
        if p < cls.MIN_PRICE:
            raise ValidationError(f"Price must be at least {cls.MIN_PRICE}")
        
        if p > cls.MAX_PRICE:
            raise ValidationError(f"Price cannot exceed {cls.MAX_PRICE:,}")
        
        return p
    
    @classmethod
    def validate_order_type(cls, order_type: str) -> str:
        """
        Validate order type.
        
        Args:
            order_type: Order type (LIMIT, MARKET)
            
        Returns:
            Validated uppercase order type
            
        Raises:
            ValidationError: If order type is invalid
        """
        if not order_type:
            raise ValidationError("Order type is required")
        
        ot = str(order_type).strip().upper()
        
        if ot not in cls.VALID_ORDER_TYPES:
            raise ValidationError(f"Order type must be one of: {', '.join(cls.VALID_ORDER_TYPES)}")
        
        return ot
    
    @classmethod
    def validate_order_mode(cls, order_mode: str) -> str:
        """
        Validate order mode (BUY/SELL).
        
        Args:
            order_mode: Order mode (BUY or SELL)
            
        Returns:
            Validated uppercase order mode
            
        Raises:
            ValidationError: If order mode is invalid
        """
        if not order_mode:
            raise ValidationError("Order mode is required")
        
        om = str(order_mode).strip().upper()
        
        if om not in cls.VALID_ORDER_MODES:
            raise ValidationError(f"Order mode must be one of: {', '.join(cls.VALID_ORDER_MODES)}")
        
        return om
    
    @classmethod
    def validate_order_data(cls, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate complete order data.
        
        Args:
            order_data: Dictionary with order parameters
            
        Returns:
            Validated and sanitized order data
            
        Raises:
            ValidationError: If any field is invalid
        """
        if not isinstance(order_data, dict):
            raise ValidationError("Order data must be a dictionary")
        
        # Validate required fields
        validated = {}
        
        validated['symbol'] = cls.validate_symbol(order_data.get('symbol'))
        validated['quantity'] = cls.validate_quantity(order_data.get('quantity'))
        validated['order_type'] = cls.validate_order_type(order_data.get('order_type', 'MARKET'))
        validated['order_mode'] = cls.validate_order_mode(order_data.get('order_mode', 'BUY'))
        
        # Price is optional for MARKET orders, required for LIMIT
        if validated['order_type'] == 'LIMIT':
            if 'price' not in order_data or order_data['price'] is None:
                raise ValidationError("Price is required for LIMIT orders")
            validated['price'] = cls.validate_price(order_data['price'])
        elif validated['order_type'] == 'MARKET':
            if 'price' in order_data and order_data['price'] is not None:
                validated['price'] = cls.validate_price(order_data['price'])
        
        # Validate order value
        price = validated.get('price', 0)
        if price > 0:
            order_value = validated['quantity'] * price
            if order_value > cls.MAX_ORDER_VALUE:
                raise ValidationError(f"Order value cannot exceed {cls.MAX_ORDER_VALUE:,}")
        
        # Optional fields
        if 'validity' in order_data and order_data['validity']:
            validity = str(order_data['validity']).strip().upper()
            if validity not in {'DAY', 'GTC'}:
                raise ValidationError("Validity must be DAY or GTC")
            validated['validity'] = validity
            
        # FIX: Preserve Option Fields
        if 'strike_price' in order_data:
            validated['strike_price'] = order_data['strike_price']
        if 'option_type' in order_data:
            validated['option_type'] = order_data['option_type']
        if 'expiry_date' in order_data:
            validated['expiry_date'] = order_data['expiry_date']
            
        return validated


class UserInputValidator:
    """Validates user input data"""
    
    @classmethod
    def validate_email(cls, email: str) -> str:
        """Validate email format"""
        if not email:
            raise ValidationError("Email is required")
        
        email = str(email).strip().lower()
        
        # Simple email regex
        if not re.match(r'^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$', email):
            raise ValidationError("Invalid email format")
        
        if len(email) > 255:
            raise ValidationError("Email is too long")
        
        return email
    
    @classmethod
    def validate_password(cls, password: str) -> str:
        """
        Validate password strength.
        
        Requirements:
        - At least 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one digit
        """
        if not password:
            raise ValidationError("Password is required")
        
        password_str = str(password)
        
        if len(password_str) < 8:
            raise ValidationError("Password must be at least 8 characters long")
        
        if len(password_str) > 128:
            raise ValidationError("Password is too long")
        
        if not re.search(r'[A-Z]', password_str):
            raise ValidationError("Password must contain at least one uppercase letter")
        
        if not re.search(r'[a-z]', password_str):
            raise ValidationError("Password must contain at least one lowercase letter")
        
        if not re.search(r'\d', password_str):
            raise ValidationError("Password must contain at least one digit")
        
        return password_str
    
    @classmethod
    def validate_username(cls, username: Optional[str]) -> Optional[str]:
        """Validate username"""
        if not username:
            return None
        
        username = str(username).strip()
        
        if len(username) < 3:
            raise ValidationError("Username must be at least 3 characters")
        
        if len(username) > 80:
            raise ValidationError("Username is too long")
        
        if not re.match(r'^[a-zA-Z0-9_-]{3,80}$', username):
            raise ValidationError("Username can only contain letters, numbers, dashes, and underscores")
        
        return username
    
    @classmethod
    def validate_full_name(cls, full_name: Optional[str]) -> Optional[str]:
        """Validate full name"""
        if not full_name:
            return None
        
        full_name = str(full_name).strip()
        
        if len(full_name) > 100:
            raise ValidationError("Full name is too long")
        
        # Allow letters, spaces, hyphens, and common punctuation
        if not re.match(r"^[a-zA-Z\s\-']{1,100}$", full_name):
            raise ValidationError("Full name contains invalid characters")
        
        return full_name


class RateLimitValidator:
    """Validates rate limiting parameters"""
    
    @classmethod
    def validate_pagination(cls, page: Any, per_page: Any) -> Tuple[int, int]:
        """Validate pagination parameters"""
        try:
            p = int(page) if page else 1
            pp = int(per_page) if per_page else 20
        except (ValueError, TypeError):
            raise ValidationError("Page and per_page must be integers")
        
        if p < 1:
            raise ValidationError("Page must be at least 1")
        
        if pp < 1 or pp > 100:
            raise ValidationError("Per-page must be between 1 and 100")
        
        return p, pp
