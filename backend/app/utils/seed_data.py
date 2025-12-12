import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash
from app import db
from app.models import StockMaster, User, Portfolio, Holding # Assuming Holding is the model for portfolio items

@click.command('seed-db')
@with_appcontext
def seed_db_command():
    """Seed the database with initial data."""
    seed_stock_master()
    seed_users()
    seed_portfolio()
    click.echo('Database seeded!')

def seed_stock_master():
    click.echo('Seeding StockMaster...')
    StockMaster.query.delete()
    db.session.commit()

    nifty_50_stocks = [
        {"symbol": "RELIANCE", "company_name": "Reliance Industries Ltd.", "sector": "Energy", "isin": "INE002A01018", "exchange": "NSE"},
        {"symbol": "TCS", "company_name": "Tata Consultancy Services Ltd.", "sector": "IT", "isin": "INE467B01029", "exchange": "NSE"},
        {"symbol": "HDFCBANK", "company_name": "HDFC Bank Ltd.", "sector": "Banking", "isin": "INE040A01034", "exchange": "NSE"},
        {"symbol": "INFY", "company_name": "Infosys Ltd.", "sector": "IT", "isin": "INE009A01021", "exchange": "NSE"},
        {"symbol": "ICICIBANK", "company_name": "ICICI Bank Ltd.", "sector": "Banking", "isin": "INE090A01021", "exchange": "NSE"},
        {"symbol": "HINDUNILVR", "company_name": "Hindustan Unilever Ltd.", "sector": "FMCG", "isin": "INE030A01027", "exchange": "NSE"},
        {"symbol": "ITC", "company_name": "ITC Ltd.", "sector": "FMCG", "isin": "INE154A01025", "exchange": "NSE"},
        {"symbol": "SBIN", "company_name": "State Bank of India", "sector": "Banking", "isin": "INE062A01020", "exchange": "NSE"},
        {"symbol": "BHARTIARTL", "company_name": "Bharti Airtel Ltd.", "sector": "Telecommunication", "isin": "INE397D01024", "exchange": "NSE"},
        {"symbol": "KOTAKBANK", "company_name": "Kotak Mahindra Bank Ltd.", "sector": "Banking", "isin": "INE237A01028", "exchange": "NSE"},
        {"symbol": "LT", "company_name": "Larsen & Toubro Ltd.", "sector": "Construction", "isin": "INE018A01030", "exchange": "NSE"},
        {"symbol": "AXISBANK", "company_name": "Axis Bank Ltd.", "sector": "Banking", "isin": "INE238A01034", "exchange": "NSE"},
        {"symbol": "ASIANPAINT", "company_name": "Asian Paints Ltd.", "sector": "Chemicals", "isin": "INE021A01026", "exchange": "NSE"},
        {"symbol": "MARUTI", "company_name": "Maruti Suzuki India Ltd.", "sector": "Auto", "isin": "INE585B01010", "exchange": "NSE"},
        {"symbol": "HCLTECH", "company_name": "HCL Technologies Ltd.", "sector": "IT", "isin": "INE860A01027", "exchange": "NSE"},
        {"symbol": "WIPRO", "company_name": "Wipro Ltd.", "sector": "IT", "isin": "INE075A01022", "exchange": "NSE"},
        {"symbol": "BAJFINANCE", "company_name": "Bajaj Finance Ltd.", "sector": "Financial Services", "isin": "INE296A01024", "exchange": "NSE"},
        {"symbol": "NESTLEIND", "company_name": "Nestle India Ltd.", "sector": "FMCG", "isin": "INE239A01016", "exchange": "NSE"},
        {"symbol": "TITAN", "company_name": "Titan Company Ltd.", "sector": "Consumer Discretionary", "isin": "INE280A01028", "exchange": "NSE"},
        {"symbol": "ULTRACEMCO", "company_name": "UltraTech Cement Ltd.", "sector": "Cement", "isin": "INE481G01011", "exchange": "NSE"},
        {"symbol": "M&M", "company_name": "Mahindra & Mahindra Ltd.", "sector": "Auto", "isin": "INE101A01026", "exchange": "NSE"},
        {"symbol": "NTPC", "company_name": "NTPC Ltd.", "sector": "Power", "isin": "INE733E01010", "exchange": "NSE"},
        {"symbol": "TATAMOTORS", "company_name": "Tata Motors Ltd.", "sector": "Auto", "isin": "INE155A01022", "exchange": "NSE"},
        {"symbol": "POWERGRID", "company_name": "Power Grid Corporation of India Ltd.", "sector": "Power", "isin": "INE752E01010", "exchange": "NSE"},
        {"symbol": "TATASTEEL", "company_name": "Tata Steel Ltd.", "sector": "Metals", "isin": "INE081A01012", "exchange": "NSE"},
        {"symbol": "GRASIM", "company_name": "Grasim Industries Ltd.", "sector": "Diversified", "isin": "INE047A01021", "exchange": "NSE"},
        {"symbol": "ADANIENT", "company_name": "Adani Enterprises Ltd.", "sector": "Diversified", "isin": "INE423A01024", "exchange": "NSE"},
        {"symbol": "ADANIPORTS", "company_name": "Adani Ports and Special Economic Zone Ltd.", "sector": "Services", "isin": "INE742F01042", "exchange": "NSE"},
        {"symbol": "APOLLOHOSP", "company_name": "Apollo Hospitals Enterprise Ltd.", "sector": "Healthcare", "isin": "INE437A01024", "exchange": "NSE"},
        {"symbol": "TECHM", "company_name": "Tech Mahindra Ltd.", "sector": "IT", "isin": "INE669C01036", "exchange": "NSE"},
        {"symbol": "INDUSINDBK", "company_name": "IndusInd Bank Ltd.", "sector": "Banking", "isin": "INE095A01012", "exchange": "NSE"},
        {"symbol": "HINDALCO", "company_name": "Hindalco Industries Ltd.", "sector": "Metals", "isin": "INE038A01020", "exchange": "NSE"},
        {"symbol": "SUNPHARMA", "company_name": "Sun Pharmaceutical Industries Ltd.", "sector": "Pharma", "isin": "INE044A01036", "exchange": "NSE"},
        {"symbol": "ONGC", "company_name": "Oil and Natural Gas Corporation Ltd.", "sector": "Energy", "isin": "INE213A01029", "exchange": "NSE"},
        {"symbol": "BPCL", "company_name": "Bharat Petroleum Corporation Ltd.", "sector": "Energy", "isin": "INE118A01012", "exchange": "NSE"},
        {"symbol": "JSWSTEEL", "company_name": "JSW Steel Ltd.", "sector": "Metals", "isin": "INE019A01038", "exchange": "NSE"},
        {"symbol": "DIVISLAB", "company_name": "Divi's Laboratories Ltd.", "sector": "Pharma", "isin": "INE361B01017", "exchange": "NSE"},
        {"symbol": "SHREECEM", "company_name": "Shree Cement Ltd.", "sector": "Cement", "isin": "INE070A01015", "exchange": "NSE"},
        {"symbol": "DRREDDY", "company_name": "Dr. Reddy's Laboratories Ltd.", "sector": "Pharma", "isin": "INE089A01023", "exchange": "NSE"},
        {"symbol": "UPL", "company_name": "UPL Ltd.", "sector": "Chemicals", "isin": "INE628A01036", "exchange": "NSE"},
        {"symbol": "EICHERMOT", "company_name": "Eicher Motors Ltd.", "sector": "Auto", "isin": "INE066A01029", "exchange": "NSE"},
        {"symbol": "HEROMOTOCO", "company_name": "Hero MotoCorp Ltd.", "sector": "Auto", "isin": "INE194A01019", "exchange": "NSE"},
        {"symbol": "CIPLA", "company_name": "Cipla Ltd.", "sector": "Pharma", "isin": "INE059A01026", "exchange": "NSE"},
        {"symbol": "SBILIFE", "company_name": "SBI Life Insurance Company Ltd.", "sector": "Financial Services", "isin": "INE123W01016", "exchange": "NSE"},
        {"symbol": "BAJAJFINSV", "company_name": "Bajaj Finserv Ltd.", "sector": "Financial Services", "isin": "INE918I01018", "exchange": "NSE"},
        {"symbol": "BRITANNIA", "company_name": "Britannia Industries Ltd.", "sector": "FMCG", "isin": "INE216A01030", "exchange": "NSE"},
        {"symbol": "HDFCLIFE", "company_name": "HDFC Life Insurance Company Ltd.", "sector": "Financial Services", "isin": "INE795G01014", "exchange": "NSE"},
        {"symbol": "TATACONSUM", "company_name": "Tata Consumer Products Ltd.", "sector": "FMCG", "isin": "INE800A01022", "exchange": "NSE"},
        {"symbol": "WIPRO", "company_name": "Wipro Ltd.", "sector": "IT", "isin": "INE075A01022", "exchange": "NSE"},
        {"symbol": "COALINDIA", "company_name": "Coal India Ltd.", "sector": "Metals & Mining", "isin": "INE778P01010", "exchange": "NSE"}
    ]

    db.session.bulk_insert_mappings(StockMaster, nifty_50_stocks)
    db.session.commit()
    click.echo(f'StockMaster seeded with {len(nifty_50_stocks)} stocks.')

