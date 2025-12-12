"""
FIX #7: Request ID Tracking Middleware
Adds unique request ID to all requests for better tracing and logging
"""

import uuid
from flask import g, request
from app.utils.logger import get_logger

logger = get_logger('request_id')

def init_request_id_middleware(app):
    """Initialize request ID middleware"""
    
    @app.before_request
    def before_request():
        """Generate unique request ID for tracking"""
        try:
            # Check if request ID provided by client (for request chaining)
            request_id = request.headers.get('X-Request-ID')
            
            # If not provided, generate new UUID
            if not request_id:
                request_id = str(uuid.uuid4())
            
            # Store in Flask's g object (request-local storage)
            g.request_id = request_id
            g.request_start_time = request.args.get('_start_time', None)
            
            # Add to request headers for downstream services
            request.headers = request.headers.copy()
            
        except Exception as e:
            logger.error(f"Error generating request ID: {e}")
            g.request_id = str(uuid.uuid4())
    
    @app.after_request
    def after_request(response):
        """Add request ID to response headers"""
        try:
            request_id = getattr(g, 'request_id', None)
            if request_id:
                response.headers['X-Request-ID'] = request_id
                
                # Calculate request duration if available
                if hasattr(g, 'request_start_time') and g.request_start_time:
                    import time
                    duration = time.time() - g.request_start_time
                    response.headers['X-Request-Duration'] = f"{duration:.3f}s"
                
                # Log request completion
                logger.info(
                    f"Request completed",
                    extra={
                        'request_id': request_id,
                        'method': request.method,
                        'path': request.path,
                        'status_code': response.status_code,
                        'remote_addr': request.remote_addr
                    }
                )
        except Exception as e:
            logger.error(f"Error adding request ID to response: {e}")
        
        return response
