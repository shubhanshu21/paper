"""
Orders routes with Flask-RESTX documentation
"""
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db, limiter
from app.services import order_service, tradenote_service
from app.utils.logger import get_logger
from app.utils.rate_limiter import rate_limit_per_user

api = Namespace('orders', description='Order and trade management operations')

logger = get_logger('order')

order_model = api.model('Order', {
    'id': fields.Integer(description='Order ID'),
    'user_id': fields.String(description='User ID'),
    'symbol': fields.String(description='Stock symbol'),
    'display_symbol': fields.String(description='Display symbol'),
    'contract_symbol': fields.String(description='Contract symbol'),
    'quantity': fields.Integer(description='Number of shares'),
    'filled_quantity': fields.Integer(description='Filled quantity'),
    'remaining_quantity': fields.Integer(description='Remaining quantity'),
    'order_type': fields.String(description='Order type'),
    'order_mode': fields.String(description='Order mode'),
    'order_side': fields.String(description='Order side'),
    'price': fields.Float(description='Order price'),
    'trigger_price': fields.Float(description='Trigger price'),
    'average_fill_price': fields.Float(description='Average fill price'),
    'status': fields.String(description='Order status'),
    'validity': fields.String(description='Order validity'),
    'placed_at': fields.DateTime(description='Placed timestamp'),
    'executed_at': fields.DateTime(description='Execution timestamp'),
    'modified_at': fields.DateTime(description='Modification timestamp'),
    'instrument_type': fields.String(description='Instrument type'),
    'product_type': fields.String(description='Product type'),
    'segment': fields.String(description='Segment'),
    'exchange': fields.String(description='Exchange'),
    'net_amount': fields.Float(description='Net amount'),
    'strike_price': fields.Float(description='Strike price'),
    'option_type': fields.String(description='Option type'),
    'expiry_date': fields.String(description='Expiry date'),
    'fill_percentage': fields.Float(description='Fill percentage'),
    'can_cancel': fields.Boolean(description='Can cancel'),
    'can_modify': fields.Boolean(description='Can modify'),
    'is_expired': fields.Boolean(description='Is expired'),
    
    # Legacy/CamelCase support
    'orderId': fields.Integer(attribute='id', description='Order ID'),
    'orderType': fields.String(attribute='order_type', description='Order type'),
    'side': fields.String(attribute='order_mode', description='Order side'),
    'createdAt': fields.DateTime(attribute='placed_at', description='Creation timestamp'),
    'executedPrice': fields.Float(attribute='average_fill_price', description='Price at execution')
})

order_modification_model = api.model('OrderModification', {
    'quantity': fields.Integer(required=False, description='New quantity for the order'),
    'limit_price': fields.Float(required=False, description='New limit price for the order'),
    'validity': fields.String(required=False, description='New validity for the order (DAY, GTC)'),
})

place_order_model = api.model('PlaceOrder', {
    'symbol': fields.String(required=True, description='Stock symbol'),
    'quantity': fields.Integer(required=True, description='Number of shares'),
    'orderType': fields.String(required=True, description='LIMIT or MARKET'),
    'side': fields.String(required=True, description='BUY or SELL'),
    'price': fields.Float(description='Price for LIMIT orders')
})

trade_model = api.model('Trade', {
    'tradeId': fields.Integer(description='Trade ID'),
    'symbol': fields.String(description='Stock symbol'),
    'quantity': fields.Integer(description='Quantity traded'),
    'price': fields.Float(description='Execution price'),
    'side': fields.String(description='BUY or SELL'),
    'executedAt': fields.DateTime(description='Execution time'),
    'commission': fields.Float(description='Commission paid')
})

tradenote_model = api.model('TradeNote', {
    'id': fields.Integer(readOnly=True, description='The unique identifier of the trade note'),
    'order_id': fields.Integer(required=True, description='The ID of the associated order'),
    'entry_reason': fields.String(description='Reason for entering the trade'),
    'exit_reason': fields.String(description='Reason for exiting the trade'),
    'strategy_used': fields.String(description='Trading strategy used'),
    'emotion_tags': fields.String(description='Comma-separated emotion tags (e.g., fearful, confident)'),
    'rating': fields.Integer(min=1, max=5, description='Rating of the trade (1-5 stars)'),
    'notes': fields.String(description='Detailed notes about the trade'),
    'created_at': fields.DateTime(readOnly=True, description='Timestamp of note creation'),
    'updated_at': fields.DateTime(readOnly=True, description='Timestamp of last update')
})

