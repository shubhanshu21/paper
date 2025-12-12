from functools import wraps
from flask_limiter.util import get_remote_address
from app.extensions import limiter

def get_user_id():
    try:
        return get_jwt_identity()
    except Exception:
        return None

def rate_limit_per_user(limit, period):
    def decorator(f):
        if isinstance(period, int):
            limit_string = f"{limit} per {period} seconds"
        else:
            limit_string = f"{limit} per {period}"
        @limiter.limit(limit_string)
        @wraps(f)
        def wrapped(*args, **kwargs):
            return f(*args, **kwargs)
        return wrapped
    return decorator
