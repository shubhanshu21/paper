#!/usr/bin/env python3
"""
Quick MySQL setup script for PaperTrading
"""
import os
import sys
import subprocess
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

def check_mysql_installed():
    """Check if MySQL is installed and accessible"""
    try:
        result = subprocess.run(['mysql', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ MySQL found: {result.stdout.strip()}")
            return True
        else:
            print("❌ MySQL not found")
            return False
    except FileNotFoundError:
        print("❌ MySQL command not found")
        return False

def create_database():
    """Create the paper_trading database"""
    try:
        import pymysql
        from urllib.parse import urlparse
        from app.constants import DATABASE_URL
        
        parsed = urlparse(DATABASE_URL)
        host = parsed.hostname
        port = parsed.port or 3306
        username = parsed.username
        password = parsed.password
        database = parsed.path.lstrip('/')
        
        # Connect without specifying database
        connection = pymysql.connect(
            host=host,
            port=port,
            user=username,
            password=password,
            charset='utf8mb4'
        )
        
        try:
            with connection.cursor() as cursor:
                # Create database
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                connection.commit()
                print(f"✅ Database '{database}' created successfully")
                
                # Show databases
                cursor.execute("SHOW DATABASES")
                databases = cursor.fetchall()
                print(f"📊 Available databases: {[db[0] for db in databases]}")
                
        finally:
            connection.close()
            
        return True
        
    except Exception as e:
        print(f"❌ Failed to create database: {e}")
        return False

def test_connection():
    """Test database connection"""
    try:
        from app.config.database import test_connection
        if test_connection():
            print("✅ Database connection test successful")
            return True
        else:
            print("❌ Database connection test failed")
            return False
    except Exception as e:
        print(f"❌ Connection test error: {e}")
        return False

def install_python_packages():
    """Install required Python packages"""
    packages = ['PyMySQL', 'mysql-connector-python', 'mysqlclient']
    
    for package in packages:
        try:
            __import__(package.replace('-', '_').lower())
            print(f"✅ {package} already installed")
        except ImportError:
            print(f"📦 Installing {package}...")
            try:
                subprocess.run([sys.executable, '-m', 'pip', 'install', package], check=True)
                print(f"✅ {package} installed successfully")
            except subprocess.CalledProcessError as e:
                print(f"❌ Failed to install {package}: {e}")
                return False
    
    return True

def main():
    """Main setup function"""
    print("🗄️  PaperTrading MySQL Setup")
    print("=" * 40)
    
    # Check MySQL installation
    print("\n1️⃣ Checking MySQL installation...")
    if not check_mysql_installed():
        print("\n❌ Please install MySQL first:")
        print("   Ubuntu/Debian: sudo apt install mysql-server")
        print("   macOS: brew install mysql")
        print("   Windows: Download from mysql.com")
        return False
    
    # Install Python packages
    print("\n2️⃣ Installing Python packages...")
    if not install_python_packages():
        print("❌ Failed to install required packages")
        return False
    
    # Create database
    print("\n3️⃣ Creating database...")
    if not create_database():
        print("❌ Failed to create database")
        return False
    
    # Test connection
    print("\n4️⃣ Testing database connection...")
    if not test_connection():
        print("❌ Database connection failed")
        return False
    
    print("\n🎉 MySQL setup completed successfully!")
    print("\nNext steps:")
    print("1. Copy .env.example to .env")
    print("2. Update database credentials in .env")
    print("3. Run: python scripts/init_database.py")
    print("4. Start the application: python run.py")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
