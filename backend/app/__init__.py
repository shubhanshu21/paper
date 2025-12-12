"""
Application factory for the Broker app
"""
import os
from flask import Flask, Blueprint, jsonify, request
from datetime import datetime, timedelta
from sqlalchemy import text
import time
import os
try:
    import psutil
except Exception:
    psutil = None
from app.extensions import db
from dotenv import load_dotenv, find_dotenv
from flask_limiter.errors import RateLimitExceeded
from app.utils.logger import perf_logger
from flask_restx import Api
from flask_cors import CORS
from .extensions import db, migrate, jwt, limiter
# Force reload trigger 18

def create_app(config_name='development'):
    """Application factory"""
    app = Flask(__name__)
    try:
        env_path = find_dotenv()
        if env_path:
            load_dotenv(env_path, override=True)
        else:
            load_dotenv(override=True)
        try:
            base_dir = os.path.dirname(os.path.dirname(__file__))
            specific_env = os.path.join(base_dir, '.env')
            if os.path.exists(specific_env):
                load_dotenv(specific_env, override=True)
        except Exception:
            pass
    except Exception:
        pass
    app.config['START_TIME'] = datetime.utcnow()
    app.config['APP_VERSION'] = os.getenv('APP_VERSION', '1.0.0')

    # Load configuration
    if config_name == 'testing':
        from config import TestingConfig
        app.config.from_object(TestingConfig)
    elif config_name == 'production':
        from config import ProductionConfig
        app.config.from_object(ProductionConfig)
        if not app.config.get('SQLALCHEMY_DATABASE_URI'):
            raise ValueError("DATABASE_URL environment variable not set for ProductionConfig")
    else:
        from config import DevelopmentConfig
        app.config.from_object(DevelopmentConfig)
    # Ensure DB URL from environment if missing
    if not app.config.get('SQLALCHEMY_DATABASE_URI'):
        env_db = os.getenv('DATABASE_URL')
        if env_db:
            app.config['SQLALCHEMY_DATABASE_URI'] = env_db
    # Enforce DB URL for all environments
    if not app.config.get('SQLALCHEMY_DATABASE_URI'):
        raise RuntimeError("DATABASE_URL (or TEST_DATABASE_URL for testing) must be set to a MySQL URI")
    
    # Initialize extensions
    db.init_app(app)
    from .extensions import init_db
    init_db(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)

    def _ensure_avatar_col():
        try:
            with app.app_context():
                engine = db.get_engine(app)
                with engine.begin() as conn:
                    chk = conn.execute(text("SELECT COUNT(*) AS c FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'avatar_url'"))
                    r = chk.first()
                    c = int(r[0]) if r and r[0] is not None else 0
                    if c == 0:
                        conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(255) NULL"))
        except Exception:
            pass

    _ensure_avatar_col()
    try:
        with app.app_context():
            engine = db.get_engine(app)
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(255) NULL"))
    except Exception:
        pass

    @app.errorhandler(RateLimitExceeded)
    def ratelimit_handler(e):
        response = jsonify({
            "message": "Rate limit exceeded",
        })
        response.status_code = 429
        try:
            retry_after = getattr(e, 'retry_after', None)
            if retry_after is None:
                retry_after = 60
            response.headers["Retry-After"] = str(int(retry_after))
        except Exception:
            response.headers["Retry-After"] = "60"
        return response

    # Import models to ensure they are registered with SQLAlchemy
    from app import models

    # Register blueprints with the API
    from .routes import auth, market, orders, portfolio, watchlist, tradenotes, admin, options, positions, option_chain, strategy_calculator
    
    # API v1 Blueprint with Flask-RESTX
    api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')
    api = Api(
        api_v1,
        version='1.0',
        title='Broker API v1',
        description='API v1 for the Broker application',
        doc='/docs/'
    )

    # Namespaces routed under /api/v1
    api.add_namespace(auth.api, path='/auth')
    api.add_namespace(market.api, path='/market')
    api.add_namespace(orders.api, path='/orders')
    api.add_namespace(portfolio.api, path='/portfolio')
    api.add_namespace(watchlist.api, path='/watchlist')
    api.add_namespace(tradenotes.api, path='/trades')
    api.add_namespace(options.api, path='/options')
    api.add_namespace(positions.api, path='/positions')
    api.add_namespace(option_chain.api, path='/option-chain')
    api.add_namespace(strategy_calculator.api, path='/strategy')  # NEW: Strategy calculations

    app.register_blueprint(api_v1)

    admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')
    admin_api = Api(
        admin_bp,
        version='1.0',
        title='Broker Admin API',
        description='Administrative endpoints',
        doc='/docs/'
    )
    admin_api.add_namespace(admin.api, path='')
    app.register_blueprint(admin_bp)

    origin = os.getenv('FRONTEND_ORIGIN', 'http://localhost:5173')
    allowed_origins = [
        origin,
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'http://localhost:5174',
        'http://127.0.0.1:5174',
        'http://localhost:4173',
        'http://127.0.0.1:4173',
        'http://localhost:3000',
        'http://127.0.0.1:3000',
    ]
    CORS(
        app,
        resources={r"/*": {"origins": allowed_origins}},
        supports_credentials=True,
        methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"],
        allow_headers=["Authorization","Content-Type","X-Requested-With","Accept","Origin"],
        expose_headers=["API-Version","X-API-Deprecation"],
        max_age=86400,
        vary_header=True,
        always_send=True,
    )

    @app.after_request
    def _ensure_cors_headers(resp):
        o = request.headers.get('Origin')
        if o in allowed_origins:
            resp.headers['Access-Control-Allow-Origin'] = o
            resp.headers['Access-Control-Allow-Credentials'] = 'true'
            resp.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, X-Requested-With, Accept, Origin'
            resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
            resp.headers['Access-Control-Max-Age'] = '86400'
            resp.headers['Vary'] = 'Origin'
        try:
            resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            resp.headers['Pragma'] = 'no-cache'
            resp.headers['Expires'] = '0'
        except Exception:
            pass
        return resp

    @app.route('/api/<path:subpath>', methods=['OPTIONS'])
    def _cors_preflight(subpath):
        try:
            resp = jsonify({'ok': True})
            return resp, 200
        except Exception:
            return '', 200

    @app.after_request
    def add_version_headers(response):
      try:
        if request.path.startswith('/api/v1/'):
          response.headers['API-Version'] = '1.0'
          response.headers['X-API-Deprecation'] = 'This version will be deprecated on 2024-07-01'
      except Exception:
        pass
      return response

    @app.before_request
    def _perf_before():
        try:
            request._start_time = time.time()
        except Exception:
            pass

    @app.after_request
    def _perf_after(response):
        try:
            start = getattr(request, '_start_time', None)
            if start is not None:
                dur_ms = (time.time() - start) * 1000.0
                mem_mb = None
                if psutil:
                    try:
                        mem_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
                    except Exception:
                        mem_mb = None
                checkedout = None
                try:
                    engine = db.get_engine(app)
                    checkedout = engine.pool.checkedout()
                except Exception:
                    checkedout = None
                perf_logger.info(
                    f"request method={request.method} path={request.path} status={response.status_code} dur_ms={dur_ms:.1f} mem_mb={mem_mb if mem_mb is not None else 'n/a'} checkedout={checkedout if checkedout is not None else 'n/a'}"
                )
            if response.status_code == 429 and 'Retry-After' not in response.headers:
                try:
                    response.headers['Retry-After'] = '60'
                except Exception:
                    pass
        except Exception:
            pass
        return response

    @app.route('/api/health', methods=['GET'])
    def health():
        checks = {}
        all_ok = True
        # Database check
        try:
            db.session.execute(text('SELECT 1'))
            checks['database'] = 'ok'
        except Exception:
            checks['database'] = 'down'
            all_ok = False

        # Redis check
        try:
            import redis
            r = redis.from_url(os.getenv('REDIS_URL', 'redis://localhost:6379'))
            r.ping()
            checks['redis'] = 'ok'
        except Exception:
            checks['redis'] = 'down'
            all_ok = False


        # Celery check
        try:
            from celery_worker import celery
            try:
                insp = celery.control.inspect(timeout=3.0)
                s = insp.stats() or {}
                checks['celery'] = 'ok' if s else 'down'
            except Exception:
                resp = celery.control.ping(timeout=3.0)
                checks['celery'] = 'ok' if resp else 'down'
            if checks['celery'] != 'ok':
                from celery import Celery as Cel
                b = os.getenv('CELERY_BROKER_URL')
                rb = os.getenv('CELERY_RESULT_BACKEND')
                c2 = Cel(broker=b, backend=rb) if b or rb else None
                if c2:
                    r2 = c2.control.ping(timeout=3.0)
                    checks['celery'] = 'ok' if r2 else 'down'
            if checks['celery'] != 'ok':
                all_ok = False
        except Exception:
            checks['celery'] = 'down'
            all_ok = False

        started = app.config.get('START_TIME')
        now = datetime.utcnow()
        uptime_td = now - started if isinstance(started, datetime) else timedelta(0)
        days = uptime_td.days
        hours = uptime_td.seconds // 3600
        uptime_str = f"{days} days, {hours} hours"

        payload = {
            'status': 'healthy' if all_ok else 'degraded',
            'timestamp': now.isoformat() + 'Z',
            'checks': checks,
            'version': app.config.get('APP_VERSION', '1.0.0'),
            'uptime': uptime_str,
        }
        return jsonify(payload), (200 if all_ok else 503)
    
    @app.before_request
    def startup_init():
        if not hasattr(app, '_startup_inited'):
            app._startup_inited = True
            def _bg():
                try:
                    from app.services.market_service import market_service
                    try:
                        market_service.cleanup_stock_master()
                    except Exception:
                        pass
                    # DhanService logic removed
                    try:
                        engine = db.get_engine(app)
                        with engine.begin() as conn:
                            chk = conn.execute(text("SELECT COUNT(*) AS c FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'avatar_url'"))
                            r = chk.first()
                            c = int(r[0]) if r and r[0] is not None else 0
                            if c == 0:
                                conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(255) NULL"))
                    except Exception:
                        pass
                except Exception:
                    pass
            import threading
            try:
                threading.Thread(target=_bg, daemon=True).start()
            except Exception:
                pass
    
    import click
    from .utils.backup import backup_database, restore_database

    @app.cli.command("backup-db")
    def backup_db_command():
        """Creates a new database backup."""
        try:
            backup_file = backup_database()
            click.echo(f"Database backup created: {backup_file}")
        except Exception as e:
            click.echo(f"Error creating backup: {e}")

    @app.cli.command("restore-db")
    @click.argument("backup_file")
    def restore_db_command(backup_file):
        """Restores the database from a backup file."""
        try:
            restore_database(backup_file)
            click.echo(f"Database restored from: {backup_file}")
        except Exception as e:
            click.echo(f"Error restoring database: {e}")

    @app.cli.command("list-backups")
    def list_backups_command():
        """Lists available database backup files."""
        backup_dir = os.path.join(app.root_path, 'backups')
        if not os.path.exists(backup_dir):
            click.echo("No backups directory found.")
            return
        
        backups = [f for f in os.listdir(backup_dir) if f.endswith('.gz')]
        if not backups:
            click.echo("No backup files found.")
            return
        
        click.echo("Available backups:")
        for backup in sorted(backups):
            click.echo(f"- {backup}")

    @app.cli.command("backfill-main-portfolios")
    def backfill_main_portfolios_command():
        """Create 'Main Portfolio' for users missing one, using starting_balance."""
        from app.models import User, Portfolio
        import uuid
        created = 0
        try:
            users = User.query.all()
            for u in users:
                exists = Portfolio.query.filter_by(user_id=u.id, portfolio_name='Main Portfolio').first()
                if exists:
                    continue
                p = Portfolio(
                    id=str(uuid.uuid4()),
                    user_id=u.id,
                    portfolio_name='Main Portfolio',
                    cash_balance=float(u.starting_balance or 0.0),
                    total_invested=0.0,
                    total_value=float(u.starting_balance or 0.0),
                    total_pnl=0.0,
                    today_pnl=0.0,
                )
                db.session.add(p)
                created += 1
            db.session.commit()
            click.echo(f"Backfill complete. Created {created} portfolios.")
        except Exception as e:
            db.session.rollback()
            click.echo(f"Backfill failed: {e}")


    @app.cli.command("seed-indices")
    def seed_indices_command():
        from app.services.market_service import market_service
        try:
            res = market_service.seed_indices()
            click.echo(f"Seeded indices rows: {int(res.get('seeded', 0))}")
        except Exception as e:
            click.echo(f"Seed indices failed: {e}")

    @app.cli.command("seed-options")
    def seed_options_command():
        from app.extensions import db
        from app.models.option import OptionContract, OptionHolding
        from app.models.stock_master import StockMaster
        from app.models import User, Portfolio
        from app.services.nse_service import NseService
        from app.services.option_service import option_service
        from app.utils.options_calculator import (
            calculate_delta,
            calculate_gamma,
            calculate_theta,
            calculate_vega,
            calculate_option_fair_value,
        )
        import uuid
        from datetime import datetime as dt, timedelta, date
        import random
        from app.services.nse_service import NseService
        try:
            svc = NseService()
        except:
            svc = None
        def month_code(d):
            codes = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']
            return codes[d.month - 1], d.year % 100
        def format_cs(underlying, exp_dt, strike, typ):
            mon, yy = month_code(exp_dt)
            s = int(strike) if float(strike).is_integer() else strike
            return f"{str(underlying).upper().replace(' ', '')}{yy:02d}{mon}{s}{typ}"
        def default_spot(symbol):
            s = str(symbol).upper().replace(' ', '')
            if s in ('NIFTY','NIFTY50','NIFTY_50'):
                return 21000.0
            if s in ('BANKNIFTY','NIFTYBANK'):
                return 48000.0
            return 1000.0
        def lot_size_for(under):
            u = str(under).upper().replace(' ', '')
            if u in ('NIFTY','NIFTY50','NIFTY_50'):
                return 50
            if u in ('BANKNIFTY','NIFTYBANK'):
                return 15
            return 1
        def time_to_exp(exp_dt):
            return max(0.0, (exp_dt - dt.utcnow()).total_seconds() / (365.0 * 24 * 3600))
        indices = ['NIFTY','BANKNIFTY']
        top_symbols = ['RELIANCE','TCS','INFY','HDFCBANK','ICICIBANK','ITC','SBIN','BHARTIARTL','KOTAKBANK','LT']
        stocks = StockMaster.query.filter(StockMaster.symbol.in_(top_symbols)).all()
        underlyings = indices + [s.symbol for s in stocks]
        created_contracts = 0
        for sym in underlyings:
            expiries = svc.get_expiry_dates(sym) or []
            use_exps = expiries[:6]
            q = svc.get_quote(sym) or {}
            spot = float(q.get('lastPrice') or q.get('currentPrice') or 0) or default_spot(sym)
            step = 50 if spot >= 1000 else 10
            base = round(spot / step) * step
            low = base * 0.9
            high = base * 1.1
            min_k = round(low / step) * step
            max_k = round(high / step) * step
            strikes = []
            k = min_k
            while k <= max_k:
                strikes.append(float(k))
                k += step
            for exp_iso in use_exps:
                try:
                    exp_dt = dt.fromisoformat(exp_iso)
                except Exception:
                    continue
                T = time_to_exp(exp_dt)
                if T <= 0.0:
                    continue
                iv = 0.25 if sym in ('NIFTY','BANKNIFTY') else 0.30
                ls = lot_size_for(sym)
                for K in strikes:
                    for typ in ('CE','PE'):
                        cs = format_cs(sym, exp_dt, K, typ)
                        exists = OptionContract.query.filter_by(contract_symbol=cs).first()
                        if exists:
                            continue
                        premium = calculate_option_fair_value(spot, float(K), T, iv, typ)
                        delta = calculate_delta(spot, float(K), T, iv, typ)
                        gamma = calculate_gamma(spot, float(K), T, iv)
                        theta = calculate_theta(spot, float(K), T, iv, typ)
                        vega = calculate_vega(spot, float(K), T, iv)
                        oi = random.randint(5000, 200000)
                        vol = random.randint(100, 5000)
                        c = OptionContract(
                            id=str(uuid.uuid4()),
                            symbol=str(sym).upper(),
                            strike_price=float(K),
                            expiry_date=exp_dt.date(),
                            option_type=typ,
                            contract_symbol=cs,
                            lot_size=int(ls),
                            premium=float(premium),
                            open_interest=int(oi),
                            implied_volatility=float(iv),
                            delta=float(delta),
                            gamma=float(gamma),
                            theta=float(theta),
                            vega=float(vega),
                        )
                        db.session.add(c)
                        created_contracts += 1
        db.session.commit()
        demo = User.query.filter_by(email='demo@papertrading.com').first()
        if demo:
            p = Portfolio.query.filter_by(user_id=demo.id, portfolio_name='Main Portfolio').first()
            if not p:
                p = Portfolio(
                    id=str(uuid.uuid4()),
                    user_id=demo.id,
                    portfolio_name='Main Portfolio',
                    cash_balance=float(demo.starting_balance or 100000.0),
                    total_invested=0.0,
                    total_value=float(demo.starting_balance or 100000.0),
                    total_pnl=0.0,
                    today_pnl=0.0,
                )
                db.session.add(p)
                db.session.commit()
            expiries = svc.get_expiry_dates('NIFTY') or []
            use = expiries[0] if expiries else None
            atm = None
            if use:
                q = svc.get_quote('NIFTY') or {}
                S = float(q.get('lastPrice') or q.get('currentPrice') or 0) or default_spot('NIFTY')
                step = 50
                base = round(S / step) * step
                atm = base
            picks = []
            if use and atm:
                def cs_for(k, t):
                    try:
                        d = dt.fromisoformat(use)
                        return format_cs('NIFTY', d, k, t)
                    except Exception:
                        return None
                picks.append(cs_for(atm, 'CE'))
                picks.append(cs_for(atm + 100, 'CE'))
                picks.append(cs_for(atm - 100, 'PE'))
            rel_exp = (svc.get_expiry_dates('RELIANCE') or [use])[:1]
            rel_use = rel_exp[0] if rel_exp else use
            if rel_use:
                try:
                    d = dt.fromisoformat(rel_use)
                    rq = svc.get_quote('RELIANCE') or {}
                    RS = float(rq.get('lastPrice') or rq.get('currentPrice') or 0) or default_spot('RELIANCE')
                    rstep = 10
                    rbase = round(RS / rstep) * rstep
                    picks.append(format_cs('RELIANCE', d, rbase + 20, 'CE'))
                except Exception:
                    pass
            picks = [cs for cs in picks if cs]
            for i, cs in enumerate(picks):
                try:
                    if i < 3:
                        option_service.execute_option_buy(demo.id, cs, 1)
                    else:
                        option_service.execute_option_sell(demo.id, cs, 1)
                except Exception:
                    continue
            db.session.commit()
            hlist = OptionHolding.query.join(OptionContract, OptionHolding.option_contract_id == OptionContract.id).filter(OptionHolding.portfolio_id == p.id).all()
            for j, h in enumerate(hlist):
                try:
                    cur = float(h.current_premium or h.average_buy_premium or 0)
                    if h.position_type == 'LONG':
                        h.current_premium = cur * (1.05 if j % 2 == 0 else 0.95)
                    else:
                        h.current_premium = cur * (0.95 if j % 2 == 0 else 1.05)
                    db.session.add(h)
                except Exception:
                    pass
            db.session.commit()
        try:
            click.echo(f"Options seeded. contracts={created_contracts}")
        except Exception:
            pass
        click.echo("Seed complete.")

    # Register lot sizes CLI commands
    from app.cli import lot_sizes as lot_sizes_cli
    lot_sizes_cli.init_app(app)

    # Initialize Background Scheduler
    # This ensures lot sizes are updated daily automatically
    try:
        from app.scheduler import init_scheduler
        init_scheduler(app)
    except ImportError:
        pass # apscheduler might not be installed
    except Exception as e:
        app.logger.error(f"Error initializing scheduler: {e}")

    return app
