"""
Trade Notes routes for journaling and trade analysis
"""
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db, limiter
from app.services import tradenote_service, order_service
from app.utils.logger import get_logger
from app.utils.rate_limiter import rate_limit_per_user

api = Namespace('tradenotes', description='Trade journaling and analysis operations')

logger = get_logger('tradenotes')

# Models
trade_note_model = api.model('TradeNote', {
    'id': fields.Integer(description='Trade note ID'),
    'user_id': fields.String(description='User ID'),
    'order_id': fields.Integer(description='Order ID'),
    'entry_reason': fields.String(description='Reason for entering the trade'),
    'exit_reason': fields.String(description='Reason for exiting the trade'),
    'strategy_used': fields.String(description='Trading strategy used'),
    'emotion_tags': fields.String(description='Emotion tags (comma-separated)'),
    'rating': fields.Integer(description='Rating from 1-5 stars'),
    'notes': fields.String(description='Additional notes'),
    'created_at': fields.DateTime(description='Creation timestamp')
})

trade_note_create_model = api.model('TradeNoteCreate', {
    'entry_reason': fields.String(required=False, description='Reason for entering the trade'),
    'exit_reason': fields.String(required=False, description='Reason for exiting the trade'),
    'strategy_used': fields.String(required=False, description='Trading strategy used'),
    'emotion_tags': fields.String(required=False, description='Emotion tags (comma-separated)'),
    'rating': fields.Integer(required=False, description='Rating from 1-5 stars'),
    'notes': fields.String(required=False, description='Additional notes')
})

# Resources
@api.route('/<int:order_id>')
@api.param('order_id', 'The order ID')
class TradeNoteResource(Resource):
    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.response(200, 'Success', trade_note_model)
    @api.response(404, 'Trade note not found')
    def get(self, order_id):
        """Get trade note for a specific order"""
        user_id = get_jwt_identity()
        note = tradenote_service.get_trade_note(user_id, order_id)
        if not note:
            return {'message': 'Trade note not found'}, 404
        return note.to_dict(), 200

    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.expect(trade_note_create_model)
    @api.response(200, 'Success', trade_note_model)
    @api.response(201, 'Created', trade_note_model)
    @api.response(400, 'Invalid data')
    @rate_limit_per_user(50, 60)  # 50 requests per minute per user
    def post(self, order_id):
        """Add or update trade note for a specific order"""
        user_id = get_jwt_identity()
        data = request.get_json()
        
        note = tradenote_service.create_or_update_trade_note(
            user_id=user_id,
            order_id=order_id,
            entry_reason=data.get('entry_reason'),
            exit_reason=data.get('exit_reason'),
            strategy_used=data.get('strategy_used'),
            emotion_tags=data.get('emotion_tags'),
            rating=data.get('rating'),
            notes=data.get('notes')
        )
        
        status_code = 200 if note.id else 201
        return note.to_dict(), status_code

@api.route('/journal')
class JournalResource(Resource):
    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.response(200, 'Success', [trade_note_model])
    def get(self):
        """Get all journal entries with optional filtering"""
        user_id = get_jwt_identity()
        
        # Get query parameters for filtering
        symbol = request.args.get('symbol')
        strategy = request.args.get('strategy')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        min_rating = request.args.get('min_rating')
        emotion = request.args.get('emotion')
        
        notes = tradenote_service.get_journal_entries_with_filters(
            user_id,
            symbol=symbol,
            strategy=strategy,
            start_date=start_date,
            end_date=end_date,
            min_rating=min_rating,
            emotion=emotion
        )
        
        return [note.to_dict() for note in notes], 200

@api.route('/journal/stats')
class JournalStatsResource(Resource):
    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.response(200, 'Success')
    def get(self):
        """Get journal statistics and analysis"""
        user_id = get_jwt_identity()
        
        stats = tradenote_service.get_journal_statistics(user_id)
        return stats, 200

@api.route('/history')
class TradeHistory(Resource):
    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.response(200, 'Success')
    def get(self):
        user_id = get_jwt_identity()
        days = request.args.get('days', 30, type=int)
        return order_service.get_trade_history(user_id, days=days), 200

@api.route('/history/export')
class TradeHistoryExport(Resource):
    @jwt_required()
    @api.doc(security='Bearer Auth')
    @api.response(200, 'Success')
    def get(self):
        user_id = get_jwt_identity()
        export_format = request.args.get('format', 'json')
        return order_service.export_trade_history(user_id, format=export_format), 200
