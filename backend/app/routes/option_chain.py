from flask import request
from flask_restx import Namespace, Resource, fields
from app.services.nse_service import NseService
from app.utils.logger import get_logger
from app.utils.logger import get_logger
from app.models.stock_master import StockMaster
from sqlalchemy import or_
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

api = Namespace('option-chain', description='Option chain data operations')

# Define models for API documentation
expiry_list_request = api.model('ExpiryListRequest', {
    'symbol': fields.String(required=True, description='Underlying symbol (e.g., NIFTY, BANKNIFTY)')
})

expiry_list_response = api.model('ExpiryListResponse', {
    'symbol': fields.String(description='Underlying symbol'),
    'expiries': fields.List(fields.String, description='List of expiry dates in ISO format')
})

option_chain_request = api.model('OptionChainRequest', {
    'symbol': fields.String(required=True, description='Underlying symbol'),
    'expiry': fields.String(required=True, description='Expiry date in ISO format')
})

strike_data_model = api.model('StrikeData', {
    'strike': fields.Float(description='Strike price'),
    'call': fields.Raw(description='Call option data'),
    'put': fields.Raw(description='Put option data')
})

option_chain_response = api.model('OptionChainResponse', {
    'symbol': fields.String(description='Underlying symbol'),
    'expiry': fields.String(description='Expiry date'),
    'spot_price': fields.Float(description='Current spot price'),
    'last_price': fields.Float(description='Current spot price (alias)'),
    'lot_size': fields.Integer(description='Lot size for this instrument'),
    'strikes': fields.List(fields.Nested(strike_data_model), description='Strike data'),
    'timestamp': fields.String(description='Data timestamp'),
    'market_status': fields.String(description='Market status (open/closed)'),
    'data_source': fields.String(description='Data source')
})


@api.route('/expiry-list')
class ExpiryList(Resource):
    @api.doc('Get expiry dates for a symbol')
    @api.expect(expiry_list_request)
    @api.marshal_with(expiry_list_response, code=200)
    @api.response(200, 'Expiry list retrieved successfully')
    @api.response(400, 'Invalid request')
    @api.response(500, 'Internal server error')
    def post(self):
        """Get list of expiry dates for an underlying symbol"""
        try:
            body = request.get_json() or {}
            symbol = body.get('symbol')
            
            if not symbol:
                return {'message': 'symbol is required'}, 400
            
            # Get expiry dates from Nse service
            svc = None
            try:
                svc = NseService()
            except Exception as e:
                logger.error(f"Failed to initialize NseService: {e}")
                return {'symbol': symbol, 'expiries': []}, 200
            
            if not svc:
                return {'symbol': symbol, 'expiries': []}, 200
            
            expiries = svc.get_expiry_dates(symbol) or []
            
            return {
                'symbol': symbol,
                'expiries': expiries
            }, 200
            
        except Exception as e:
            logger.error(f"Error fetching expiry list: {e}")
            return {'message': f'Failed to fetch expiry list: {str(e)}'}, 500


