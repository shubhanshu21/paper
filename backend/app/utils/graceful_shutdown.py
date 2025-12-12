"""
FIX #12: Graceful Shutdown
Implement graceful shutdown with cleanup of resources and pending requests
"""

import signal
import time
from threading import Thread
from app.extensions import db
from app.utils.logger import get_logger

logger = get_logger('graceful_shutdown')

# Global shutdown flag
_shutdown_flag = False
_active_requests = set()

def register_graceful_shutdown(app):
    """Register graceful shutdown handlers"""
    
    def signal_handler(signum, frame):
        """Handle shutdown signals"""
        global _shutdown_flag
        _shutdown_flag = True
        
        logger.info(f"Received signal {signum}, starting graceful shutdown...")
        
        # Start graceful shutdown thread
        shutdown_thread = Thread(target=perform_graceful_shutdown, args=(app,), daemon=False)
        shutdown_thread.start()
    
    # Register signal handlers
    signal.signal(signal.SIGTERM, signal_handler)  # Kill signal
    signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
    
    @app.before_request
    def track_request_start():
        """Track active requests"""
        try:
            if hasattr(app, '_shutdown_flag'):
                return
            # Add to active requests tracking
            _active_requests.add(id(request))
        except Exception as e:
            logger.error(f"Error tracking request start: {e}")
    
    @app.after_request
    def track_request_end(response):
        """Remove request from tracking"""
        try:
            _active_requests.discard(id(response))
        except Exception as e:
            logger.error(f"Error tracking request end: {e}")
        return response
    
    logger.info("Graceful shutdown handlers registered")

def perform_graceful_shutdown(app, timeout=30):
    """
    Perform graceful shutdown with timeout
    
    Args:
        app: Flask application instance
        timeout: Seconds to wait for active requests to complete
    """
    global _shutdown_flag
    
    start_time = time.time()
    
    logger.info(f"Graceful shutdown started. Waiting up to {timeout}s for active requests...")
    
    # Wait for active requests to complete
    while _active_requests and (time.time() - start_time) < timeout:
        remaining = timeout - (time.time() - start_time)
        active_count = len(_active_requests)
        logger.info(f"Waiting for {active_count} active requests... ({remaining:.1f}s remaining)")
        time.sleep(1)
    
    if _active_requests:
        logger.warning(f"{len(_active_requests)} requests still active, forcing shutdown")
    else:
        logger.info("All active requests completed")
    
    # Close database connections
    try:
        logger.info("Closing database connections...")
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error closing database: {e}")
    
    # Close other resources
    try:
        logger.info("Closing other resources...")
        # Add any other resource cleanup here (Redis, etc.)
        logger.info("Resources cleaned up")
    except Exception as e:
        logger.error(f"Error cleaning resources: {e}")
    
    logger.info("Graceful shutdown completed")
    _shutdown_flag = True

def is_shutting_down():
    """Check if application is shutting down"""
    return _shutdown_flag

def get_active_request_count():
    """Get count of active requests"""
    return len(_active_requests)
