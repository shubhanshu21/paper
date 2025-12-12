"""Celery configuration and task scheduler."""
import os
from celery import Celery
from celery.schedules import crontab
from dotenv import load_dotenv, find_dotenv

# Load environment variables
try:
    env_file = find_dotenv()
    if env_file:
        load_dotenv(env_file)
    else:
        load_dotenv()
except Exception:
    pass

from app import create_app

def make_celery(app):
    """Initialize Celery with Flask app context."""
    celery = Celery(
        app.import_name,
        broker=app.config.get('CELERY_BROKER_URL'),
        backend=app.config.get('CELERY_RESULT_BACKEND')
    )
    celery.conf.update(app.config)

    class ContextTask(celery.Task):
        """Make Celery tasks run within Flask app context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery

flask_app = create_app(os.getenv('FLASK_ENV', 'development'))
try:
    celery = make_celery(flask_app)
except Exception as e:
    print(f"Warning: Celery initialization failed: {e}")
    print("Continuing without Celery - some background tasks will not work")
    celery = None

# Celery Beat Schedule - Periodic tasks
if celery:
    celery.conf.beat_schedule = {
    # Market Data Updates (high frequency)
    'update-market-prices-every-5s': {
        'task': 'app.tasks.market_tasks.update_market_prices',
        'schedule': 5.0,
    },
    'update-positions-pnl-every-5s': {
        'task': 'app.tasks.market_tasks.update_positions_live_pnl',
        'schedule': 5.0,
        'options': {'expires': 10},
    },
    'check-limit-orders-every-10s': {
        'task': 'app.tasks.market_tasks.check_limit_orders',
        'schedule': 10.0,
    },
    'check-price-alerts-every-60s': {
        'task': 'app.tasks.market_tasks.check_price_alerts',
        'schedule': 60.0,
    },
    
    # Daily Market Operations
    'create-daily-snapshots-315pm': {
        'task': 'app.tasks.market_tasks.create_daily_snapshots',
        'schedule': crontab(hour=15, minute=45),  # 3:45 PM IST
    },
    'expire-day-orders-330pm': {
        'task': 'app.tasks.market_tasks.expire_day_orders',
        'schedule': crontab(hour=15, minute=30),  # 3:30 PM IST
    },
    'fetch-historical-data-4pm': {
        'task': 'app.tasks.market_tasks.fetch_historical_data',
        'schedule': crontab(hour=16, minute=0),   # 4:00 PM IST
    },
    'update-stock-master-830am': {
        'task': 'app.tasks.market_tasks.update_stock_master',
        'schedule': crontab(hour=8, minute=30),   # 8:30 AM IST
    },
    'send-intraday-warning-3pm': {
        'task': 'app.tasks.market_tasks.send_intraday_square_off_warning',
        'schedule': crontab(hour=15, minute=0),   # 3:00 PM IST
    },
    'auto-square-off-intraday-320pm': {
        'task': 'app.tasks.market_tasks.auto_square_off_intraday_positions',
        'schedule': crontab(hour=15, minute=20),  # 3:20 PM IST
    },
    
    # Weekly & Periodic Maintenance
    'cleanup-old-data-weekly': {
        'task': 'app.tasks.market_tasks.cleanup_old_data',
        'schedule': crontab(day_of_week=0),  # Sunday
    },
    'daily-database-backup-2am': {
        'task': 'app.tasks.backup_tasks.daily_backup_task',
        'schedule': crontab(hour=2, minute=0),  # 2:00 AM daily
    },
    
    # Options Trading
    'update-option-greeks-every-10m': {
        'task': 'app.tasks.market_tasks.update_option_contract_greeks',
        'schedule': 600.0,  # Every 10 minutes
    },
    'send-expiry-reminders-thu-9am': {
        'task': 'app.tasks.option_tasks.send_expiry_reminders',
        'schedule': crontab(day_of_week='thu', hour=9, minute=0),
    },
    'handle-options-expiry-thu-330pm': {
        'task': 'app.tasks.option_tasks.handle_options_expiry',
        'schedule': crontab(day_of_week='thu', hour=15, minute=30),
    },
    'refresh-option-data-915am': {
        'task': 'app.tasks.option_tasks.refresh_option_data_daily',
        'schedule': crontab(hour=9, minute=15),
    },
    }

    # Set timezone for all scheduled tasks
    celery.conf.timezone = 'Asia/Kolkata'

# Optional task routing for better performance
# celery.conf.task_routes = {
#     'app.tasks.backup_tasks.*': {'queue': 'backups'},
#     'app.tasks.option_tasks.*': {'queue': 'options'},
#     'app.tasks.market_tasks.*': {'queue': 'market'},
# }