tradenote_creation_model = api.model('TradeNoteCreation', {
    'entry_reason': fields.String(required=True, description='Reason for entering the trade'),
    'exit_reason': fields.String(description='Reason for exiting the trade'),
    'strategy_used': fields.String(description='Trading strategy used'),
    'emotion_tags': fields.String(description='Comma-separated emotion tags (e.g., fearful, confident)'),
    'rating': fields.Integer(min=1, max=5, description='Rating of the trade (1-5 stars)'),
    'notes': fields.String(description='Detailed notes about the trade')
})

order_validation_model = api.model('OrderValidation', {
    'valid': fields.Boolean(description='Is order valid'),
    'message': fields.String(description='Validation message'),
    'estimatedCost': fields.Float(description='Estimated cost or proceeds')
})

statistics_model = api.model('Statistics', {
    'totalOrders': fields.Integer(description='Total number of orders'),
    'totalValue': fields.Float(description='Total order value'),
    'averageOrderSize': fields.Float(description='Average order size'),
    'successRate': fields.Float(description='Success rate percentage'),
    'buyOrders': fields.Integer(description='Number of buy orders'),
    'sellOrders': fields.Integer(description='Number of sell orders')
})

@api.route('')
class Orders(Resource):
    @api.doc('Get all orders')
    @api.param('status', 'Filter by status', required=False)
    @api.param('limit', 'Number of results', type=int, default=50)
    @api.marshal_with(order_model, code=200, as_list=True)
    @api.response(200, 'List of orders')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def get(self):
        """Retrieve user's orders"""
        try:
            user_id = get_jwt_identity()
            status = request.args.get('status', None)
            limit = request.args.get('limit', 50, type=int)
            
            orders = order_service.get_orders(user_id, status=status, limit=limit)
            logger.debug(f"Retrieved {len(orders)} orders for user {user_id}")
            return orders, 200
        except Exception as e:
            logger.error(f"Error retrieving orders: {e}")
            return {'message': 'Failed to retrieve orders'}, 500

    @api.doc('Place an order')
    @api.expect(place_order_model)
    @api.marshal_with(order_model, code=201)
    @api.response(201, 'Order placed successfully')
    @api.response(400, 'Invalid order parameters')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def post(self):
        """Place a new order"""
        try:
            from app.utils.validation import OrderValidator, ValidationError
            user_id = get_jwt_identity()
            data = request.get_json() or {}
            
            # FIX #2: Add comprehensive input validation
            try:
                normalized = OrderValidator.validate_order_data({
                    'symbol': data.get('symbol'),
                    'quantity': data.get('quantity'),
                    'price': data.get('price'),
                    'order_type': data.get('order_type') or data.get('orderType') or 'MARKET',
                    'order_mode': data.get('order_mode') or data.get('side') or 'BUY',
                    'validity': data.get('validity'),
                    # FIX: Pass option fields
                    'strike_price': data.get('strike_price'),
                    'option_type': data.get('option_type'),
                    'expiry_date': data.get('expiry_date'),
                    'instrument_type': data.get('instrument_type'),
                    'segment': data.get('segment'),
                    'product_type': data.get('product_type'),
                })
            except ValidationError as ve:
                logger.warning(f"Invalid order from user {user_id}: {ve}")
                return {'message': str(ve)}, 400
            
            order = order_service.place_order(user_id, normalized)
            logger.info(f"Order placed by user {user_id}: {normalized['symbol']} {normalized['quantity']} shares")
            return order, 201
        except ValueError as e:
            logger.warning(f"Invalid order: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            return {'message': 'Failed to place order'}, 500

@api.route('/trades/<int:order_id>/notes')
class TradeNoteResource(Resource):
    @api.doc('Add or update a trade note for a specific order')
    @api.expect(tradenote_creation_model)
    @api.marshal_with(tradenote_model, code=200)
    @api.response(200, 'Trade note added/updated successfully')
    @api.response(400, 'Invalid input')
    @api.response(401, 'Not authenticated')
    @api.response(404, 'Order not found')
    @jwt_required()
    @rate_limit_per_user(limit=20, period=60)
    def post(self, order_id):
        """Add or update a trade note for a specific order"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            
            order = Order.query.filter_by(id=order_id, user_id=user_id).first()
            if not order:
                return {'message': 'Order not found or does not belong to user'}, 404

            tradenote = tradenote_service.add_or_update_tradenote(user_id, order_id, data)
            logger.info(f"Trade note for order {order_id} added/updated by user {user_id}")
            return tradenote, 200
        except ValueError as e:
            logger.warning(f"Invalid trade note input: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error adding/updating trade note: {e}")
            return {'message': 'Failed to add/update trade note'}, 500

    @api.doc('Get a trade note for a specific order')
    @api.marshal_with(tradenote_model, code=200)
    @api.response(200, 'Trade note retrieved successfully')
    @api.response(401, 'Not authenticated')
    @api.response(404, 'Trade note or order not found')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def get(self, order_id):
        """Get a trade note for a specific order"""
        try:
            user_id = get_jwt_identity()
            tradenote = tradenote_service.get_tradenote_by_order_id(user_id, order_id)
            if not tradenote:
                return {'message': 'Trade note not found for this order'}, 404
            logger.debug(f"Trade note for order {order_id} retrieved by user {user_id}")
            return tradenote, 200
        except Exception as e:
            logger.error(f"Error retrieving trade note: {e}")
            return {'message': 'Failed to retrieve trade note'}, 500

@api.route('/journal')
class JournalResource(Resource):
    @api.doc('Get all journal entries with filters')
    @api.param('symbol', 'Filter by stock symbol', type=str)
    @api.param('strategy', 'Filter by strategy used', type=str)
    @api.param('emotion', 'Filter by emotion tag', type=str)
    @api.param('start_date', 'Filter by start date (YYYY-MM-DD)', type=str)
    @api.param('end_date', 'Filter by end date (YYYY-MM-DD)', type=str)
    @api.marshal_with(tradenote_model, code=200, as_list=True)
    @api.response(200, 'List of journal entries')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def get(self):
        """Get all journal entries for the user with optional filters"""
        try:
            user_id = get_jwt_identity()
            filters = {
                'symbol': request.args.get('symbol'),
                'strategy': request.args.get('strategy'),
                'emotion': request.args.get('emotion'),
                'start_date': request.args.get('start_date'),
                'end_date': request.args.get('end_date'),
            }
            journal_entries = tradenote_service.get_journal_entries(user_id, filters)
            logger.debug(f"Retrieved {len(journal_entries)} journal entries for user {user_id}")
            return journal_entries, 200
        except Exception as e:
            logger.error(f"Error retrieving journal entries: {e}")
            return {'message': 'Failed to retrieve journal entries'}, 500

@api.route('/active')
class ActiveOrders(Resource):
    @api.doc('Get active orders')
    @api.marshal_with(order_model, code=200, as_list=True)
    @api.response(200, 'List of active orders')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def get(self):
        """Retrieve user's active orders"""
        try:
            user_id = get_jwt_identity()
            orders = order_service.get_active_orders(user_id)
            logger.debug(f"Retrieved {len(orders)} active orders for user {user_id}")
            return orders, 200
        except Exception as e:
            logger.error(f"Error retrieving active orders: {e}")
            return {'message': 'Failed to retrieve active orders'}, 500

@api.route('/<int:order_id>')
class OrderDetail(Resource):
    @api.doc('Get order details')
    @api.param('order_id', 'Order ID', required=True)
    @api.marshal_with(order_model, code=200)
    @api.response(200, 'Order details')
    @api.response(404, 'Order not found')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def get(self, order_id):
        """Get specific order details"""
        try:
            user_id = get_jwt_identity()
            order = order_service.get_order(user_id, order_id)
            if not order:
                return {'message': 'Order not found'}, 404
            logger.debug(f"Retrieved order {order_id} for user {user_id}")
            return order, 200
        except Exception as e:
            logger.error(f"Error retrieving order: {e}")
            return {'message': 'Failed to retrieve order'}, 500

    @api.doc('Cancel an order')
    @api.param('order_id', 'Order ID', required=True)
    @api.response(200, 'Order canceled successfully')
    @api.response(404, 'Order not found')
    @api.response(400, 'Cannot cancel executed order')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def delete(self, order_id):
        """Cancel an order"""
        try:
            user_id = get_jwt_identity()
            result = order_service.cancel_order(order_id, user_id)
            logger.info(f"Order {order_id} canceled for user {user_id}")
            return {'message': 'Order canceled successfully'}, 200
        except ValueError as e:
            logger.warning(f"Cannot cancel order: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error canceling order: {e}")
            return {'message': 'Failed to cancel order'}, 500

    @api.doc('Modify a pending order')
    @api.param('order_id', 'Order ID', required=True)
    @api.expect(order_modification_model)
    @api.marshal_with(order_model, code=200)
    @api.response(200, 'Order modified successfully')
    @api.response(400, 'Invalid modification parameters')
    @api.response(404, 'Order not found')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def put(self, order_id):
        """Modify a pending limit order"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            
            modified_order = order_service.modify_order(user_id, order_id, data)
            logger.info(f"Order {order_id} modified by user {user_id}")
            return modified_order, 200
        except ValueError as e:
            logger.warning(f"Cannot modify order: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error modifying order: {e}")
            return {'message': 'Failed to modify order'}, 500

@api.route('/validate')
class ValidateOrder(Resource):
    @api.doc('Validate order')
    @api.expect(place_order_model)
    @api.marshal_with(order_validation_model, code=200)
    @api.response(200, 'Order validation result')
    @api.response(400, 'Invalid order')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=50, period=60)
    def post(self):
        """Validate an order before placing"""
        try:
            user_id = get_jwt_identity()
            data = request.get_json()
            
            validation = order_service.validate_order(user_id, data)
            logger.debug(f"Validated order for user {user_id}")
            return validation, 200
        except Exception as e:
            logger.error(f"Error validating order: {e}")
            return {'message': 'Failed to validate order'}, 500

@api.route('/history')
class TradeHistory(Resource):
    @api.doc('Get trade history')
    @api.param('days', 'Number of days', type=int, default=30)
    @api.marshal_with(trade_model, code=200, as_list=True)
    @api.response(200, 'Trade history')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("20 per minute")
    def get(self):
        """Get user's trade history"""
        try:
            user_id = get_jwt_identity()
            days = request.args.get('days', 30, type=int)
            
            trades = order_service.get_trade_history(user_id, days=days)
            logger.debug(f"Retrieved {len(trades)} trades for user {user_id}")
            return trades, 200
        except Exception as e:
            logger.error(f"Error retrieving trade history: {e}")
            return {'message': 'Failed to retrieve trade history'}, 500

@api.route('/history/export')
class ExportHistory(Resource):
    @api.doc('Export trade history')
    @api.param('format', 'Export format (csv/json)', default='json')
    @api.response(200, 'Exported trade history')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("20 per minute")
    def get(self):
        """Export trade history"""
        try:
            user_id = get_jwt_identity()
            export_format = request.args.get('format', 'json')
            
            data = order_service.export_trade_history(user_id, format=export_format)
            logger.info(f"Exported trade history for user {user_id}")
            return data, 200
        except Exception as e:
            logger.error(f"Error exporting trade history: {e}")
            return {'message': 'Failed to export trade history'}, 500

@api.route('/statistics')
class OrderStatistics(Resource):
    @api.doc('Get order statistics')
    @api.marshal_with(statistics_model, code=200)
    @api.response(200, 'Order statistics')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("20 per minute")
    def get(self):
        """Get user's order statistics"""
        try:
            user_id = get_jwt_identity()
            stats = order_service.get_statistics(user_id)
            logger.debug(f"Retrieved statistics for user {user_id}")
            return stats, 200
        except Exception as e:
            logger.error(f"Error retrieving statistics: {e}")
            return {'message': 'Failed to retrieve statistics'}, 500
