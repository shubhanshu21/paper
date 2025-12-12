"""
MySQL migration script to update avatar_url field from VARCHAR(255) to TEXT
to support base64 image storage
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app import create_app
from app.extensions import db
import sqlalchemy as sa
from sqlalchemy import text

def upgrade_avatar_url_field_mysql():
    """Upgrade avatar_url field from VARCHAR(255) to TEXT for MySQL"""
    
    app = create_app()
    
    with app.app_context():
        print('Updating avatar_url field for MySQL...')
        
        try:
            # MySQL approach: ALTER TABLE to change column type
            result = db.session.execute(text('ALTER TABLE users MODIFY COLUMN avatar_url TEXT'))
            
            print('✅ avatar_url field updated to TEXT')
            db.session.commit()
            
            # Verify the change
            inspector = sa.inspect(db.engine)
            columns = inspector.get_columns('users')
            
            for col in columns:
                if col['name'] == 'avatar_url':
                    print('Updated avatar_url type:', col['type'])
                    break
                    
        except Exception as e:
            print(f'Error during migration: {e}')
            db.session.rollback()

if __name__ == "__main__":
    upgrade_avatar_url_field_mysql()
