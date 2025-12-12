"""
FIX #8: Rate Limit Headers
Add X-RateLimit-* headers to all responses for client-side rate limit handling
"""

from flask import g
from functools import wraps
from app.utils.logger import get_logger

logger = get_logger('rate_limit_headers')

def add_rate_limit_headers(app):
    """Add rate limit headers to responses"""
    
    @app.after_request
    def after_request_add_rate_limit_headers(response):
        """Add X-RateLimit headers to response"""
        try:
            # Check if rate limit info was stored by limiter
            if hasattr(g, 'view_limits'):
                # Extract limit info from flask-limiter
                limits = g.view_limits
                if limits:
                    # limits format: ["50 per 1 minute"]
                    limit_str = str(limits[0]) if limits else ""
                    if limit_str:
                        parts = limit_str.split()
                        if len(parts) >= 2:
                            try:
                                limit_count = int(parts[0])
                                response.headers['X-RateLimit-Limit'] = str(limit_count)
                                
                                # Try to get remaining from limiter storage
                                # This requires custom limiter implementation
                                remaining = getattr(g, 'rate_limit_remaining', limit_count)
                                response.headers['X-RateLimit-Remaining'] = str(remaining)
                                
                                # Calculate reset time (simplified - 1 minute from now)
                                import time
                                reset_time = int(time.time()) + 60
                                response.headers['X-RateLimit-Reset'] = str(reset_time)
                            except (ValueError, IndexError):
                                pass
        except Exception as e:
            logger.error(f"Error adding rate limit headers: {e}")
        
        return response
