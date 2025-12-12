# SQLAlchemy MySQL Integration Guide

This document covers the SQLAlchemy MySQL integration for the PaperTrading application.

## 🏗️ Architecture Overview

The application uses **SQLAlchemy** as the ORM with **MySQL** as the database backend, providing:

- **Object-Relational Mapping**: Python classes to database tables
- **Connection Pooling**: Efficient database connection management
- **Query Optimization**: Advanced query capabilities
- **Migration Support**: Database schema evolution
- **Performance Monitoring**: Query performance tracking

## 🔧 Configuration

### Database URL Format
```
mysql+pymysql://username:password@host:port/database
```

### SQLAlchemy Configuration
```python
# app/config/database.py
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,  # Set to True for SQL logging
    connect_args={
        "charset": "utf8mb4",
        "use_unicode": True,
        "autocommit": False,
    }
)
```

### Flask-SQLAlchemy Integration
```python
# app/extensions.py
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Engine options for MySQL
ENGINE_OPTIONS = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,
    'max_overflow': 20,
    'echo': False,
}
```

## 📊 Database Models

### Base Model Structure
```python
# app/models/base.py
from ..extensions import db

class Base(db.Model):
    __abstract__ = True
    id = db.Column(db.Integer, primary_key=True)
    
    def save(self):
        db.session.add(self)
        db.session.commit()
    
    def delete(self):
        db.session.delete(self)
        db.session.commit()
```

### User Model Example
```python
# app/models/user.py
from ..extensions import db
from .base import Base

class User(Base):
    __tablename__ = 'users'
    
    # Primary key
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # User information
    username = db.Column(db.String(80), unique=True, nullable=True, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(100), nullable=True)
    
    # Account status
    is_active = db.Column(db.Boolean, default=True, index=True)
    is_admin = db.Column(db.Boolean, default=False, index=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### MySQL-Specific Column Types
```python
# MySQL-specific column mappings
class TradingModel(Base):
    __tablename__ = 'trades'
    
    # Numeric types
    price = db.Column(db.DECIMAL(10, 2), nullable=False)  # DECIMAL for financial data
    quantity = db.Column(db.Integer, nullable=False)
    
    # Text types
    notes = db.Column(db.TEXT)  # For longer text
    description = db.Column(db.VARCHAR(500))  # Variable length string
    
    # DateTime types
    trade_date = db.Column(db.TIMESTAMP, default=datetime.utcnow)
    
    # Enum types (MySQL ENUM)
    status = db.Column(db.Enum('OPEN', 'CLOSED', 'PENDING'), default='OPEN')
    
    # JSON type (MySQL 5.7+)
    metadata = db.Column(db.JSON)
```

## 🔍 Query Operations

### Basic CRUD Operations
```python
# Create
user = User(
    username='john_doe',
    email='john@example.com',
    password_hash=hashed_password
)
user.save()

# Read
user = User.query.get(user_id)
users = User.query.filter_by(is_active=True).all()

# Update
user.email = 'newemail@example.com'
user.save()

# Delete
user.delete()
```

### Advanced Queries
```python
# Complex filtering
from sqlalchemy import and_, or_, func

# Find active users with specific criteria
users = User.query.filter(
    and_(
        User.is_active == True,
        or_(
            User.email.like('%@company.com'),
            User.username.like('%admin%')
        )
    )
).all()

# Aggregation
from sqlalchemy import func

# Count users by status
user_stats = db.session.query(
    User.is_active,
    func.count(User.id).label('count')
).group_by(User.is_active).all()

# Subqueries
from sqlalchemy.orm import aliased

# Find users with recent orders
Order = aliased(Order)
recent_users = User.query.join(Order).filter(
    Order.created_at >= datetime.utcnow() - timedelta(days=30)
).distinct().all()
```

### Performance-Optimized Queries
```python
# Eager loading to avoid N+1 queries
users = User.query.options(
    joinedload(User.orders),
    selectinload(User.positions)
).all()

# Pagination
page = request.args.get('page', 1, type=int)
per_page = 20
users = User.query.paginate(
    page=page,
    per_page=per_page,
    error_out=False
)

# Raw SQL when needed
result = db.session.execute(
    text("SELECT * FROM users WHERE is_active = :active"),
    {'active': True}
)
```

## 🔄 Database Migrations

### Migration Setup
```bash
# Initialize migration repository
flask db init

# Create migration
flask db migrate -m "Initial migration"

# Apply migration
flask db upgrade
```

### Migration Files
```python
# migrations/versions/001_initial.py
from alembic import op
import sqlalchemy as sa

