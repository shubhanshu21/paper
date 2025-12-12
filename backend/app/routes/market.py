from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import limiter
from app.utils.logger import get_logger
from app.utils.rate_limit import rate_limit_per_user
import logging
import math
from datetime import datetime

logger = logging.getLogger(__name__)
indices_logger = get_logger('api.indices')

api = Namespace('market', description='Market data operations')

# Define models for API documentation and response marshalling
stock_comparison_metric_model = api.model('StockComparisonMetric', {
    'value': fields.Raw(description='Value of the metric'),
    'is_best': fields.Boolean(description='True if this is the best performer for the metric'),
    'is_worst': fields.Boolean(description='True if this is the worst performer for the metric')
})

stock_comparison_data_model = api.model('StockComparisonData', {
    'symbol': fields.String(required=True, description='Stock symbol'),
    'current_price': fields.Float(description='Current price'),
    'return_1d': fields.Nested(stock_comparison_metric_model, description='1-day return'),
    'return_1w': fields.Nested(stock_comparison_metric_model, description='1-week return'),
    'return_1m': fields.Nested(stock_comparison_metric_model, description='1-month return'),
    'return_1y': fields.Nested(stock_comparison_metric_model, description='1-year return'),
    'volatility': fields.Nested(stock_comparison_metric_model, description='Volatility'),
    'market_cap': fields.Nested(stock_comparison_metric_model, description='Market capitalization'),
    'pe_ratio': fields.Nested(stock_comparison_metric_model, description='Price-to-Earnings ratio'),
    'dividend_yield': fields.Nested(stock_comparison_metric_model, description='Dividend yield'),
    'fifty_two_week_high': fields.Nested(stock_comparison_metric_model, description='52-week high'),
    'fifty_two_week_low': fields.Nested(stock_comparison_metric_model, description='52-week low'),
})

comparison_response_model = api.model('ComparisonResponse', {
    'comparison_data': fields.List(fields.Nested(stock_comparison_data_model), description='List of comparison data for each stock'),
    'chart_data': fields.Raw(description='Data for price comparison chart') # Placeholder for chart data structure
})

intraday_tick_model = api.model('IntradayTick', {
    'timestamp': fields.String(description='ISO timestamp'),
    'price': fields.Float(description='Price at timestamp'),
    'volume': fields.Integer(description='Volume at timestamp')
})

intraday_response_model = api.model('IntradayResponse', {
    'symbol': fields.String(required=True),
    'ticks': fields.List(fields.Nested(intraday_tick_model))
})

# Response models
index_item_model = api.model('IndexItem', {
    'symbol': fields.String(description='Index label (e.g., NIFTY, BANKNIFTY)', required=True),
    'value': fields.Float(description='Current index value', required=True),
    'change': fields.Float(description='Absolute change from previous close'),
    'pct': fields.Float(description='Percent change from previous close')
})

instrument_model = api.model('Instrument', {
    'symbol': fields.String(description='Trading symbol / name', required=True),
    'companyName': fields.String(description='Display name'),
    'exchange': fields.String(description='Exchange ID (NSE/BSE)'),
    'isin': fields.String(description='ISIN code'),
    'segment': fields.String(description='Segment code'),
    'instrumentType': fields.String(description='Instrument type (INDEX/EQUITY/FNO/etc.)'),
    'securityId': fields.String(description='Dhan security/instrument ID as string'),
    'exchangeSegment': fields.String(description='Dhan exchangeSegment code')
})

instruments_response_model = api.model('InstrumentsResponse', {
    'instruments': fields.List(fields.Nested(instrument_model), description='Instrument list')
})

stock_list_item_model = api.model('StockListItem', {
    'symbol': fields.String(description='Stock symbol', required=True),
    'companyName': fields.String(description='Company name'),
    'currentPrice': fields.Float(description='Current price')
})

stocks_response_model = api.model('StocksResponse', {
    'stocks': fields.List(fields.Nested(stock_list_item_model), description='Stocks list')
})

