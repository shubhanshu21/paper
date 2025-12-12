"""
Watchlist routes with Flask-RESTX documentation
"""
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db, limiter
from app.services import watchlist_service
from app.utils.logger import get_logger

api = Namespace('watchlist', description='Watchlist management operations')

logger = get_logger('watchlist')

stock_info_model = api.model('StockInfo', {
    'symbol': fields.String(description='Stock symbol'),
    'companyName': fields.String(description='Company name'),
    'currentPrice': fields.Float(description='Current price'),
    'changePercent': fields.Float(description='Percentage change'),
    'addedAt': fields.DateTime(description='When added to watchlist')
})

watchlist_model = api.model('Watchlist', {
    'stocks': fields.List(fields.Nested(stock_info_model)),
    'count': fields.Integer(description='Number of stocks in watchlist')
})

option_item_model = api.model('OptionItem', {
    'contract_symbol': fields.String(description='Option contract symbol'),
    'addedAt': fields.DateTime(description='When added to options watchlist')
})

options_watchlist_model = api.model('OptionsWatchlist', {
    'contracts': fields.List(fields.Nested(option_item_model)),
    'count': fields.Integer(description='Number of options in watchlist')
})

@api.route('')
class Watchlist(Resource):
    @api.doc('Get user watchlist')
    # Return list of stocks directly for test compatibility
    @api.response(200, 'User watchlist')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self):
        """Retrieve user's watchlist"""
        try:
            user_id = get_jwt_identity()
            wl = watchlist_service.get_watchlist(user_id)
            logger.debug(f"Retrieved watchlist for user {user_id}")
            # Support both dict and list return from service
            stocks = wl.get('stocks') if isinstance(wl, dict) else wl
            return stocks or [], 200
        except Exception as e:
            logger.error(f"Error retrieving watchlist: {e}")
            return {'message': 'Failed to retrieve watchlist'}, 500

    @api.doc('Add stock to watchlist')
    @api.expect(api.model('AddToWatchlist', {
        'symbol': fields.String(required=True, description='Stock symbol')
    }))
    @api.response(201, 'Stock added to watchlist')
    @api.response(400, 'Stock already in watchlist')
    @api.response(401, 'Not authenticated')
    @api.response(404, 'Stock not found')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self):
        """Add a stock to watchlist"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            symbol = data.get('symbol')
            
            if not symbol:
                return {'message': 'Symbol is required'}, 400
            
            result = watchlist_service.add_to_watchlist(user_id, symbol)
            logger.info(f"Added {symbol} to watchlist for user {user_id}")
            return {'message': 'Stock added to watchlist', 'symbol': symbol}, 201
        except ValueError as e:
            logger.warning(f"Cannot add to watchlist: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error adding to watchlist: {e}")
            return {'message': 'Failed to add to watchlist'}, 500

    @api.doc('Update watchlist')
    @api.expect(api.model('UpdateWatchlist', {
        'symbols': fields.List(fields.String, required=True, description='List of symbols')
    }))
    @api.response(200, 'Watchlist updated')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def put(self):
        """Update entire watchlist"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            symbols = data.get('symbols', [])
            
            watchlist_service.update_watchlist(user_id, symbols)
            logger.info(f"Updated watchlist for user {user_id} with {len(symbols)} stocks")
            return {'message': 'Watchlist updated successfully', 'count': len(symbols)}, 200
        except Exception as e:
            logger.error(f"Error updating watchlist: {e}")
            return {'message': 'Failed to update watchlist'}, 500


