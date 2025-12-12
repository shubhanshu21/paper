from app import create_app, db
from sqlalchemy import text

app = create_app()
with app.app_context():
    conn = db.engine.connect()
    
    try:
        conn.execute(text('ALTER TABLE positions ADD COLUMN contract_symbol VARCHAR(100)'))
        conn.commit()
        print('✅ Added contract_symbol to positions')
    except Exception as e:
        print(f'Positions: {e}')
    
    try:
        conn.execute(text('ALTER TABLE orders ADD COLUMN contract_symbol VARCHAR(100)'))
        conn.commit()
        print('✅ Added contract_symbol to orders')
    except Exception as e:
        print(f'Orders: {e}')
    
    conn.close()
    print('\n✅ Migration complete!')