stock_detail_response_model = api.model('StockDetailResponse', {
    'symbol': fields.String(description='Stock symbol', required=True),
    'companyName': fields.String(description='Company name'),
    'currentPrice': fields.Float(description='Current price')
})

stock_quote_response_model = api.model('StockQuoteResponse', {
    'symbol': fields.String(description='Stock symbol', required=True),
    'currentPrice': fields.Float(description='Current price'),
    'changePercent': fields.Float(description='Percent change')
})

market_status_model = api.model('MarketStatus', {
    'open': fields.Boolean(description='Indian market open'),
    'phase': fields.String(description='open/open-high-vol/close-high-vol/closed'),
    'minutes': fields.Integer(description='IST minutes since midnight'),
    'source': fields.String(description='dhan/local_time'),
})

@api.route('/indices')
class Indices(Resource):
    @api.doc('Get major index values', params={})
    @api.marshal_with(index_item_model, code=200, as_list=True)
    @api.response(200, 'List of index values')
    def get(self):
        try:
            from app.services.nse_service import NseService
            from app.models.stock_master import StockMaster
            
            try:
                svc = NseService()
            except Exception:
                return [], 200
            try:
                indices_logger.info('indices_api_start')
            except Exception:
                pass
            
            result = []
            for symbol in ['NIFTY 50','NIFTY BANK','SENSEX']:
                # NSE symbols might differ slightly, 'NIFTY 50' vs 'NIFTY'
                lookup = symbol
                if symbol == 'NIFTY 50': lookup = 'NIFTY'
                if symbol == 'NIFTY BANK': lookup = 'BANKNIFTY'
                
                data = svc.get_index_quote(lookup)
                if not data:
                    continue
                result.append({
                    'symbol': symbol,
                    'value': float(data.get('value') or data.get('lastPrice') or 0.0),
                    'change': float(data.get('change') or 0.0),
                    'pct': float(data.get('pChange') or 0.0)
                })
            
            try:
                indices_logger.info(f"indices_api_success size={len(result)}")
            except Exception:
                pass
            return result, 200
            
        except Exception as e:
            try:
                indices_logger.error(f"indices_api_error err={e}")
            except Exception:
                pass
            logger.error(f"Error fetching indices: {e}")
            return [], 200

@api.route('/instruments')
class Instruments(Resource):
    @api.doc('Get instruments master', params={'exchange': 'Exchange filter (NSE/BSE)'})
    @api.marshal_with(instruments_response_model, code=200)
    @api.response(200, 'Instruments list')
    def get(self):
        from app.services.nse_service import NseService
        try:
            exch = request.args.get('exchange')
            svc = NseService()
        except Exception:
            svc = None
        data = svc.get_instruments_master(exch) if svc else []
        return {'instruments': data}, 200

@api.route('/stocks')
class Stocks(Resource):
    @api.doc('Get paginated stocks', params={'page': 'Page number', 'limit': 'Page size', 'sector': 'Sector filter'})
    @api.marshal_with(stocks_response_model, code=200)
    @api.response(200, 'Stocks list')
    def get(self):
        from app.services.market_service import market_service
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        sector = request.args.get('sector')
        base = market_service.get_stocks(page=page, limit=limit, sector=sector) or []
        try:
            bad_tokens = ('NCD','DEBT','BOND','TBILL','GSEC','-ZC-','PVT')
            def _ok(row):
                sym = str((row or {}).get('symbol') or '')
                name = str((row or {}).get('company_name') or (row or {}).get('companyName') or '')
                return (sym[:1].isalpha()) and (not any(tok in name.upper() for tok in bad_tokens))
            base = [r for r in base if _ok(r)]
        except Exception:
            pass
        symbols = [str((row or {}).get('symbol') or '').upper() for row in base if (row or {}).get('symbol')]
        out = []
        prices = {}
        try:
            from app.services.nse_service import NseService
            svc = None
            try:
                svc = NseService()
            except Exception:
                svc = None
            if svc and symbols:
                prices = svc.marketfeed_ltp_by_symbols(symbols) or {}
        except Exception:
            prices = {}
        for row in base:
            sym = str((row or {}).get('symbol') or '').upper()
            name = (row or {}).get('company_name') or (row or {}).get('companyName') or sym
            cur = prices.get(sym)
            try:
                curv = float(cur) if cur is not None else 0.0
            except Exception:
                curv = 0.0
            out.append({
                'symbol': sym,
                'companyName': str(name or ''),
                'currentPrice': curv,
            })
        if not out:
            return {'stocks': []}, 200
        return {'stocks': out}, 200