@api.route('/options')
class OptionsWatchlist(Resource):
    @api.doc('Get options watchlist')
    @api.response(200, 'User options watchlist')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self):
        try:
            user_id = get_jwt_identity()
            wl = watchlist_service.get_options_watchlist(user_id)
            contracts = wl.get('contracts') if isinstance(wl, dict) else wl
            return contracts or [], 200
        except Exception as e:
            logger.error(f"Error retrieving options watchlist: {e}")
            return {'message': 'Failed to retrieve options watchlist'}, 500

    @api.doc('Add option to watchlist')
    @api.expect(api.model('AddOptionToWatchlist', {
        'contract_symbol': fields.String(required=True, description='Option contract symbol')
    }))
    @api.response(201, 'Option added to watchlist')
    @api.response(400, 'Option already in watchlist')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self):
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            cs = data.get('contract_symbol')
            if not cs:
                return {'message': 'contract_symbol is required'}, 400
            watchlist_service.add_option_to_watchlist(user_id, cs)
            logger.info(f"Added {cs} to options watchlist for user {user_id}")
            return {'message': 'Option added to watchlist', 'contract_symbol': cs}, 201
        except ValueError as e:
            logger.warning(f"Cannot add option to watchlist: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error adding option to watchlist: {e}")
            return {'message': 'Failed to add option to watchlist'}, 500

    @api.doc('Update options watchlist')
    @api.expect(api.model('UpdateOptionsWatchlist', {
        'contracts': fields.List(fields.String, required=True, description='List of option contract symbols')
    }))
    @api.response(200, 'Options watchlist updated')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @limiter.limit("50 per minute")
    def put(self):
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            contracts = data.get('contracts', [])
            watchlist_service.update_options_watchlist(user_id, contracts)
            logger.info(f"Updated options watchlist for user {user_id} with {len(contracts)} items")
            return {'message': 'Options watchlist updated successfully', 'count': len(contracts)}, 200
        except Exception as e:
            logger.error(f"Error updating options watchlist: {e}")
            return {'message': 'Failed to update options watchlist'}, 500


@api.route('/options/<string:contract_symbol>')
class OptionsWatchlistItem(Resource):
    @api.doc('Remove option from watchlist')
    @api.param('contract_symbol', 'Option contract symbol', required=True)
    @api.response(200, 'Option removed from watchlist')
    @api.response(404, 'Option not in watchlist')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @limiter.limit("50 per minute")
    def delete(self, contract_symbol):
        try:
            user_id = get_jwt_identity()
            watchlist_service.remove_option_from_watchlist(user_id, contract_symbol)
            logger.info(f"Removed {contract_symbol} from options watchlist for user {user_id}")
            return {'message': 'Option removed from watchlist', 'contract_symbol': contract_symbol}, 200
        except ValueError as e:
            logger.warning(f"Cannot remove option from watchlist: {e}")
            return {'message': str(e)}, 404
        except Exception as e:
            logger.error(f"Error removing option from watchlist: {e}")
            return {'message': 'Failed to remove option from watchlist'}, 500

@api.route('/<string:symbol>')
class WatchlistItem(Resource):
    @api.doc('Get watchlist item')
    @api.param('symbol', 'Stock symbol', required=True)
    @api.marshal_with(stock_info_model, code=200)
    @api.response(200, 'Watchlist item details')
    @api.response(404, 'Stock not in watchlist')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self, symbol):
        """Get specific watchlist item"""
        try:
            user_id = get_jwt_identity()
            item = watchlist_service.get_watchlist_item(user_id, symbol)
            if not item:
                return {'message': 'Stock not in watchlist'}, 404
            logger.debug(f"Retrieved watchlist item {symbol} for user {user_id}")
            return item, 200
        except Exception as e:
            logger.error(f"Error retrieving watchlist item: {e}")
            return {'message': 'Failed to retrieve watchlist item'}, 500

    @api.doc('Remove stock from watchlist')
    @api.param('symbol', 'Stock symbol', required=True)
    @api.response(200, 'Stock removed from watchlist')
    @api.response(404, 'Stock not in watchlist')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def delete(self, symbol):
        """Remove a stock from watchlist"""
        try:
            user_id = get_jwt_identity()
            result = watchlist_service.remove_from_watchlist(user_id, symbol)
            logger.info(f"Removed {symbol} from watchlist for user {user_id}")
            return {'message': 'Stock removed from watchlist', 'symbol': symbol}, 200
        except ValueError as e:
            logger.warning(f"Cannot remove from watchlist: {e}")
            return {'message': str(e)}, 404
        except Exception as e:
            logger.error(f"Error removing from watchlist: {e}")
            return {'message': 'Failed to remove from watchlist'}, 500

@api.route('/check/<string:symbol>')
class CheckWatchlist(Resource):
    @api.doc('Check if stock is in watchlist')
    @api.param('symbol', 'Stock symbol', required=True)
    @api.response(200, 'Stock status')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self, symbol):
        """Check if a stock is in user's watchlist"""
        try:
            user_id = get_jwt_identity()
            is_in_watchlist = watchlist_service.is_in_watchlist(user_id, symbol)
            logger.debug(f"Checked watchlist status for {symbol}")
            return {'symbol': symbol, 'inWatchlist': is_in_watchlist}, 200
        except Exception as e:
            logger.error(f"Error checking watchlist: {e}")
            return {'message': 'Failed to check watchlist'}, 500

