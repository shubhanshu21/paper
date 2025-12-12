import os
import subprocess
import datetime
import gzip
from flask import current_app

def backup_database():
    """
    Performs a database backup using mysqldump, compresses it with gzip,
    and saves it to the backups/ folder with a timestamp.
    """
    app = current_app
    db_uri = app.config.get('SQLALCHEMY_DATABASE_URI')

    if not db_uri:
        raise ValueError("SQLALCHEMY_DATABASE_URI is not configured.")

    # Parse the database URI to extract credentials
    # Assuming a format like: mysql+pymysql://user:password@host:port/dbname
    try:
        # This is a simplified parsing. A more robust solution might use a proper URL parser.
        parts = db_uri.split('://')[1].split('@')
        credentials = parts[0].split(':')
        host_port_db = parts[1].split('/')
        host_port = host_port_db[0].split(':')

        user = credentials[0]
        password = credentials[1] if len(credentials) > 1 else ''
        host = host_port[0]
        port = host_port[1] if len(host_port) > 1 else '3306' # Default MySQL port
        db_name = host_port_db[1]

    except IndexError:
        raise ValueError("Invalid SQLALCHEMY_DATABASE_URI format.")

    backup_dir = os.path.join(app.root_path, 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    sql_filename = f"papertrading_backup_{timestamp}.sql"
    gz_filename = f"{sql_filename}.gz"
    sql_filepath = os.path.join(backup_dir, sql_filename)
    gz_filepath = os.path.join(backup_dir, gz_filename)

    # Construct mysqldump command
    mysqldump_cmd = [
        'mysqldump',
        f'--host={host}',
        f'--port={port}',
        f'--user={user}',
        f'--password={password}',
        db_name
    ]

    try:
        # Execute mysqldump
        with open(sql_filepath, 'wb') as f:
            subprocess.run(mysqldump_cmd, stdout=f, check=True)

        # Compress the SQL dump
        with open(sql_filepath, 'rb') as f_in:
            with gzip.open(gz_filepath, 'wb') as f_out:
                f_out.writelines(f_in)

        # Remove the uncompressed SQL file
        os.remove(sql_filepath)

        return gz_filepath
    except subprocess.CalledProcessError as e:
        app.logger.error(f"mysqldump failed: {e}")
        raise
    except Exception as e:
        app.logger.error(f"Database backup failed: {e}")
        raise

def restore_database(backup_file_path):
    """
    Restores the database from a gzipped SQL backup file.
    """
    app = current_app
    db_uri = app.config.get('SQLALCHEMY_DATABASE_URI')

    if not db_uri:
        raise ValueError("SQLALCHEMY_DATABASE_URI is not configured.")

    # Parse the database URI to extract credentials
    try:
        parts = db_uri.split('://')[1].split('@')
        credentials = parts[0].split(':')
        host_port_db = parts[1].split('/')
        host_port = host_port_db[0].split(':')

        user = credentials[0]
        password = credentials[1] if len(credentials) > 1 else ''
        host = host_port[0]
        port = host_port[1] if len(host_port) > 1 else '3306'  # Default MySQL port
        db_name = host_port_db[1]

    except IndexError:
        raise ValueError("Invalid SQLALCHEMY_DATABASE_URI format.")

    if not os.path.exists(backup_file_path):
        raise FileNotFoundError(f"Backup file not found: {backup_file_path}")

    # Decompress the backup file
    decompressed_sql_path = backup_file_path.replace('.gz', '')
    try:
        with gzip.open(backup_file_path, 'rb') as f_in:
            with open(decompressed_sql_path, 'wb') as f_out:
                f_out.writelines(f_in)
    except Exception as e:
        raise IOError(f"Failed to decompress backup file: {e}")

    try:
        # Drop and recreate the database
        # Connect to MySQL without specifying a database to drop the existing one
        mysql_cmd_drop_create = [
            'mysql',
            f'--host={host}',
            f'--port={port}',
            f'--user={user}',
            f'--password={password}',
            '-e', f'DROP DATABASE IF EXISTS {db_name}; CREATE DATABASE {db_name};'
        ]
        subprocess.run(mysql_cmd_drop_create, check=True)
        app.logger.info(f"Database {db_name} dropped and recreated.")

        # Import the SQL file
        mysql_cmd_import = [
            'mysql',
            f'--host={host}',
            f'--port={port}',
            f'--user={user}',
            f'--password={password}',
            db_name
        ]
        with open(decompressed_sql_path, 'rb') as f:
            subprocess.run(mysql_cmd_import, stdin=f, check=True)
        app.logger.info(f"Database {db_name} restored from {backup_file_path}.")

        # Run migrations (if applicable)
        # This assumes Flask-Migrate is set up and 'flask db upgrade' is the command
        # You might need to adjust this based on your migration setup
        try:
            # Ensure the app context is available for Flask-Migrate commands
            with app.app_context():
                # This is a placeholder. Actual migration command might vary.
                # For example, if using Flask-Migrate, you'd run 'flask db upgrade'
                # This would typically be run via a Flask CLI command, not directly here.
                # For now, we'll just log that migrations should be run.
                app.logger.warning("Remember to run database migrations if necessary (e.g., 'flask db upgrade').")
        except Exception as e:
            app.logger.warning(f"Could not run migrations automatically: {e}")

        return True
    except subprocess.CalledProcessError as e:
        app.logger.error(f"Database restore failed: {e}")
        raise
    except Exception as e:
        app.logger.error(f"An error occurred during database restore: {e}")
        raise
    finally:
        # Clean up the decompressed SQL file
        if os.path.exists(decompressed_sql_path):
            os.remove(decompressed_sql_path)
