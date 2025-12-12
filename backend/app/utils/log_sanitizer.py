"""
FIX #10: Log Sanitization
Remove sensitive data from logs (passwords, tokens, API keys, etc.)
"""

import re
import json
from typing import Any, Dict

# Sensitive fields that should be redacted from logs
SENSITIVE_FIELDS = {
    'password', 'pwd', 'passwd',
    'token', 'access_token', 'refresh_token', 'bearer',
    'authorization', 'auth',
    'api_key', 'apikey', 'api-key',
    'secret', 'secret_key',
    'private_key', 'privatekey',
    'client_secret',
    'card_number', 'cardnumber', 'card_no',
    'cvv', 'cvc',
    'ssn', 'social_security',
    'credit_card', 'creditcard',
}

# Regex patterns for sensitive data
SENSITIVE_PATTERNS = {
    'jwt': r'eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',
    'api_key': r'[a-zA-Z0-9]{32,}',  # Long alphanumeric strings
    'credit_card': r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b',
    'email': r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
}

def redact_sensitive_data(data: Any, depth: int = 0) -> Any:
    """
    Recursively redact sensitive data from dictionaries and strings
    
    Args:
        data: The data to redact (dict, list, string, or other)
        depth: Current recursion depth (to prevent infinite recursion)
    
    Returns:
        Redacted version of the data
    """
    if depth > 10:  # Prevent infinite recursion
        return data
    
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            # Check if key is sensitive
            if any(sensitive in key.lower() for sensitive in SENSITIVE_FIELDS):
                result[key] = '***REDACTED***'
            else:
                result[key] = redact_sensitive_data(value, depth + 1)
        return result
    
    elif isinstance(data, list):
        return [redact_sensitive_data(item, depth + 1) for item in data]
    
    elif isinstance(data, str):
        redacted = data
        
        # Redact JWT tokens
        redacted = re.sub(
            SENSITIVE_PATTERNS['jwt'],
            '***JWT_REDACTED***',
            redacted
        )
        
        # Redact credit card numbers
        redacted = re.sub(
            SENSITIVE_PATTERNS['credit_card'],
            '***CARD_REDACTED***',
            redacted
        )
        
        return redacted
    
    return data

def create_sanitized_log_entry(
    message: str,
    extra: Dict[str, Any] = None,
    **kwargs
) -> tuple:
    """
    Create a sanitized log entry by removing sensitive data
    
    Args:
        message: The log message
        extra: Extra data to include in logs
        **kwargs: Additional keyword arguments
    
    Returns:
        Tuple of (sanitized_message, sanitized_extra)
    """
    sanitized_message = message
    sanitized_extra = {}
    
    if extra:
        sanitized_extra = redact_sensitive_data(extra)
    
    # Redact any sensitive patterns in the message itself
    sanitized_message = redact_sensitive_data(sanitized_message)
    
    return sanitized_message, sanitized_extra

def safe_json_stringify(obj: Any, max_length: int = 1000) -> str:
    """
    Safely convert object to JSON string with length limit
    
    Args:
        obj: Object to stringify
        max_length: Maximum length of result (truncate if longer)
    
    Returns:
        JSON string representation (redacted and truncated)
    """
    try:
        # Redact sensitive data first
        redacted = redact_sensitive_data(obj)
        
        # Convert to JSON
        result = json.dumps(redacted, default=str)
        
        # Truncate if too long
        if len(result) > max_length:
            result = result[:max_length] + '... (truncated)'
        
        return result
    except Exception as e:
        return f"[Error serializing object: {str(e)}]"
