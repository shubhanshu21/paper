from app.extensions import db
from app.models import StockMaster, MarketPrice
from datetime import datetime, timedelta
from sqlalchemy import desc, text
from sqlalchemy import func
from statistics import stdev
import math


class MarketService:
    DEFAULT_PAGE_SIZE = 50

    @staticmethod
    def get_indices():
        try:
            indices = [
                {
                    'name': 'NIFTY 50',
                    'value': 0.0,
                    'change': 0.0,
                    'changePercent': 0.0
                }
            ]
            return indices
        except Exception as e:
            raise e

    @staticmethod
    def get_stocks(page=1, limit=None, sector=None):
        if limit is None:
            limit = MarketService.DEFAULT_PAGE_SIZE
        
        try:
            from sqlalchemy import or_, not_
            query = StockMaster.query
            query = query.filter(StockMaster.exchange.in_(['NSE','BSE']))
            # Minimal filtering to ensure we return data; routing layer applies final cleanup
            query = query.filter(~StockMaster.symbol.ilike('%FUT%'))
            
            if sector:
                query = query.filter_by(sector=sector)
            
            total = query.count()
            stocks = query.limit(limit).offset((page - 1) * limit).all()
            
            return [stock.to_dict() for stock in stocks]
        except Exception as e:
            raise e

    @staticmethod
    def get_stock(symbol):
        try:
            stock = StockMaster.query.filter_by(symbol=symbol).first()
            if stock:
                return stock.to_dict()
            return {'symbol': symbol}
        except Exception as e:
            raise e

    @staticmethod
    def get_quote(symbol):
        try:
            from app.services.nse_service import NseService
            svc = NseService()
        except Exception:
            svc = None
            if svc:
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
                    pct = float(q.get('percentChange') or q.get('changePercent') or 0.0)
                except Exception:
                    pct = 0.0
                return {'symbol': str(symbol).upper(), 'currentPrice': cp, 'changePercent': pct}
            return {'symbol': str(symbol).upper(), 'currentPrice': 0.0, 'changePercent': 0.0}
        except Exception as e:
            raise e

    @staticmethod
    def get_historical_data(symbol, days=90):
        try:
            try:
                from app.services.nse_service import NseService
                svc = NseService()
            except Exception:
                svc = None
            if svc:
                try:
                    to_d = datetime.utcnow().date()
                    from_d = to_d - timedelta(days=days)
                    out = svc.get_historical_data(symbol) or []
                    seq = out if isinstance(out, list) else (out.get('data') or out.get('items') or [])
                    normalized = []
                    for it in seq:
                        obj = it if isinstance(it, dict) else {}
                        dt = obj.get('date') or obj.get('timestamp') or obj.get('time')
                        
                        date_str = None
                        try:
                            if isinstance(dt, str):
                                date_str = dt
                            elif isinstance(dt, (int, float)):
                                date_str = datetime.utcfromtimestamp(int(dt)).isoformat()
                            elif isinstance(dt, datetime):
                                date_str = dt.isoformat()
                            else:
                                date_str = datetime.utcnow().isoformat()
                        except Exception:
                            date_str = datetime.utcnow().isoformat()
                            
                        normalized.append({
                            'date': date_str,
                            'open': float(obj.get('open') or obj.get('o') or obj.get('open_price') or 0.0),
                            'high': float(obj.get('high') or obj.get('h') or obj.get('high_price') or 0.0),
                            'low': float(obj.get('low') or obj.get('l') or obj.get('low_price') or 0.0),
                            'close': float(obj.get('close') or obj.get('c') or obj.get('close_price') or obj.get('ltp') or 0.0),
                            'volume': obj.get('volume') or obj.get('v')
                        })
                    if normalized:
                        return normalized
                except Exception:
                    pass
            return []
        except Exception as e:
            raise e

    @staticmethod
    def search_stocks(query):
        try:
            q = (query or '').strip()
            if not q:
                return []
            lc = q.lower()
            def _sanitized(col):
                return func.replace(func.replace(func.lower(col), ' ', ''), '-', '')
            stocks = StockMaster.query.filter(
                (func.lower(StockMaster.symbol).like(f'%{lc}%')) |
                (func.lower(StockMaster.company_name).like(f'%{lc}%')) |
                (_sanitized(StockMaster.symbol).like(f'%{lc}%')) |
                (_sanitized(StockMaster.company_name).like(f'%{lc}%'))
            ).limit(200).all()
            def rank(item):
                sym = (getattr(item, 'symbol', '') or '').upper()
                name = (getattr(item, 'company_name', '') or '')
                su = sym.upper()
                qu = q.upper()
                score = 0
                if su == qu:
                    score = 100
                elif su.startswith(qu):
                    score = 80
                elif name.upper().startswith(qu):
                    score = 70
                elif qu in su:
                    score = 60
                elif qu in name.upper():
                    score = 50
                else:
                    score = 40
                return score
            ranked = sorted(stocks, key=rank, reverse=True)
            out = []
            for s in ranked:
                out.append(s.to_dict())
                if len(out) >= 20:
                    break
            return out
        except Exception as e:
            raise e

    @staticmethod
    def get_top_gainers(limit=10):
        try:
            stocks = StockMaster.query.limit(limit).all()
            return [stock.to_dict() for stock in stocks]
        except Exception as e:
            raise e

    @staticmethod
    def get_top_losers(limit=10):
        try:
            stocks = StockMaster.query.limit(limit).all()
            return [stock.to_dict() for stock in stocks]
        except Exception as e:
            raise e

    @staticmethod
    def get_most_active(limit=10):
        try:
            stocks = StockMaster.query.limit(limit).all()
            return [stock.to_dict() for stock in stocks]
        except Exception as e:
            raise e

    @staticmethod
    def get_market_status():
        try:
            from app.services.nse_service import NseService
            svc = NseService()
            return svc.get_market_status()
        except Exception as e:
            # Fallback to local calendar if NSE service fails
            try:
                from app.utils.market_calendar import is_market_open
                is_open, _ = is_market_open()
                status = 'open' if is_open else 'closed'
                return {'status': status, 'lastUpdate': datetime.now().isoformat() + 'Z'}
            except Exception as fallback_e:
                return {'status': 'closed', 'lastUpdate': datetime.utcnow().isoformat() + 'Z'}


    @staticmethod
    def get_stock_comparison_data(symbols):
        comparison_results = []
        for symbol in symbols:
            stock = MarketService.get_stock(symbol)
            if not stock:
                continue
            quote = MarketService.get_quote(symbol)
            current_price = quote['currentPrice'] if quote else 0.0
            periods = {'1d': 2, '1w': 8, '1m': 32, '1y': 365}
            returns = {}
            for period, days in periods.items():
                hist = MarketService.get_historical_data(symbol, days + 1)
                if len(hist) < 2:
                    returns[period] = 0.0
                else:
                    past_close = hist[0]['close']
                    returns[period] = ((current_price - past_close) / past_close * 100) if past_close > 0 else 0.0
            # Volatility
            hist_1y = MarketService.get_historical_data(symbol, 366)
            daily_returns = []
            for i in range(1, len(hist_1y)):
                prev = hist_1y[i-1]['close']
                curr = hist_1y[i]['close']
                if prev > 0:
                    daily_returns.append((curr - prev) / prev)
            volatility = stdev(daily_returns) * math.sqrt(252) * 100 if len(daily_returns) > 1 else 0.0
            market_cap = stock.get('market_cap', 0)
            pe_ratio = 15.5  # mock average
            dividend_yield = 1.2  # mock average
            week_52_high = stock.get('week_52_high', current_price)
            week_52_low = stock.get('week_52_low', current_price)
            stock_data = {
                'symbol': symbol,
                'current_price': current_price,
                'return_1d': returns['1d'],
                'return_1w': returns['1w'],
                'return_1m': returns['1m'],
                'return_1y': returns['1y'],
                'volatility': volatility,
                'market_cap': market_cap,
                'pe_ratio': pe_ratio,
                'dividend_yield': dividend_yield,
                'fifty_two_week_high': week_52_high,
                'fifty_two_week_low': week_52_low
            }
            comparison_results.append(stock_data)
        # Determine best/worst
        metrics = ['return_1d', 'return_1w', 'return_1m', 'return_1y', 'volatility', 'market_cap', 'pe_ratio', 'dividend_yield', 'fifty_two_week_high', 'fifty_two_week_low']
        metric_extremes = {}
        for metric in metrics:
            values = [s[metric] for s in comparison_results]
            if values:
                metric_extremes[metric] = {'max': max(values), 'min': min(values)}
        for stock_data in comparison_results:
            for metric in metrics:
                if metric in stock_data:
                    v = stock_data[metric]
                    extremes = metric_extremes.get(metric, {'max': 0, 'min': 0})
                    stock_data[metric] = {
                        'value': round(v, 2),
                        'is_best': abs(v - extremes['max']) < 0.01,
                        'is_worst': abs(v - extremes['min']) < 0.01
                    }
        # Chart data
        chart_data = []
        for stock_data in comparison_results:
            hist = MarketService.get_historical_data(stock_data['symbol'], 365)
            if hist:
                base_price = hist[0]['close'] if hist and hist[0]['close'] > 0 else 1.0
                normalized = [{'date': h['date'].isoformat(), 'price': round(h['close'] / base_price, 4)} for h in hist]
                chart_data.append({'symbol': stock_data['symbol'], 'data': normalized})
        return comparison_results, chart_data


    @staticmethod
    def seed_indices():
        try:
            items = [
                {'symbol': 'NIFTY', 'company_name': 'Nifty 50', 'exchange': 'NSE', 'security_id': 13, 'exchange_segment': 'NSE_INDEX'},
                {'symbol': 'SENSEX', 'company_name': 'Sensex', 'exchange': 'BSE', 'security_id': 51, 'exchange_segment': 'BSE_INDEX'},
                {'symbol': 'BANKNIFTY', 'company_name': 'Nifty Bank', 'exchange': 'NSE', 'security_id': 25, 'exchange_segment': 'NSE_INDEX'},
                {'symbol': 'FINNIFTY', 'company_name': 'FinNifty', 'exchange': 'NSE', 'security_id': 27, 'exchange_segment': 'NSE_INDEX'},
                {'symbol': 'MIDCPNIFTY', 'company_name': 'Nifty Midcap Select', 'exchange': 'NSE', 'security_id': 442, 'exchange_segment': 'NSE_INDEX'},
            ]
            rows = []
            for it in items:
                rows.append({
                    'symbol': it['symbol'],
                    'isin': f"{it['symbol']}-{it['exchange']}",
                    'exchange': it['exchange'],
                    'company_name': it['company_name'],
                    'segment': 'INDEX',
                    'instrument_type': 'INDEX',
                    'security_id': int(it['security_id']),
                    'exchange_segment': it['exchange_segment'],
                    'sector': None,
                    'market_cap': None,
                    'week_52_high': None,
                    'week_52_low': None,
                    'is_active': True,
                })
            ins = text(
                """
                INSERT IGNORE INTO stock_master (symbol, isin, exchange, company_name, segment, instrument_type, security_id, exchange_segment, sector, market_cap, week_52_high, week_52_low, is_active)
                VALUES (:symbol, :isin, :exchange, :company_name, :segment, :instrument_type, :security_id, :exchange_segment, :sector, :market_cap, :week_52_high, :week_52_low, :is_active)
                """
            )
            db.session.execute(ins, rows)
            upd = text(
                """
                UPDATE stock_master
                SET company_name = :company_name,
                segment = :segment,
                instrument_type = :instrument_type,
                security_id = :security_id,
                exchange_segment = :exchange_segment,
                is_active = :is_active
                WHERE symbol = :symbol
                """
            )
            db.session.execute(upd, rows)
            db.session.commit()
            return {'seeded': len(rows)}
        except Exception as e:
            db.session.rollback()
            raise e

    @staticmethod
    def is_allowed_symbol(symbol, exchange, company_name=None, seg=None, instrument_type=None):
        try:
            s = (symbol or '').upper()
            name = (company_name or '').upper()
            if not s:
                return False
            if 'TEST' in s or 'TEST' in name:
                return False
            bad_tokens = ('NCD','DEBT','BOND','TBILL','GSEC','-ZC-',' -ZF-','PVT')
            if any(tok in name for tok in bad_tokens):
                return False
            if s[:1].isdigit():
                return False
            return True
        except Exception:
            return False

    @staticmethod
    def cleanup_stock_master():
        try:
            db.session.execute(text("DELETE FROM stock_master WHERE UPPER(symbol) LIKE '%TEST%'"))
            db.session.execute(text("DELETE FROM stock_master WHERE UPPER(exchange)='MCX'"))
            db.session.execute(text("DELETE FROM stock_master WHERE UPPER(symbol) LIKE '%FUT%' OR UPPER(symbol) LIKE '%-F'"))
            db.session.execute(text("DELETE FROM stock_master WHERE UPPER(symbol) REGEXP 'USD|INR|EUR|GBP|JPY|CAD|CNY|CHF|AUD|SGD'"))
            db.session.commit()
        except Exception:
            db.session.rollback()

market_service = MarketService()