@api.route('/performance')
class WatchlistPerformance(Resource):
    @api.doc('Get watchlist performance')
    @api.marshal_with(api.model('WatchlistPerformance', {
        'symbol': fields.String(description='Stock symbol'),
        'price': fields.Float(description='Current price'),
        'change': fields.Float(description='Price change'),
        'changePercent': fields.Float(description='Percentage change'),
        'volume': fields.Integer(description='Trading volume')
    }), code=200, as_list=True)
    @api.response(200, 'Watchlist performance')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self):
        """Get performance data for all watchlist stocks"""
        try:
            user_id = get_jwt_identity()
            performance = watchlist_service.get_watchlist_performance(user_id)
            logger.debug(f"Retrieved watchlist performance for user {user_id}")
            return performance, 200
        except Exception as e:
            logger.error(f"Error retrieving watchlist performance: {e}")
            return {'message': 'Failed to retrieve watchlist performance'}, 500

@api.route('/alerts')
class SetWatchlistAlert(Resource):
    @api.doc('Set price alert for watchlist item')
    @api.expect(api.model('SetAlert', {
        'symbol': fields.String(required=True, description='Stock symbol'),
        'price_alert_condition': fields.String(required=True, enum=['ABOVE', 'BELOW'], description='Alert condition'),
        'alert_price': fields.Float(required=True, description='Target price'),
        'alert_enabled': fields.Boolean(default=True, description='Enable alert')
    }))
    @api.response(200, 'Alert configured')
    @api.response(404, 'Stock not in watchlist')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self):
        """Configure price alert for watchlist stock"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            symbol = data.get('symbol')
            condition = data.get('price_alert_condition')
            price = data.get('alert_price')
            enabled = data.get('alert_enabled', True)
            
            if not all([symbol, condition, price]):
                return {'message': 'Symbol, condition, and price required'}, 400
            
            result, status = watchlist_service.set_alert(user_id, symbol, condition, price, enabled)
            logger.info(f"Set alert for {symbol} by user {user_id}: {condition} {price}")
            return result, status
        except Exception as e:
            logger.error(f"Error setting alert: {e}")
            return {'message': 'Failed to set alert'}, 500

@api.route('/alerts/active')
class ActiveAlerts(Resource):
    @api.doc('Get active watchlist alerts')
    @api.marshal_with(api.model('ActiveAlert', {
        'id': fields.Integer,
        'symbol': fields.String,
        'exchange': fields.String,
        'price_alert_condition': fields.String,
        'alert_price': fields.Float,
        'alert_triggered_at': fields.String,
        'alert_acknowledged': fields.Boolean
    }))
    @api.response(200, 'Active alerts retrieved')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @limiter.limit("50 per minute")
    def get(self):
        """Get triggered but unacknowledged alerts"""
        try:
            user_id = get_jwt_identity()
            alerts = watchlist_service.get_active_alerts(user_id)
            logger.debug(f"Retrieved {len(alerts)} active alerts for user {user_id}")
            return alerts, 200
        except Exception as e:
            logger.error(f"Error retrieving active alerts: {e}")
            return {'message': 'Failed to retrieve active alerts'}, 500

@api.route('/alerts/<int:alert_id>/acknowledge')
class AcknowledgeAlert(Resource):
    @api.doc('Acknowledge alert')
    @api.param('alert_id', 'Alert ID')
    @api.response(200, 'Alert acknowledged')
    @api.response(404, 'Alert not found')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self, alert_id):
        """Mark alert as acknowledged"""
        try:
            user_id = get_jwt_identity()
            success = watchlist_service.acknowledge_alert(alert_id, user_id)
            if success:
                logger.info(f"Alert {alert_id} acknowledged by user {user_id}")
                return {'success': True, 'message': 'Alert acknowledged'}, 200
            else:
                logger.warning(f"Alert {alert_id} not found for user {user_id}")
                return {'success': False, 'message': 'Alert not found'}, 404
        except Exception as e:
            logger.error(f"Error acknowledging alert {alert_id}: {e}")
            return {'success': False, 'message': 'Failed to acknowledge alert'}, 500
