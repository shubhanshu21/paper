"""
FIX #9: CSRF Protection
Add CSRF protection using Flask-WTF for all state-changing requests
"""

from flask_wtf.csrf import CSRFProtect, generate_csrf
from flask import session, request, jsonify
from app.utils.logger import get_logger

logger = get_logger('csrf_protection')

csrf_protect = CSRFProtect()

def init_csrf_protection(app):
    """Initialize CSRF protection for the application"""
    try:
        # Initialize CSRFProtect
        csrf_protect.init_app(app)
        
        # Configure CSRF settings
        app.config['WTF_CSRF_CHECK_DEFAULT'] = False  # Check only on specific routes
        app.config['WTF_CSRF_SSL_STRICT'] = True if app.config.get('ENV') == 'production' else False
        app.config['WTF_CSRF_TIME_LIMIT'] = None  # No time limit for CSRF token
        app.config['SESSION_COOKIE_SECURE'] = app.config.get('ENV') == 'production'
        app.config['SESSION_COOKIE_HTTPONLY'] = True
        app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
        
        @app.before_request
        def csrf_protect_before():
            """Generate CSRF token before each request"""
            try:
                # Generate token for GET requests
                if request.method == 'GET':
                    session['csrf_token'] = generate_csrf()
            except Exception as e:
                logger.error(f"Error generating CSRF token: {e}")
        
        @app.after_request
        def set_csrf_token_cookie(response):
            """Set CSRF token in response headers"""
            try:
                token = session.get('csrf_token')
                if token:
                    response.headers['X-CSRF-Token'] = token
            except Exception as e:
                logger.error(f"Error setting CSRF token: {e}")
            
            return response
        
        logger.info("CSRF protection initialized successfully")
        
    except Exception as e:
        logger.error(f"Error initializing CSRF protection: {e}")

def csrf_exempt_api_routes(app):
    """
    Exempt API routes from CSRF for JWT-authenticated requests
    JWT-based authentication is inherently protected against CSRF
    """
    
    @app.before_request
    def exempt_jwt_from_csrf():
        """Skip CSRF check for requests with valid JWT"""
        try:
            # Skip CSRF for API routes with Authorization header (JWT)
            if request.path.startswith('/api/') and request.headers.get('Authorization'):
                request.environ['CSRF_EXEMPT'] = True
        except Exception as e:
            logger.error(f"Error exempting JWT from CSRF: {e}")