@api.route('/stocks/<string:symbol>')
class StockBySymbol(Resource):
    @api.doc('Get stock details by symbol')
    @api.marshal_with(stock_detail_response_model, code=200)
    @api.response(200, 'Stock details')
    def get(self, symbol):
        from app.services.market_service import market_service
        base = market_service.get_stock(symbol) or {}
        sym = str((base or {}).get('symbol') or symbol or '').upper()
        name = (base or {}).get('company_name') or (base or {}).get('companyName') or sym
        cur = None
        try:
            from app.services.nse_service import NseService
            svc = None
            try:
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                q = svc.get_quote(sym) or {}
                v = q.get('lastPrice') if isinstance(q, dict) else None
                if v is None and isinstance(q, dict):
                    v = q.get('currentPrice') or q.get('ltp')
                try:
                    cur = float(v) if v is not None else None
                except Exception:
                    cur = None
        except Exception:
            cur = None
        return {
            'symbol': sym,
            'companyName': str(name or ''),
            'currentPrice': float(cur or 0.0),
        }, 200

@api.route('/stocks/<string:symbol>/quote')
class StockQuote(Resource):
    @api.doc('Get stock quote by symbol')
    @api.marshal_with(stock_quote_response_model, code=200)
    @api.response(200, 'Stock quote')
    def get(self, symbol):
        try:
            from app.services.nse_service import NseService
            svc = None
            try:
                svc = NseService()
            except Exception:
                svc = None
            if not svc:
                return {'symbol': str(symbol).upper(), 'currentPrice': 0.0, 'changePercent': 0.0}, 200
            q = svc.get_quote(symbol) or {}
            v = q.get('lastPrice') if isinstance(q, dict) else None
            if v is None and isinstance(q, dict):
                v = q.get('currentPrice') or q.get('ltp')
            try:
                cp = float(v or 0.0)
            except Exception:
                cp = 0.0
            pct = 0.0
            try:
                pct = float(q.get('percentChange') or q.get('changePercent') or q.get('pChange') or 0.0)
            except Exception:
                pct = 0.0
            return {'symbol': str(symbol).upper(), 'currentPrice': cp, 'changePercent': pct}, 200
        except Exception:
            return {'message': 'Quote not found'}, 404

@api.route('/stocks/<string:symbol>/historical', '/historical/<string:symbol>')
class StockHistorical(Resource):
    def get(self, symbol):
        from app.services.market_service import market_service
        days = request.args.get('days', 90, type=int)
        return market_service.get_historical_data(symbol, days=days), 200

@api.route('/search')
class SearchStocks(Resource):
    def get(self):
        q = request.args.get('q', '')
        try:
            from app.services.market_service import market_service
            dbres = market_service.search_stocks(q) or []
            out = []
            for s in dbres:
                if isinstance(s, dict):
                    sym = s.get('symbol')
                    name = s.get('company_name') or s.get('companyName') or s.get('name')
                else:
                    sym = getattr(s, 'symbol', None)
                    name = getattr(s, 'company_name', None)
                if sym:
                    out.append({'symbol': str(sym).upper(), 'companyName': str(name or sym)})
            return {'stocks': out}, 200
        except Exception as e:
            logger.error(f"Error searching stocks: {e}")
            return {'stocks': []}, 200



