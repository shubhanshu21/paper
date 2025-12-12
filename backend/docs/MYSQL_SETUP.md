# MySQL Database Setup Guide

This guide will help you set up MySQL for the PaperTrading application.

## 📋 Prerequisites

1. **MySQL Server** (version 8.0 or higher recommended)
2. **Python 3.8+** with required packages
3. **Administrative access** to MySQL

## 🚀 Quick Setup

### 1. Install MySQL Server

#### Ubuntu/Debian:
```bash
sudo apt update
sudo apt install mysql-server mysql-client
sudo mysql_secure_installation
```

#### macOS (using Homebrew):
```bash
brew install mysql
brew services start mysql
mysql_secure_installation
```

#### Windows:
1. Download MySQL Installer from [mysql.com](https://dev.mysql.com/downloads/installer/)
2. Install MySQL Server and MySQL Workbench
3. Run MySQL Installer and follow the setup wizard

### 2. Create Database and User

```sql
-- Connect to MySQL as root
mysql -u root -p

-- Create database
CREATE DATABASE paper_trading CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Create user (or use existing root user)
CREATE USER 'papertrading'@'localhost' IDENTIFIED BY 'your_secure_password';
GRANT ALL PRIVILEGES ON paper_trading.* TO 'papertrading'@'localhost';
FLUSH PRIVILEGES;

-- Exit MySQL
EXIT;
```

### 3. Install Python MySQL Packages

```bash
pip install PyMySQL mysql-connector-python mysqlclient
```

### 4. Configure Environment

Copy the environment template:
```bash
cp .env.example .env
```

Edit `.env` file with your MySQL credentials:
```env
DATABASE_URL=mysql+pymysql://papertrading:your_secure_password@localhost:3306/paper_trading
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=papertrading
MYSQL_PASSWORD=your_secure_password
MYSQL_DATABASE=paper_trading
```

### 5. Initialize Database

Run the database initialization script:
```bash
python scripts/init_database.py
```

## 🔧 Configuration Options

### Database URL Format
```
mysql+pymysql://username:password@host:port/database
```

### Connection Pool Settings
```env
POOL_SIZE=10
MAX_OVERFLOW=20
POOL_RECYCLE=280
```

### MySQL-Specific Settings
```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=papertrading
MYSQL_PASSWORD=your_secure_password
MYSQL_DATABASE=paper_trading
```

## 🛠️ Advanced Configuration

### Optimized MySQL Configuration

Add these settings to your `my.cnf` (Linux/macOS) or `my.ini` (Windows):

```ini
[mysqld]
# General Settings
default-storage-engine=InnoDB
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci

# Memory Settings
innodb_buffer_pool_size=1G
innodb_log_file_size=256M
innodb_log_buffer_size=16M

# Connection Settings
max_connections=100
max_connect_errors=1000
wait_timeout=28800
interactive_timeout=28800

# Query Cache
query_cache_type=1
query_cache_size=64M

# Slow Query Log
slow_query_log=1
slow_query_log_file=/var/log/mysql/slow.log
long_query_time=2

# Binary Log
log-bin=mysql-bin
binlog_format=ROW
expire_logs_days=7

[mysql]
default-character-set=utf8mb4

[client]
default-character-set=utf8mb4
```

### Database User Permissions

For production, create a dedicated user with limited permissions:

```sql
-- Create application user
CREATE USER 'papertrading_app'@'localhost' IDENTIFIED BY 'strong_password';

-- Grant specific permissions
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX ON paper_trading.* TO 'papertrading_app'@'localhost';

-- Grant execution permissions for stored procedures
GRANT EXECUTE ON paper_trading.* TO 'papertrading_app'@'localhost';

FLUSH PRIVILEGES;
```

## 🔍 Testing the Connection

### Test with Python Script
```bash
python -c "
from app.config.database import test_connection, get_database_info
if test_connection():
    print('✅ Database connection successful!')
    info = get_database_info()
    if info:
        print(f'Database: {info[\"database\"]}')
        print(f'Version: {info[\"version\"]}')
else:
    print('❌ Database connection failed!')
"
```

### Test with MySQL Command Line
```bash
mysql -u papertrading -p -e "SELECT VERSION();"
```

## 📊 Monitoring and Maintenance

### Check Database Health
```python
from app.config.database import check_database_health
health = check_database_health()
print(health)
```

### Optimize Tables
```python
from app.config.database import optimize_tables
optimize_tables()
```

### Create Backup
```python
from app.config.database import backup_database
backup_path = backup_database('backup/my_backup.sql')
print(f'Backup created: {backup_path}')
```

### Manual Backup (Command Line)
```bash
mysqldump -u papertrading -p paper_trading > backup_$(date +%Y%m%d_%H%M%S).sql
```

### Restore Backup
```bash
mysql -u papertrading -p paper_trading < backup_20231201_120000.sql
```

## 🚨 Troubleshooting

### Common Issues

#### 1. Connection Refused
```
Error: Can't connect to MySQL server
```
**Solution:**
- Check if MySQL server is running: `sudo systemctl status mysql`
- Start MySQL: `sudo systemctl start mysql`
- Check firewall settings

#### 2. Access Denied
```
Error: Access denied for user
```
**Solution:**
- Verify credentials in `.env` file
- Check if user exists: `SELECT user FROM mysql.user;`
- Reset password if needed

#### 3. Database Doesn't Exist
```
Error: Unknown database 'paper_trading'
```
**Solution:**
- Create database: `CREATE DATABASE paper_trading;`
- Run initialization script: `python scripts/init_database.py`

#### 4. Character Set Issues
```
Error: Incorrect string value
```
**Solution:**
- Ensure database uses utf8mb4: `ALTER DATABASE paper_trading CHARACTER SET utf8mb4;`
- Check table character sets

#### 5. Connection Pool Exhaustion
```
Error: Too many connections
```
**Solution:**
- Increase `max_connections` in MySQL config
- Adjust pool size in application settings
- Check for connection leaks

### Performance Tuning

#### Enable Query Cache
```sql
SET GLOBAL query_cache_type = ON;
SET GLOBAL query_cache_size = 67108864; -- 64MB
```

#### Monitor Slow Queries
```sql
SHOW VARIABLES LIKE 'slow_query_log';
SHOW VARIABLES LIKE 'long_query_time';
```

#### Check Connection Usage
```sql
SHOW STATUS LIKE 'Threads_connected';
SHOW STATUS LIKE 'Max_used_connections';
```

## 🔄 Migration from SQLite

If you're migrating from SQLite to MySQL:

1. **Export SQLite Data**
   ```bash
   sqlite3 paper_trading.db .dump > sqlite_dump.sql
   ```

2. **Convert Schema (manual process)**
   - Adapt SQLite schema to MySQL syntax
   - Update auto-increment fields
   - Convert data types if needed

3. **Import to MySQL**
   ```bash
   mysql -u papertrading -p paper_trading < mysql_schema.sql
   ```

## 📚 Additional Resources

- [MySQL Documentation](https://dev.mysql.com/doc/)
- [SQLAlchemy MySQL Documentation](https://docs.sqlalchemy.org/en/14/dialects/mysql.html)
- [PyMySQL Documentation](https://pymysql.readthedocs.io/)

## 🔐 Security Best Practices

1. **Use strong passwords** for database users
2. **Limit user permissions** to only what's needed
3. **Enable SSL** for database connections in production
4. **Regular backups** with automated scheduling
5. **Monitor access logs** for suspicious activity
6. **Keep MySQL updated** with latest security patches

## 📞 Support

If you encounter issues:

1. Check the MySQL error logs: `/var/log/mysql/error.log`
2. Review application logs in the `logs/` directory
3. Test connection with simple MySQL client
4. Verify all configuration values in `.env`

---

**Note**: Always backup your database before making significant changes!
