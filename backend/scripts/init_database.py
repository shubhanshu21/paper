#!/usr/bin/env python3
"""
Database initialization script for MySQL
"""
import os
import sys
from pathlib import Path

# Add the parent directory to the path so we can import app modules
sys.path.append(str(Path(__file__).parent.parent))

from app.config.database import init_database, test_connection, get_database_info
from app.utils.logger import get_logger

logger = get_logger('database_init')

def main():
    """
    Initialize the MySQL database
    """
    print("🚀 Initializing PaperTrading Database...")
    print("=" * 50)
    
    try:
        # Test database connection
        print("📡 Testing database connection...")
        if not test_connection():
            print("❌ Database connection failed!")
            print("Please check your MySQL configuration and ensure:")
            print("1. MySQL server is running")
            print("2. Database 'paper_trading' exists")
            print("3. User credentials are correct")
            print("4. User has proper permissions")
            return False
        
        print("✅ Database connection successful!")
        
        # Get database info
        info = get_database_info()
        if info:
            print(f"📊 Database Info:")
            print(f"   - Version: {info.get('version', 'Unknown')}")
            print(f"   - Database: {info.get('database', 'Unknown')}")
            print(f"   - Tables: {info.get('table_count', 0)}")
            print(f"   - Pool Size: {info.get('pool_size', 'Unknown')}")
        
        # Initialize database
        print("🏗️  Creating database tables...")
        init_database()
        
        print("✅ Database initialization completed successfully!")
        print("=" * 50)
        print("🎉 PaperTrading database is ready to use!")
        
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        logger.error(f"Database initialization failed: {e}")
        return False

def create_database_if_not_exists():
    """
    Create the database if it doesn't exist
    """
    try:
        import pymysql
        
        # Parse database URL to get connection details
        from urllib.parse import urlparse
        from app.constants import DATABASE_URL
        
        parsed = urlparse(DATABASE_URL)
        host = parsed.hostname
        port = parsed.port or 3306
        username = parsed.username
        password = parsed.password
        database = parsed.path.lstrip('/')
        
        # Connect to MySQL server (without specifying database)
        connection = pymysql.connect(
            host=host,
            port=port,
            user=username,
            password=password,
            charset='utf8mb4'
        )
        
        try:
            with connection.cursor() as cursor:
                # Create database if it doesn't exist
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                connection.commit()
                print(f"✅ Database '{database}' created or already exists")
                
                # Grant privileges
                cursor.execute(f"GRANT ALL PRIVILEGES ON `{database}`.* TO '{username}'@'%'")
                cursor.execute(f"GRANT ALL PRIVILEGES ON `{database}`.* TO '{username}'@'localhost'")
                connection.commit()
                print(f"✅ Privileges granted for user '{username}'")
                
        finally:
            connection.close()
            
        return True
        
    except Exception as e:
        print(f"❌ Failed to create database: {e}")
        return False

def check_mysql_requirements():
    """
    Check if MySQL requirements are met
    """
    print("🔍 Checking MySQL requirements...")
    
    try:
        import pymysql
        print("✅ PyMySQL is installed")
    except ImportError:
        print("❌ PyMySQL is not installed. Run: pip install PyMySQL")
        return False
    
    try:
        import mysql.connector
        print("✅ mysql-connector-python is installed")
    except ImportError:
        print("❌ mysql-connector-python is not installed. Run: pip install mysql-connector-python")
        return False
    
    return True

if __name__ == "__main__":
    print("🗄️  PaperTrading Database Initialization")
    print("=" * 50)
    
    # Check requirements
    if not check_mysql_requirements():
        print("\n❌ Please install required MySQL packages:")
        print("pip install PyMySQL mysql-connector-python mysqlclient")
        sys.exit(1)
    
    # Create database if needed
    print("\n📦 Creating database if not exists...")
    if not create_database_if_not_exists():
        print("❌ Failed to create database")
        sys.exit(1)
    
    # Initialize database
    print("\n🚀 Initializing database...")
    success = main()
    
    if success:
        print("\n🎉 Database setup completed successfully!")
        print("\nNext steps:")
        print("1. Start the backend server: python run.py")
        print("2. Run migrations if needed: python manage.py db upgrade")
        print("3. Create admin user if needed")
    else:
        print("\n❌ Database setup failed!")
        sys.exit(1)