@api.route('/debug/marketfeed')
class DebugMarketfeed(Resource):
    @api.doc('Debug Nse marketfeed', params={
        'mode': 'Feed mode: ltp | ohlc | quote',
        'segment': 'Segment key (e.g., NSE_EQ, NSE_FNO)',
        'ids': 'Comma-separated security IDs',
        'symbols': 'Comma-separated trading symbols'
    })
    def get(self):
        try:
            mode = (request.args.get('mode') or 'ltp').lower()
            segment = request.args.get('segment')
            ids = request.args.get('ids') or ''
            symbols_str = request.args.get('symbols') or ''
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if not svc:
                return {'message': 'Nse unavailable'}, 503
            grouped = {}
            if symbols_str:
                syms = [s.strip().upper() for s in symbols_str.split(',') if s.strip()]
                # NseService doesn't use resolving ids heavily like Dhan.
                # Just assume symbols are enough or mock.
                # We can just put symbols in grouped for stub usage.
                grouped['SYMBOLS'] = syms
            elif segment and ids:
                grouped[segment] = ids.split(',')
            else:
                return {'message': 'Provide symbols or segment+ids'}, 400
                
            if mode == 'ltp':
                res = svc.marketfeed_ltp(grouped) or {}
            elif mode == 'ohlc':
                res = svc.marketfeed_ohlc(grouped) or {}
            else:
                res = svc.marketfeed_quote(grouped) or {}
            return res, 200
        except Exception:
            return {'message': 'Failed'}, 500

@api.route('/debug/stock-master')
class DebugStockMaster(Resource):
    def get(self):
        try:
            sym = (request.args.get('symbol') or '').upper()
            if not sym:
                return {'message': 'symbol required'}, 400
            from app.models.stock_master import StockMaster
            row = StockMaster.query.filter_by(symbol=sym).first()
            if not row:
                return {'message': 'not found'}, 404
            return row.to_dict(), 200
        except Exception:
            return {'message': 'Failed'}, 500

@api.route('/top-gainers')
class TopGainers(Resource):
    def get(self):
        try:
            limit = request.args.get('limit', 10, type=int)
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                raw = svc.get_top_gainers('NSE', limit) or []
                out = []
                for it in raw:
                    out.append({
                        'symbol': it.get('symbol'),
                        'companyName': it.get('symbol'), # NSE doesn't always provide full name here
                        'currentPrice': float(it.get('ltp') or it.get('lastPrice') or it.get('finalPrice') or 0),
                        'change': float(it.get('netPrice') or it.get('change') or 0),
                        'changePercent': float(it.get('pChange') or it.get('perChange') or 0)
                    })
                return {'gainers': out}, 200
            return {'gainers': []}, 200
        except Exception:
            return {'gainers': []}, 200

@api.route('/top-losers')
class TopLosers(Resource):
    def get(self):
        try:
            limit = request.args.get('limit', 10, type=int)
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                raw = svc.get_top_losers('NSE', limit) or []
                out = []
                for it in raw:
                    out.append({
                        'symbol': it.get('symbol'),
                        'companyName': it.get('symbol'),
                        'currentPrice': float(it.get('ltp') or it.get('lastPrice') or it.get('finalPrice') or 0),
                        'change': float(it.get('netPrice') or it.get('change') or 0),
                        'changePercent': float(it.get('pChange') or it.get('perChange') or 0)
                    })
                return {'losers': out}, 200
            return {'losers': []}, 200
        except Exception:
            return {'losers': []}, 200

@api.route('/most-active')
class MostActive(Resource):
    def get(self):
        try:
            limit = request.args.get('limit', 10, type=int)
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                raw = svc.get_most_active('NSE', limit) or []
                out = []
                for it in raw:
                    out.append({
                        'symbol': it.get('symbol'),
                        'companyName': it.get('symbol'),
                        'currentPrice': float(it.get('ltp') or it.get('lastPrice') or it.get('finalPrice') or 0),
                        'volume': int(it.get('quantityTraded') or it.get('volume') or 0),
                        'change': float(it.get('netPrice') or it.get('change') or 0),
                        'changePercent': float(it.get('pChange') or it.get('perChange') or 0)
                    })
                return {'active': out}, 200
            return {'active': []}, 200
        except Exception:
            return {'active': []}, 200


