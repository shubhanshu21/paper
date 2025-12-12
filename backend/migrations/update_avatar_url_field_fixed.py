"""
Migration script to update avatar_url field from String(255) to Text
to support base64 image storage
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app import create_app
from app.extensions import db
from app.models.user import User
import sqlalchemy as sa

def upgrade_avatar_url_field():
    """Upgrade avatar_url field from String(255) to Text"""
    
    app = create_app()
    
    with app.app_context():
        # Check current column type
        inspector = sa.inspect(db.engine)
        columns = inspector.get_columns('users')
        
        for col in columns:
            if col['name'] == 'avatar_url':
                print('Current avatar_url type:', col['type'])
                break
        
        # For SQLite, we need to recreate the table
        if 'sqlite' in str(db.engine.url).lower():
            print('Updating avatar_url field for SQLite...')
            
            try:
                # Create new table with updated structure
                db.engine.execute('ALTER TABLE users RENAME TO users_old')
                
                # Create new table with updated avatar_url field
                User.__table__.create(db.engine)
                
                # Copy data from old table
                db.engine.execute('INSERT INTO users SELECT * FROM users_old')
                
                # Drop old table
                db.engine.execute('DROP TABLE users_old')
                
                print('✅ avatar_url field updated to TEXT')
                db.session.commit()
                
            except Exception as e:
                print(f'Error during migration: {e}')
                db.session.rollback()
        else:
            print('Database is not SQLite - manual migration required')

if __name__ == "__main__":
    upgrade_avatar_url_field()