def seed_users():
    click.echo('Seeding demo users...')
    import uuid

    users_data = [
        {
            'id': str(uuid.uuid4()),
            'email': 'demo@papertrading.com',
            'password_hash': generate_password_hash('Demo@123'),
            'full_name': 'Demo User',
            'is_active': True,
            'starting_balance': 100000.00,
            'current_balance': 100000.00
        },
        {
            'id': str(uuid.uuid4()),
            'email': 'test@papertrading.com',
            'password_hash': generate_password_hash('Test@123'),
            'full_name': 'Test User',
            'is_active': True,
            'starting_balance': 100000.00,
            'current_balance': 100000.00
        }
    ]

    db.session.bulk_insert_mappings(User, users_data)
    db.session.commit()
    click.echo(f'Demo users seeded successfully ({len(users_data)} users).')

def seed_portfolio():
    click.echo('Seeding sample portfolio for demo user...')
    demo_user = User.query.filter_by(email='demo@papertrading.com').first()
    if demo_user:
        # Create a portfolio for the demo user
        portfolio = Portfolio(user_id=demo_user.id, name='Demo Portfolio')
        db.session.add(portfolio)
        db.session.commit()

        # Add some sample holdings to the portfolio
        # Assuming StockMaster has some stocks seeded
        reliance = StockMaster.query.filter_by(symbol='RELIANCE').first()
        tcs = StockMaster.query.filter_by(symbol='TCS').first()
        hdfcbank = StockMaster.query.filter_by(symbol='HDFCBANK').first()

        if reliance:
            holding1 = Holding(portfolio_id=portfolio.id, stock_id=reliance.id, quantity=5, average_price=2500.00)
            db.session.add(holding1)
        if tcs:
            holding2 = Holding(portfolio_id=portfolio.id, stock_id=tcs.id, quantity=3, average_price=3500.00)
            db.session.add(holding2)
        if hdfcbank:
            holding3 = Holding(portfolio_id=portfolio.id, stock_id=hdfcbank.id, quantity=10, average_price=1500.00)
            db.session.add(holding3)

        db.session.commit()
        click.echo('Sample portfolio seeded for demo user.')
    else:
        click.echo('Demo user not found, skipping portfolio seeding.')

def init_app(app):
    app.cli.add_command(seed_db_command)
