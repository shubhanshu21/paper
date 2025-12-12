"""
Flask CLI command to manage lot sizes
Usage: flask lot-sizes check
       flask lot-sizes populate
"""

import click
from flask.cli import with_appcontext
from app.extensions import db
from app.models.stock_master import StockMaster

import os
import json

# Load NSE Lot Sizes from config
try:
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'config', 'market_config.json')
    with open(config_path, 'r') as f:
        config = json.load(f)
        INDICES_LOT_SIZES = config.get('lot_sizes', {})
except Exception as e:
    print(f"Warning: Could not load market config: {e}")
    # Fallback
    INDICES_LOT_SIZES = {
        'NIFTY': 75,
        'BANKNIFTY': 15,
        'FINNIFTY': 40
    }

STOCK_LOT_SIZES = {
    'RELIANCE': 250,
    'TCS': 150,
    'HDFCBANK': 550,
    'INFY': 300,
    'ICICIBANK': 1375,
    'BHARTIARTL': 1800,
    'ITC': 1600,
    'KOTAKBANK': 400,
    'LT': 400,
    'AXISBANK': 1200,
    'SBIN': 1500,
    'MARUTI': 100,
    'ASIANPAINT': 150,
}

@click.group()
def lot_sizes():
    """Manage lot sizes in stock_master table"""
    pass

@lot_sizes.command()
@with_appcontext
def check():
    """Check current lot sizes in database"""
    click.echo("\n" + "="*60)
    click.echo("  STOCK_MASTER TABLE - LOT SIZE CHECK")
    click.echo("="*60)
    
    # Check indices
    click.echo("\n📊 INDICES:")
    for symbol in INDICES_LOT_SIZES.keys():
        stock = StockMaster.query.filter_by(symbol=symbol).first()
        if stock:
            expected = INDICES_LOT_SIZES[symbol]
            match = "✓" if stock.lot_size == expected else "✗"
            click.echo(f"  {match} {symbol:15} -> DB: {stock.lot_size:4} | Expected: {expected}")
        else:
            click.echo(f"  ✗ {symbol:15} -> NOT FOUND IN DB")
    
    # Check stocks
    click.echo("\n📈 TOP F&O STOCKS:")
    for symbol in list(STOCK_LOT_SIZES.keys())[:8]:
        stock = StockMaster.query.filter_by(symbol=symbol).first()
        if stock:
            expected = STOCK_LOT_SIZES[symbol]
            match = "✓" if stock.lot_size == expected else "✗"
            click.echo(f"  {match} {symbol:15} -> DB: {stock.lot_size:4} | Expected: {expected}")
        else:
            click.echo(f"  ✗ {symbol:15} -> NOT FOUND IN DB")
    
    # Summary
    total = StockMaster.query.count()
    with_lot = StockMaster.query.filter(StockMaster.lot_size.isnot(None), StockMaster.lot_size > 0).count()
    
    click.echo(f"\n📊 SUMMARY:")
    click.echo(f"  Total entries: {total}")
    click.echo(f"  With lot_size > 0: {with_lot}")
    click.echo(f"  Missing lot_size: {total - with_lot}")
    click.echo("="*60 + "\n")

@lot_sizes.command()
@with_appcontext
def populate():
    """Populate lot sizes in database"""
    click.echo("\n" + "="*60)
    click.echo("  POPULATING LOT SIZES")
    click.echo("="*60)
    
    indices_updated = 0
    stocks_updated = 0
    
    # Update Indices
    click.echo("\n📊 Updating Indices...")
    for symbol, lot_size in INDICES_LOT_SIZES.items():
        stock = StockMaster.query.filter_by(symbol=symbol).first()
        if stock:
            stock.lot_size = lot_size
            click.echo(f"  ✓ Updated {symbol}: lot_size = {lot_size}")
        else:
            stock = StockMaster(
                symbol=symbol,
                company_name=f"{symbol} Index",
                exchange='NSE',
                exchange_segment='IDX_I',
                instrument_type='INDEX',
                lot_size=lot_size,
                is_active=True
            )
            db.session.add(stock)
            click.echo(f"  + Created {symbol}: lot_size = {lot_size}")
        indices_updated += 1
    
    # Update Stocks
    click.echo("\n📈 Updating F&O Stocks...")
    for symbol, lot_size in STOCK_LOT_SIZES.items():
        stock = StockMaster.query.filter_by(symbol=symbol).first()
        if stock:
            stock.lot_size = lot_size
            click.echo(f"  ✓ Updated {symbol}: lot_size = {lot_size}")
        else:
            stock = StockMaster(
                symbol=symbol,
                company_name=symbol,
                exchange='NSE',
                exchange_segment='NSE_EQ',
                instrument_type='EQUITY',
                lot_size=lot_size,
                is_active=True
            )
            db.session.add(stock)
            click.echo(f"  + Created {symbol}: lot_size = {lot_size}")
        stocks_updated += 1
    
    db.session.commit()
    
    click.echo(f"\n✅ SUCCESS!")
    click.echo(f"  Indices: {indices_updated}")
    click.echo(f"  Stocks: {stocks_updated}")
    click.echo("="*60 + "\n")

@lot_sizes.command('update')
@with_appcontext
def update_lot_sizes_command():
    """Fetch latest lot sizes from NSE and update config."""
    click.echo("Fetching latest lot sizes from NSE...")
    from app.services.market_config_updater import fetch_and_update_lot_sizes
    
    success, msg = fetch_and_update_lot_sizes()
    if success:
        click.echo(click.style(f"✅ {msg}", fg='green'))
    else:
        click.echo(click.style(f"❌ {msg}", fg='red'))

def init_app(app):
    """Register CLI commands with Flask app"""
    app.cli.add_command(lot_sizes)
