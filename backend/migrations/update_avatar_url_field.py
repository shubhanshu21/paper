"""
Migration script to update avatar_url field from String(255) to Text
to support base64 image storage
"""

from app.extensions import db
from app.models.user import User
import sqlalchemy as sa

def upgrade_avatar_url_field():
    """Upgrade avatar_url field from String(255) to Text"""
    
    # Check if the column exists and its current type
    inspector = sa.inspect(db.engine)
    columns = inspector.get_columns('users')
    avatar_url_col = None
    
    for col in columns:
        if col['name'] == 'avatar_url':
            avatar_url_col = col
            break
    
    if avatar_url_col and avatar_url_col['type'].upper() != 'TEXT':
        print("Updating avatar_url field from String(255) to Text...")
        
        # SQLite doesn't support ALTER COLUMN directly, so we need to recreate the table
        if 'sqlite' in str(db.engine.url).lower():
            # SQLite approach
            db.engine.execute("""
                CREATE TABLE users_new AS SELECT * FROM users
            """)
            
            db.engine.execute("""
                DROP TABLE users
            """)
            
            # Create new table structure with Text field
            User.__table__.create(db.engine)
            
            # Copy data back
            db.engine.execute("""
                INSERT INTO users 
                SELECT * FROM users_new
            """)
            
            db.engine.execute("""
                DROP TABLE users_new
            """)
            
        else:
            # PostgreSQL/MySQL approach
            db.engine.execute("""
                ALTER TABLE users ALTER COLUMN avatar_url TYPE TEXT
            """)
        
        print("✅ avatar_url field updated to TEXT")
        db.session.commit()
    else:
        print("✅ avatar_url field is already TEXT or doesn't exist")

if __name__ == "__main__":
    upgrade_avatar_url_field()
