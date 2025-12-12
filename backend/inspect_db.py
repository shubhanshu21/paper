import sys
import os
from datetime import datetime

# Setup path
sys.path.append(os.getcwd())

from app import create_app, db
from app.models import Order
from sqlalchemy import desc

app = create_app()

with app.app_context():
    with open("db_result.txt", "w", encoding="utf-8") as f:
        f.write("\n--- NON-INVASIVE DB INSPECTION ---\n")
        
        # Fetch last 5 orders
        orders = Order.query.order_by(desc(Order.placed_at)).limit(5).all()
        
        f.write(f"Found {len(orders)} recent orders.\n\n")
        
        f.write(f"{'ID':<5} | {'SYMBOL':<10} | {'EXPIRY':<12} | {'STRIKE':<10} | {'TYPE':<5} | {'CREATED'}\n")
        f.write("-" * 75 + "\n")
        
        for o in orders:
            expiry = str(o.expiry_date) if o.expiry_date else "NULL"
            strike = str(o.strike_price) if o.strike_price else "NULL"
            otype = str(o.option_type) if o.option_type else "NULL"
            
            f.write(f"{o.id:<5} | {o.symbol:<10} | {expiry:<12} | {strike:<10} | {otype:<5} | {o.placed_at}\n")

        f.write("\n----------------------------------\n")
        
        # Check if ANY order has expiry data (to verify if table supports it)
        has_options = Order.query.filter(Order.expiry_date != None).count()
        f.write(f"Total Orders with Expiry Date in DB: {has_options}\n")

        f.write("--- INSPECTION COMPLETE ---\n")