@api.route('/data')
class OptionChainData(Resource):
    @api.doc('Get option chain data for a symbol and expiry')
    @api.expect(option_chain_request)
    @api.marshal_with(option_chain_response, code=200)
    @api.response(200, 'Option chain data retrieved successfully')
    @api.response(400, 'Invalid request')
    @api.response(500, 'Internal server error')
    def post(self):
        """Get option chain data for a specific symbol and expiry date"""
        try:
            body = request.get_json() or {}
            symbol = body.get('symbol')
            expiry = body.get('expiry')
            
            if not symbol:
                return {'message': 'symbol is required'}, 400
            # Get option chain from Nse service
            svc = None
            try:
                svc = NseService()
            except Exception as e:
                logger.error(f"Failed to initialize NseService: {e}")
                return {
                    'symbol': symbol,
                    'expiry': expiry,
                    'spot_price': 0.0,
                    'strikes': []
                }, 200
            
            if not svc:
                return {
                    'symbol': symbol,
                    'expiry': expiry,
                    'spot_price': 0.0,
                    'strikes': []
                }, 200
            
            logger.info(f"[OPTION CHAIN] Fetching data for symbol={symbol}, expiry={expiry}")
            
            # Get option chain (handles missing expiry by picking nearest)
            chain_data = svc.get_option_chain(symbol, expiry) or {}
            logger.info(f"[OPTION CHAIN] Raw chain_data keys: {list(chain_data.keys()) if chain_data else 'None'}")
            
            strikes = []
            spot_price = 0.0
            
            if chain_data:
                strikes = chain_data.get('strikes', [])
                
                # Use spot_price from chain_data (extracted from underlyingValue)
                spot_price = float(chain_data.get('spot_price', 0.0))
                logger.info(f"[OPTION CHAIN] Spot from chain_data: {spot_price}")
                
                # If expiry was not provided, update it from the response
                if not expiry:
                    expiry = chain_data.get('expiry')
                    logger.info(f"[OPTION CHAIN] Expiry updated to: {expiry}")
            else:
                logger.error(f"[OPTION CHAIN] No chain_data received for {symbol}")

            # Populate fields expected by frontend
            timestamp = chain_data.get('timestamp') or datetime.now().isoformat()
            # Calculate market status based on IST time
            from datetime import timedelta, timezone
            
            # IST = UTC + 5:30
            ist_offset = timedelta(hours=5, minutes=30)
            tz = timezone(ist_offset)
            now_ist = datetime.now(tz)
            
            # Market hours: 09:15 to 15:30 IST
            market_start = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
            market_end = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
            
            # Check if weekday (Mon=0, Sun=6) and within hours
            is_weekday = now_ist.weekday() < 5
            is_market_hours = market_start <= now_ist <= market_end
            
            market_status = 'open' if is_weekday and is_market_hours else 'closed'
            
            # Query lot_size from StockMaster or use instrument-specific defaults
            # Load from external config file for easy updates
            import json
            import os
            
            LOT_SIZE_MAP = {}
            try:
                config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'config', 'market_config.json')
                if os.path.exists(config_path):
                    with open(config_path, 'r') as f:
                        config = json.load(f)
                        LOT_SIZE_MAP = config.get('lot_sizes', {})
                else:
                    logger.warning(f"Market config not found at {config_path}")
            except Exception as e:
                logger.error(f"Error loading market config: {e}")

            # Fallback defaults if config fails
            if not LOT_SIZE_MAP:
                LOT_SIZE_MAP = {
                    'NIFTY': 75,
                    'BANKNIFTY': 15,
                    'FINNIFTY': 40,
                    'MIDCPNIFTY': 75,
                    'SENSEX': 10
                }
            
            # Normalize symbol for lookup (remove spaces, uppercase)
            normalized_symbol = symbol.upper().replace(' ', '').replace('_', '')
            lot_size = LOT_SIZE_MAP.get(normalized_symbol, 50)  # Default to Nifty lot size (50)
            
            logger.info(f"[OPTION CHAIN] Symbol: {symbol}, Normalized: {normalized_symbol}, Initial mapped lot_size: {lot_size}")
            
            # Try to find in database with multiple variations
            try:
                # Try exact match first
                stock = StockMaster.query.filter_by(symbol=symbol).first()
                
                # If not found, try normalized version
                if not stock:
                    stock = StockMaster.query.filter_by(symbol=normalized_symbol).first()
                
                # If not found, try original uppercase
                if not stock:
                    stock = StockMaster.query.filter_by(symbol=symbol.upper()).first()
                
                if stock and stock.lot_size and stock.lot_size > 0:
                    lot_size = stock.lot_size
                    logger.info(f"[OPTION CHAIN] ✓ Found lot_size={lot_size} for {symbol} from DATABASE (matched as: {stock.symbol})")
                else:
                    logger.warning(f"[OPTION CHAIN] ✗ No lot_size in DB for '{symbol}' (tried: {symbol}, {normalized_symbol}, {symbol.upper()}), using mapped/default={lot_size}")
            except Exception as e:
                logger.error(f"[OPTION CHAIN] Error querying lot_size: {e}, using mapped/default={lot_size}")
            
            
            logger.info(f"[OPTION CHAIN] Final response - spot_price: {spot_price}, strikes: {len(strikes)}, lot_size: {lot_size}")
            
            return {
                'symbol': symbol,
                'expiry': expiry,
                'spot_price': spot_price,
                'last_price': spot_price, # Frontend expects this
                'lot_size': lot_size,  # Add lot_size to response
                'strikes': strikes,
                'timestamp': timestamp,
                'market_status': market_status,
                'data_source': 'NSE',
                'underlying_scrip': body.get('underlying_scrip', 0),
                'underlying_seg': body.get('underlying_seg', '')
            }, 200
            
        except Exception as e:
            logger.error(f"Error fetching option chain data: {e}")
            return {'message': f'Failed to fetch option chain data: {str(e)}'}, 500
