"""
Logger configuration for the Broker application.
"""
import logging
import logging.handlers
import os
from datetime import datetime

# Create logs directory if it doesn't exist
log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)

# Create logger
logger = logging.getLogger('broker')
logger.setLevel(logging.DEBUG)

# Create formatters
formatter = logging.Formatter(
    '%(asctime)s - %(levelname)s - %(module)s - %(message)s'
)

# File handler (Standard FileHandler to avoid Windows rotation locking issues)
file_handler = logging.FileHandler(
    os.path.join(log_dir, 'app.log'),
    encoding='utf-8'
)
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(formatter)

# Console handler for development
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)  # Default to INFO for console
console_handler.setFormatter(formatter)

# Add handlers to logger
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# Configure specific loggers for different components
api_logger = logging.getLogger('broker.api')
auth_logger = logging.getLogger('broker.auth')
order_logger = logging.getLogger('broker.order')
dhan_logger = logging.getLogger('broker.dhan')
perf_logger = logging.getLogger('broker.perf')

# Set levels for specific loggers
api_logger.setLevel(logging.DEBUG)
auth_logger.setLevel(logging.INFO)
order_logger.setLevel(logging.DEBUG)
perf_logger.setLevel(logging.INFO)

# Performance file handler
perf_file_handler = logging.FileHandler(
    os.path.join(log_dir, 'performance.log'),
    encoding='utf-8'
)
perf_file_handler.setLevel(logging.INFO)
perf_file_handler.setFormatter(formatter)
perf_logger.addHandler(perf_file_handler)
dhan_logger.setLevel(logging.DEBUG)

# Log all API requests, responses, errors
def log_api_request(request):
    """Log API requests"""
    api_logger.debug(f"API Request: {request.method} {request.url} - Headers: {request.headers}")

def log_api_response(response):
    """Log API responses"""
    api_logger.debug(f"API Response: {response.status_code} - {response.text[:200]}...")

def log_api_error(error):
    """Log API errors"""
    api_logger.error(f"API Error: {error}")

# Log authentication attempts
def log_auth_attempt(user_id, success, method):
    """Log authentication attempts"""
    if success:
        auth_logger.info(f"Successful authentication for user {user_id} via {method}")
    else:
        auth_logger.warning(f"Failed authentication attempt for user {user_id} via {method}")

# Log order placements and executions
def log_order_placement(order):
    """Log order placement"""
    order_logger.info(f"Order placed: {order['symbol']} {order['quantity']} shares at {order['price']} via {order['order_type']}")

def log_order_execution(order_id, executed_price, quantity):
    """Log order execution"""
    order_logger.info(f"Order executed: {order_id} - Price: {executed_price}, Quantity: {quantity}")

# Log Dhan API calls
def log_dhan_call(endpoint, method, params=None, response=None):
    """Log Dhan API calls"""
    if response:
        dhan_logger.debug(f"Dhan API {method} {endpoint} - Response: {response.status_code}")
    else:
        dhan_logger.debug(f"Dhan API {method} {endpoint} - Params: {params}")

# Convenience function to get loggers
def get_logger(name):
    """Get a named logger"""
    return logging.getLogger(f'broker.{name}')

# Example usage in application
if __name__ == "__main__":
    # Test logging
    logger.info("Logger configured successfully")
    logger.debug("Debug message")
    logger.error("Error message")
