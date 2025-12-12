"""
Background scheduler to run periodic tasks like updating market config.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from app.services.market_config_updater import fetch_and_update_lot_sizes
import logging
import atexit

logger = logging.getLogger(__name__)

def update_lot_sizes_job():
    """Job to update lot sizes"""
    logger.info("Running scheduled job: update_lot_sizes")
    with scheduler.app.app_context():
        fetch_and_update_lot_sizes()

scheduler = None

def init_scheduler(app):
    global scheduler
    
    # Run only in main process to avoid duplicate jobs in debug mode/reloader
    if not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        try:
            scheduler = BackgroundScheduler()
            scheduler.app = app
            
            # Schedule job to run daily at 00:00 (Midnight)
            # Accessing official NSE data
            scheduler.add_job(
                func=update_lot_sizes_job,
                trigger="cron",
                hour=8,  # Run at 8 AM daily before market open
                minute=30,
                id='update_lot_sizes_job',
                name='Update NSE Lot Sizes',
                replace_existing=True
            )
            
            # Also run once on startup?
            # scheduler.add_job(func=update_lot_sizes_job, trigger='date', run_date=datetime.now() + timedelta(seconds=10))
            
            scheduler.start()
            logger.info("Background scheduler started")
            logger.info("📅 Scheduled Job: 'Update NSE Lot Sizes' at 08:30 AM Daily")
            
            # Catch-up logic: Run now if we haven't updated today
            # Useful if app was restarted during market hours
            try:
                should_run_now = True
                config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'market_config.json')
                
                if os.path.exists(config_path):
                    with open(config_path, 'r') as f:
                        data = json.load(f)
                        last_updated = data.get('metadata', {}).get('last_updated')
                        today = datetime.now().strftime("%Y-%m-%d")
                        
                        if last_updated == today:
                            should_run_now = False
                            logger.info(f"✅ Market config already updated today ({today}). Skipping startup update.")
                
                if should_run_now:
                    logger.info("⚠️ Market config outdated or missing for today. Running immediate update...")
                    # Run in a separate thread to not block startup
                    scheduler.add_job(
                        func=update_lot_sizes_job,
                        trigger='date',
                        run_date=datetime.now() + timedelta(seconds=5), # Wait 5s for app to fully boot
                        id='startup_update_job',
                        name='Startup Config Update'
                    )
            except Exception as e:
                logger.error(f"Error in startup catch-up check: {e}")
            
            # Shut down the scheduler when exiting the app
            atexit.register(lambda: scheduler.shutdown())
            
        except Exception as e:
            logger.error(f"Failed to start scheduler: {e}")

import os
import json
from datetime import datetime, timedelta