@api.route('/intraday')
class IntradayData(Resource):
    @api.doc('Get intraday data')
    @api.param('symbol', 'Stock symbol', type=str, required=True)
    @api.param('resolution', 'Resolution', type=str, default='1MINUTE')
    @api.marshal_with(intraday_response_model, code=200)
    @api.response(200, 'Intraday data')
    @api.response(400, 'Invalid request')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def get(self):
        try:
            symbol = request.args.get('symbol')
            resolution = request.args.get('resolution', '1MINUTE')
            if not symbol:
                return {'message': 'symbol is required'}, 400
            # NseService doesn't support intraday yet (returned empty)
            ticks = []
            return {'symbol': symbol, 'ticks': ticks}, 200
        except Exception as e:
            logger.error(f"Error fetching intraday: {e}")
            return {'message': 'Failed to retrieve intraday data'}, 500

@api.route('/ltp')
class MarketfeedLTP(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        try:
            body = request.get_json() or {}
            symbols = body.get('symbols') or []
            if not isinstance(symbols, list) or not symbols:
                return {'message': 'symbols array required'}, 400
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if not svc:
                return {'data': {}}, 200
            prices = svc.marketfeed_ltp_by_symbols([str(s).upper() for s in symbols]) or {}
            return {'data': prices}, 200
        except Exception as e:
            logger.error(f"Error marketfeed ltp: {e}")
            return {'message': 'Failed to fetch LTP'}, 500

@api.route('/ohlc')
class MarketfeedOHLC(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        try:
            body = request.get_json() or {}
            symbols = body.get('symbols') or []
            if not isinstance(symbols, list) or not symbols:
                return {'message': 'symbols array required'}, 400
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if not svc:
                return {'data': {}}, 200
            # Stub logic
            grouped = {'SYMBOLS': symbols}
            res = svc.marketfeed_ohlc(grouped) or {}
            return {'data': res}, 200
        except Exception as e:
            logger.error(f"Error marketfeed ohlc: {e}")
            return {'message': 'Failed to fetch OHLC'}, 500

@api.route('/quote')
class MarketfeedQuote(Resource):
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        try:
            body = request.get_json() or {}
            symbols = body.get('symbols') or []
            if not isinstance(symbols, list) or not symbols:
                return {'message': 'symbols array required'}, 400
            from app.services.nse_service import NseService
            try:
                svc = NseService()
            except Exception:
                svc = None
            if not svc:
                return {'data': {}}, 200
            grouped = {'SYMBOLS': symbols}
            res = svc.marketfeed_quote(grouped) or {}
            # Unpack if needed, stub returns dict
            return {'data': res}, 200
        except Exception as e:
            logger.error(f"Error marketfeed quote: {e}")
            return {'message': 'Failed to fetch quote'}, 500
@api.route('/news')
class MarketNews(Resource):
    def get(self):
        try:
            limit = request.args.get('limit', 10, type=int)
            import feedparser
            
            feed_url = "https://feeds.feedburner.com/ndtvnews-india-news"
            feed = feedparser.parse(feed_url)
            
            news_items = []
            for entry in feed.entries[:limit]:
                # Extract image if available (media_content or enclosures)
                image_url = ''
                if 'media_content' in entry and entry.media_content:
                    image_url = entry.media_content[0]['url']
                elif 'media_thumbnail' in entry and entry.media_thumbnail:
                    image_url = entry.media_thumbnail[0]['url']
                elif hasattr(entry, 'enclosures') and entry.enclosures:
                     for enc in entry.enclosures:
                         if enc.type.startswith('image/'):
                             image_url = enc.href
                             break
                
                # Cleanup summary - simple strip
                summary = entry.summary if 'summary' in entry else ''
                # Remove HTML tags if needed, for now keep raw or basic
                
                news_items.append({
                    'id': entry.id if 'id' in entry else entry.link,
                    'title': entry.title,
                    'summary': summary,
                    'source': 'NDTV News',
                    'publishedAt': entry.published if 'published' in entry else datetime.utcnow().isoformat(),
                    'link': entry.link,
                    'imageUrl': image_url or None
                })
                
            return {'news': news_items}, 200
        except Exception as e:
            logger.error(f"Error fetching news: {e}")
            return {'news': []}, 200
