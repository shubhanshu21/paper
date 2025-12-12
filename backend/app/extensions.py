from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_cors import CORS
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import get_jwt_identity
import logging
import time
from sqlalchemy import event

db = SQLAlchemy()

jwt = JWTManager()
cors = CORS()

from flask_migrate import Migrate
migrate = Migrate()

def _rate_limit_key():
    try:
        ident = get_jwt_identity()
        if ident:
            return str(ident)
    except Exception:
        pass
    return get_remote_address()

limiter = Limiter(_rate_limit_key, storage_uri=os.getenv('RATE_LIMIT_STORAGE_URI', os.getenv('REDIS_URL', 'memory://')))


ENGINE_OPTIONS = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,
    'max_overflow': 20,
    'echo': False,
}


def init_db(app):
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = ENGINE_OPTIONS
    try:
        with app.app_context():
            engine = db.get_engine(app)

            @event.listens_for(engine, "before_cursor_execute")
            def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                conn.info["_query_start_time"] = time.time()

            @event.listens_for(engine, "after_cursor_execute")
            def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                start = conn.info.pop("_query_start_time", None)
                if start is None:
                    return
                duration = time.time() - start
                if duration > 0.5:
                    logging.getLogger('broker.perf').info(f"slow_query dur={duration:.3f}s sql={statement}")

            @event.listens_for(engine, "engine_connect")
            def engine_connect(conn):
                pool = engine.pool
                try:
                    size = pool.size()
                    checkedout = pool.checkedout()
                    overflow = pool.overflow()
                    if checkedout >= size + overflow:
                        logging.getLogger('broker.sql').error(f"Connection pool exhausted: checkedout={checkedout} size={size} overflow={overflow}")
                except Exception:
                    pass

            @event.listens_for(engine, "checkout")
            def checkout(dbapi_connection, connection_record, connection_proxy):
                connection_record.info['checkout_time'] = time.time()

            @event.listens_for(engine, "checkin")
            def checkin(dbapi_connection, connection_record):
                t0 = connection_record.info.pop('checkout_time', None)
                if t0 is not None:
                    held = time.time() - t0
                    if held > 300:
                        logging.getLogger('broker.sql').warning(f"Long-held DB connection ({held:.1f}s) detected")
    except Exception:
        pass