@api.route('/search')
class SearchInstruments(Resource):
    @api.doc('Search instruments for option chain')
    @api.response(200, 'Search successful')
    def post(self):
        """Search for instruments (Indices and Equities)"""
        try:
            body = request.get_json(force=True, silent=True) or {}
            query = (body.get('query') or '').upper().strip()
            limit = int(body.get('limit') or 10)
            
            logger.error(f"Search Query: '{query}' Body: {body}")
            
            if not query:
                return {'results': [{'symbol_name': 'QUERY_WAS_EMPTY'}]}, 200
                
            results = []
            
            # Debugging query value
            # return {'results': [{'symbol_name': f"QUERY_IS_{query}"}]}, 200
            
            # 1. Hardcoded Indices
            indices = [
                {'symbol': 'NIFTY', 'name': 'NIFTY 50', 'seg': 'IDX_I'},
                {'symbol': 'BANKNIFTY', 'name': 'NIFTY BANK', 'seg': 'IDX_I'},
                {'symbol': 'FINNIFTY', 'name': 'NIFTY FIN SERVICE', 'seg': 'IDX_I'},
                {'symbol': 'MIDCPNIFTY', 'name': 'NIFTY MID SELECT', 'seg': 'IDX_I'},
            ]
            
            for idx in indices:
                if query in idx['symbol'] or query in idx['name'].upper():
                    results.append({
                        'symbol_name': idx['symbol'],
                        'display_name': idx['name'],
                        'exchange_segment': idx['seg'],
                        'instrument_classification': 'INDEX'
                    })
            
            # 2. NSE F&O Stocks - Complete list from NSE
            # These symbols have active options trading on NSE
            nse_fo_stocks = [
                '360ONE', 'ABB', 'ABCAPITAL', 'ADANIENSOL', 'ADANIENT', 'ADANIGREEN', 'ADANIPORTS',
                'ALKEM', 'AMBER', 'AMBUJACEM', 'ANGELONE', 'APLAPOLLO', 'APOLLOHOSP', 'ASHOKLEY',
                'ASIANPAINT', 'ASTRAL', 'AUBANK', 'AUROPHARMA', 'AXISBANK', 'BAJAJ-AUTO', 'BAJAJFINSV',
                'BAJFINANCE', 'BANDHANBNK', 'BANKBARODA', 'BANKINDIA', 'BDL', 'BEL', 'BHARATFORG',
                'BHARTIARTL', 'BHEL', 'BIOCON', 'BLUESTARCO', 'BOSCHLTD', 'BPCL', 'BRITANNIA',
                'BSE', 'CAMS', 'CANBK', 'CDSL', 'CGPOWER', 'CHOLAFIN', 'CIPLA', 'COALINDIA',
                'COFORGE', 'COLPAL', 'CONCOR', 'CROMPTON', 'CUMMINSIND', 'CYIENT', 'DABUR',
                'DALBHARAT', 'DELHIVERY', 'DIVISLAB', 'DIXON', 'DLF', 'DMART', 'DRREDDY',
                'EICHERMOT', 'ETERNAL', 'EXIDEIND', 'FEDERALBNK', 'FORTIS', 'GAIL', 'GLENMARK',
                'GMRAIRPORT', 'GODREJCP', 'GODREJPROP', 'GRASIM', 'HAL', 'HAVELLS', 'HCLTECH',
                'HDFCAMC', 'HDFCBANK', 'HDFCLIFE', 'HEROMOTOCO', 'HFCL', 'HINDALCO', 'HINDPETRO',
                'HINDUNILVR', 'HINDZINC', 'HUDCO', 'ICICIBANK', 'ICICIGI', 'ICICIPRULI', 'IDEA',
                'IDFCFIRSTB', 'IEX', 'IIFL', 'INDHOTEL', 'INDIANB', 'INDIGO', 'INDUSINDBK',
                'INDUSTOWER', 'INFY', 'INOXWIND', 'IOC', 'IRCTC', 'IREDA', 'IRFC', 'ITC',
                'JINDALSTEL', 'JIOFIN', 'JSWENERGY', 'JSWSTEEL', 'JUBLFOOD', 'KALYANKJIL', 'KAYNES',
                'KEI', 'KFINTECH', 'KOTAKBANK', 'KPITTECH', 'LAURUSLABS', 'LICHSGFIN', 'LICI',
                'LODHA', 'LT', 'LTF', 'LTIM', 'LUPIN', 'M&M', 'MANAPPURAM', 'MANKIND',
                'MARICO', 'MARUTI', 'MAXHEALTH', 'MAZDOCK', 'MCX', 'MFSL', 'MOTHERSON',
                'MPHASIS', 'MUTHOOTFIN', 'NATIONALUM', 'NAUKRI', 'NBCC', 'NCC', 'NESTLEIND',
                'NHPC', 'NMDC', 'NTPC', 'NUVAMA', 'NYKAA', 'OBEROIRLTY', 'OFSS', 'OIL',
                'ONGC', 'PAGEIND', 'PATANJALI', 'PAYTM', 'PERSISTENT', 'PETRONET', 'PFC',
                'PGEL', 'PHOENIXLTD', 'PIDILITIND', 'PIIND', 'PNB', 'PNBHOUSING', 'POLICYBZR',
                'POLYCAB', 'POWERGRID', 'POWERINDIA', 'PPLPHARMA', 'PRESTIGE', 'RBLBANK', 'RECLTD',
                'RELIANCE', 'RVNL', 'SAIL', 'SAMMAANCAP', 'SBICARD', 'SBILIFE', 'SBIN',
                'SHREECEM', 'SHRIRAMFIN', 'SIEMENS', 'SOLARINDS', 'SONACOMS', 'SRF', 'SUNPHARMA',
                'SUPREMEIND', 'SUZLON', 'SYNGENE', 'TATACONSUM', 'TATAELXSI', 'TATAPOWER', 'TATASTEEL',
                'TATATECH', 'TCS', 'TECHM', 'TIINDIA', 'TITAGARH', 'TITAN', 'TMPV',
                'TORNTPHARM', 'TORNTPOWER', 'TRENT', 'TVSMOTOR', 'ULTRACEMCO', 'UNIONBANK', 'UNITDSPR',
                'UNOMINDA', 'UPL', 'VBL', 'VEDL', 'VOLTAS', 'WIPRO', 'YESBANK', 'ZYDUSLIFE'
            ]
            
            if len(results) < limit:
                for symbol in nse_fo_stocks:
                    if len(results) >= limit:
                        break
                    # Match query against symbol
                    if query in symbol:
                        results.append({
                            'symbol_name': symbol,
                            'display_name': symbol,  # NSE API will provide full details
                            'exchange_segment': 'NSE_EQ',
                            'instrument_classification': 'EQUITY'
                        })
            
            return {'results': results}, 200
            
        except Exception as e:
            logger.error(f"Search error: {e}")
            return {'results': []}, 200
