from app.models.watchlist import Watchlist
from ..extensions import db
from sqlalchemy import and_

class WatchlistService:
    WATCHLIST_LIMIT = 50
    DEFAULT_PAGE_SIZE = 20

    @staticmethod
    def get_user_watchlist(user_id, page=1, limit=None):
        if limit is None:
            limit = WatchlistService.DEFAULT_PAGE_SIZE
        query = Watchlist.query.filter_by(user_id=user_id).options(
            db.load_only(Watchlist.id, Watchlist.symbol, Watchlist.exchange, 
                        Watchlist.notes, Watchlist.alert_price)
        )
        total = query.count()
        items = query.limit(limit).offset((page - 1) * limit).all()
        return items, total, page, limit

    # Compatibility wrappers for routes
    @staticmethod
    def get_watchlist(user_id):
        items = Watchlist.query.filter_by(user_id=user_id).all()
        stocks = [
            {
                'symbol': i.symbol,
                'companyName': getattr(i, 'company_name', i.symbol),
                'currentPrice': getattr(i, 'current_price', 0.0),
                'changePercent': getattr(i, 'change_percent', 0.0),
                'addedAt': getattr(i, 'created_at', None)
            }
            for i in items
        ]
        return {'stocks': stocks, 'count': len(stocks)}

    @staticmethod
    def add_to_watchlist(user_id, symbol):
        existing_item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first()
        if existing_item:
            raise ValueError('Stock already in watchlist')
        item = Watchlist(user_id=user_id, symbol=symbol, exchange='NSE')
        db.session.add(item)
        db.session.commit()
        return item

    @staticmethod
    def update_watchlist(user_id, symbols):
        Watchlist.query.filter_by(user_id=user_id).delete()
        for s in symbols:
            db.session.add(Watchlist(user_id=user_id, symbol=s, exchange='NSE'))
        db.session.commit()
        return True

    @staticmethod
    def get_watchlist_item(user_id, symbol):
        item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first()
        if not item:
            return None
        return {
            'symbol': item.symbol,
            'companyName': getattr(item, 'company_name', item.symbol),
            'currentPrice': getattr(item, 'current_price', 0.0),
            'changePercent': getattr(item, 'change_percent', 0.0),
            'addedAt': getattr(item, 'created_at', None)
        }

    @staticmethod
    def remove_from_watchlist(user_id, symbol):
        item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first()
        if not item:
            raise ValueError('Stock not in watchlist')
        db.session.delete(item)
        db.session.commit()
        return True

    @staticmethod
    def is_in_watchlist(user_id, symbol):
        return Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first() is not None

    @staticmethod
    def get_watchlist_performance(user_id):
        items = Watchlist.query.filter_by(user_id=user_id).all()
        return [
            {
                'symbol': i.symbol,
                'price': getattr(i, 'current_price', 0.0),
                'change': 0.0,
                'changePercent': getattr(i, 'change_percent', 0.0),
                'volume': 0
            }
            for i in items
        ]

    @staticmethod
    def add_stock_to_watchlist(user_id, symbol, exchange, notes=None, alert_price=None):
        existing_item = Watchlist.query.filter(and_(
            Watchlist.user_id == user_id,
            Watchlist.symbol == symbol
        )).first()
        if existing_item:
            return {"message": "Stock already in watchlist"}, 409

        watchlist_count = Watchlist.query.filter_by(user_id=user_id).count()
        if watchlist_count >= WatchlistService.WATCHLIST_LIMIT:
            return {"message": f"Watchlist limit ({WatchlistService.WATCHLIST_LIMIT} stocks) reached"}, 400

        new_item = Watchlist(
            user_id=user_id,
            symbol=symbol,
            exchange=exchange,
            notes=notes,
            alert_price=alert_price
        )
        db.session.add(new_item)
        db.session.commit()
        return new_item, 201

    @staticmethod
    def remove_stock_from_watchlist(user_id, symbol):
        item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first()
        if not item:
            return {"message": "Stock not found in watchlist"}, 404
        db.session.delete(item)
        db.session.commit()
        return {"message": "Stock removed from watchlist"}, 200

    @staticmethod
    def update_watchlist_item(user_id, symbol, notes=None, alert_price=None):
        item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol).first()
        if not item:
            return {"message": "Stock not found in watchlist"}, 404
        if notes is not None:
            item.notes = notes
        if alert_price is not None:
            item.alert_price = alert_price
        db.session.commit()
        return item, 200

    @staticmethod
    def reorder_watchlist(user_id, new_order_symbols):
        # This is a simplified reorder. In a real app, you might have an 'order' field
        # on the Watchlist model and update it based on the new_order_symbols list.
        # For now, we'll just confirm the symbols exist.
        current_symbols = [item.symbol for item in Watchlist.query.filter_by(user_id=user_id).all()]
        if set(current_symbols) != set(new_order_symbols):
            return {"message": "Provided symbols do not match current watchlist"}, 400
        
        # In a more complex scenario, you would update an 'order' field on the Watchlist model
        # based on the sequence in new_order_symbols.
        # For this example, we'll just return success if symbols match.
        return {"message": "Watchlist reordered successfully (order not persisted in this simplified model)"}, 200

    @staticmethod
    def toggle_watchlist_item(user_id, symbol, exchange, notes=None, alert_price=None):
        existing_item = Watchlist.query.filter_by(user_id=user_id, symbol=symbol, exchange=exchange).first()
        if existing_item:
            db.session.delete(existing_item)
            db.session.commit()
            return {"message": "Stock removed from watchlist"}, 200
        else:
            watchlist_count = Watchlist.query.filter_by(user_id=user_id).count()
            if watchlist_count >= 50:
                return {"message": "Watchlist limit (50 stocks) reached"}, 400
            new_item = Watchlist(
                user_id=user_id,
                symbol=symbol,
                exchange=exchange,
                notes=notes,
                alert_price=alert_price
            )
            db.session.add(new_item)
            db.session.commit()
            return new_item, 201

    @staticmethod
    def clear_user_watchlist(user_id):
        Watchlist.query.filter_by(user_id=user_id).delete()
        db.session.commit()
        return {"message": "Watchlist cleared successfully"}, 200

    # Options watchlist helpers (persist options contract symbols in same table with exchange='OPT')
    @staticmethod
    def get_options_watchlist(user_id):
        items = Watchlist.query.filter_by(user_id=user_id, exchange='OPT').all()
        contracts = [
            {
                'contract_symbol': i.symbol,
                'addedAt': getattr(i, 'created_at', None)
            }
            for i in items
        ]
        return {'contracts': contracts, 'count': len(contracts)}

    @staticmethod
    def add_option_to_watchlist(user_id, contract_symbol):
        existing_item = Watchlist.query.filter_by(user_id=user_id, symbol=contract_symbol, exchange='OPT').first()
        if existing_item:
            raise ValueError('Option already in watchlist')
        new_item = Watchlist(user_id=user_id, symbol=contract_symbol, exchange='OPT')
        db.session.add(new_item)
        db.session.commit()
        return new_item

    @staticmethod
    def remove_option_from_watchlist(user_id, contract_symbol):
        item = Watchlist.query.filter_by(user_id=user_id, symbol=contract_symbol, exchange='OPT').first()
        if not item:
            raise ValueError('Option not in watchlist')
        db.session.delete(item)
        db.session.commit()
        return True

    @staticmethod
    def update_options_watchlist(user_id, contracts):
        Watchlist.query.filter_by(user_id=user_id, exchange='OPT').delete()
        for cs in (contracts or []):
            db.session.add(Watchlist(user_id=user_id, symbol=str(cs).upper(), exchange='OPT'))
        db.session.commit()
        return True

    @staticmethod
    def get_active_alerts(user_id):
        alerts = Watchlist.query.filter(
            Watchlist.user_id == user_id,
            Watchlist.alert_triggered_at.isnot(None),
            Watchlist.alert_acknowledged == False
        ).all()
        return [alert.to_dict() for alert in alerts]

    @staticmethod
    def acknowledge_alert(alert_id, user_id):
        alert = Watchlist.query.filter(
            Watchlist.id == alert_id,
            Watchlist.user_id == user_id
        ).first()
        if not alert:
            return False
        alert.alert_acknowledged = True
        db.session.commit()
        return True

    @staticmethod
    def set_alert(user_id, symbol, condition, price, enabled=True):
        item = Watchlist.query.filter(
            Watchlist.user_id == user_id,
            Watchlist.symbol == symbol
        ).first()
        if not item:
            return {"message": "Stock not in watchlist"}, 404
        item.price_alert_condition = condition
        item.alert_price = price
        item.alert_enabled = enabled
        # Reset triggered state if changing alert
        if item.alert_triggered_at:
            item.alert_triggered_at = None
            item.alert_acknowledged = False
        db.session.commit()
        return item.to_dict(), 200


watchlist_service = WatchlistService()
