from celery_worker import celery
from flask import current_app
from app.utils.backup import backup_database

@celery.task
def daily_backup_task():
    with current_app.app_context():
        try:
            backup_file = backup_database()
            current_app.logger.info(f"Daily database backup completed: {backup_file}")
        except Exception as e:
            current_app.logger.error(f"Daily database backup failed: {e}")