def upgrade():
    # Create users table
    op.create_table('users',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('username', sa.String(80), nullable=True),
        sa.Column('email', sa.String(120), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email')
    )
    
    # Create indexes
    op.create_index('idx_users_email', 'users', ['email'])
    op.create_index('idx_users_active', 'users', ['is_active'])

def downgrade():
    op.drop_table('users')
```

## 🚀 Performance Optimization

### Connection Pooling
```python
# Optimized pool settings for MySQL
ENGINE_OPTIONS = {
    'pool_size': 20,           # Base pool size
    'max_overflow': 30,         # Additional connections under load
    'pool_recycle': 3600,       # Recycle connections every hour
    'pool_pre_ping': True,      # Validate connections before use
    'pool_timeout': 30,         # Timeout for getting connection
}
```

### Query Optimization
```python
# Use indexes effectively
class User(Base):
    email = db.Column(db.String(120), index=True)  # Single column index
    username = db.Column(db.String(80), index=True)
    
    # Composite index
    __table_args__ = (
        db.Index('idx_user_active_email', 'is_active', 'email'),
    )

# Explain queries for optimization
def explain_query(query):
    return db.session.execute(f"EXPLAIN {query}").fetchall()
```

### Caching Strategy
```python
from flask_caching import Cache

cache = Cache()

@cache.memoize(timeout=300)  # Cache for 5 minutes
def get_user_positions(user_id):
    return Position.query.filter_by(user_id=user_id).all()
```

## 🔍 Monitoring & Debugging

### Query Logging
```python
# Enable SQL logging in development
import logging

logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)
logging.getLogger('sqlalchemy.pool').setLevel(logging.DEBUG)

# Custom query logging
@event.listens_for(engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    conn.info["_query_start_time"] = time.time()

@event.listens_for(engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    start = conn.info.pop("_query_start_time", None)
    if start:
        duration = time.time() - start
        if duration > 0.5:  # Log slow queries
            logger.warning(f"Slow query ({duration:.3f}s): {statement}")
```

### Connection Pool Monitoring
```python
def get_pool_stats():
    engine = db.get_engine()
    pool = engine.pool
    
    return {
        'size': pool.size(),
        'checked_in': pool.checkedin(),
        'checked_out': pool.checkedout(),
        'overflow': pool.overflow(),
        'invalid': pool.invalid()
    }
```

## 🛠️ Advanced Features

### Database Transactions
```python
# Manual transaction control
def transfer_funds(from_user, to_user, amount):
    try:
        # Start transaction
        db.session.begin()
        
        # Update balances
        from_user.balance -= amount
        to_user.balance += amount
        
        # Create transaction record
        transaction = Transaction(
            from_user_id=from_user.id,
            to_user_id=to_user.id,
            amount=amount
        )
        db.session.add(transaction)
        
        # Commit transaction
        db.session.commit()
        
    except Exception as e:
        # Rollback on error
        db.session.rollback()
        raise e

# Context manager for transactions
@contextmanager
def transaction():
    try:
        db.session.begin()
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
```

### Database Events
```python
from sqlalchemy import event

# Before insert event
@event.listens_for(User, 'before_insert')
def before_user_insert(mapper, connection, target):
    target.created_at = datetime.utcnow()
    target.updated_at = datetime.utcnow()

# Before update event
@event.listens_for(User, 'before_update')
def before_user_update(mapper, connection, target):
    target.updated_at = datetime.utcnow()
```

### Custom SQLAlchemy Types
```python
from sqlalchemy.types import TypeDecorator, JSON
import json

class EncryptedJSON(TypeDecorator):
    impl = JSON
    
    def process_bind_param(self, value, dialect):
        if value is not None:
            # Encrypt JSON data here
            return json.dumps(value)
        return value
    
    def process_result_value(self, value, dialect):
        if value is not None:
            # Decrypt JSON data here
            return json.loads(value)
        return value
```

## 🔧 Best Practices

### Model Design
- **Use appropriate column types** (DECIMAL for financial data)
- **Add indexes** for frequently queried columns
- **Use constraints** for data integrity
- **Implement soft deletes** instead of hard deletes

### Query Optimization
- **Select only needed columns** instead of `SELECT *`
- **Use eager loading** to avoid N+1 queries
- **Paginate large result sets**
- **Use raw SQL** for complex queries when needed

### Connection Management
- **Use connection pooling** efficiently
- **Close sessions properly**
- **Monitor pool usage**
- **Handle connection timeouts**

### Error Handling
- **Use try-catch blocks** for database operations
- **Log database errors** appropriately
- **Implement retry logic** for transient failures
- **Handle deadlocks** gracefully

## 🚨 Troubleshooting

### Common Issues

#### Connection Pool Exhaustion
```python
# Symptoms: "QueuePool limit of size X overflow Y reached"
# Solutions:
# 1. Increase pool size
# 2. Optimize query performance
# 3. Add connection timeouts
# 4. Monitor connection usage
```

#### Deadlock Errors
```python
# Symptoms: "Deadlock found when trying to get lock"
# Solutions:
# 1. Keep transactions short
# 2. Access tables in consistent order
# 3. Use retry logic
# 4. Optimize queries
```

#### Slow Queries
```python
# Solutions:
# 1. Add appropriate indexes
# 2. Use EXPLAIN to analyze queries
# 3. Optimize table schemas
# 4. Consider query caching
```

### Debug Mode
```python
# Enable debug logging
import logging
logging.basicConfig()
logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)

# Profile queries
from sqlalchemy import event

@event.listens_for(engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    print(f"SQL: {statement}")
    print(f"Parameters: {parameters}")
```

## 📚 Additional Resources

- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Flask-SQLAlchemy Documentation](https://flask-sqlalchemy.palletsprojects.com/)
- [MySQL Documentation](https://dev.mysql.com/doc/)
- [Alembic Migrations](https://alembic.sqlalchemy.org/)

---

**Note**: Always backup your database before running migrations or making schema changes!
