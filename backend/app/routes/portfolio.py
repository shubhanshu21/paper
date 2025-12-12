"""
Portfolio routes with Flask-RESTX documentation
"""
from flask import request, send_file
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db, limiter
from app.utils.rate_limiter import rate_limit_per_user
from app.services import portfolio_service, benchmark_service
from app.services.pdf_service import generate_portfolio_pdf
from datetime import datetime
from app.utils.logger import get_logger

api = Namespace('portfolio', description='Portfolio management operations')

logger = get_logger('portfolio')

benchmark_service_instance = benchmark_service.BenchmarkService()

benchmark_metrics_model = api.model('BenchmarkMetrics', {
    'portfolio_returns': fields.Float(description='Total portfolio returns'),
    'nifty_returns': fields.Float(description='Total Nifty 50 returns'),
    'correlation': fields.Float(description='Correlation with Nifty 50'),
    'alpha': fields.Float(description='Alpha against Nifty 50'),
    'beta': fields.Float(description='Beta against Nifty 50'),
    'outperformance_days': fields.Integer(description='Days portfolio outperformed Nifty 50'),
    'underperformance_days': fields.Integer(description='Days portfolio underperformed Nifty 50'),
})

benchmark_chart_data_model = api.model('BenchmarkChartData', {
    'date': fields.String(description='Date of data point (YYYY-MM-DD)'),
    'portfolio_value': fields.Float(description='Normalized portfolio value'),
    'nifty_close': fields.Float(description='Normalized Nifty 50 closing value'),
    'outperformed': fields.Boolean(description='True if portfolio outperformed Nifty 50 on this day'),
})

benchmark_comparison_model = api.model('BenchmarkComparison', {
    'chart_data': fields.List(fields.Nested(benchmark_chart_data_model)),
    'metrics': fields.Nested(benchmark_metrics_model),
})

holding_model = api.model('Holding', {
    'symbol': fields.String(description='Stock symbol'),
    'quantity': fields.Integer(description='Number of shares owned'),
    'averagePrice': fields.Float(description='Average purchase price'),
    'currentPrice': fields.Float(description='Current market price'),
    'totalValue': fields.Float(description='Total current value'),
    'gainLoss': fields.Float(description='Total gain or loss'),
    'gainLossPercent': fields.Float(description='Percentage gain or loss')
})

portfolio_summary_model = api.model('PortfolioSummary', {
    'totalValue': fields.Float(description='Total portfolio value'),
    'totalCost': fields.Float(description='Total cost basis'),
    'totalGainLoss': fields.Float(description='Total gain or loss'),
    'totalGainLossPercent': fields.Float(description='Total percentage gain or loss'),
    'cash': fields.Float(description='Available cash'),
    'holdingsCount': fields.Integer(description='Number of different holdings')
})

portfolio_list_model = api.model('PortfolioList', {
    'id': fields.String(readOnly=True, description='The unique identifier of the portfolio'),
    'portfolio_name': fields.String(required=True, description='The name of the portfolio'),
})

portfolio_creation_model = api.model('PortfolioCreation', {
    'portfolio_name': fields.String(required=True, description='The name of the new portfolio'),
})

portfolio_model = api.model('Portfolio', {
    'holdings': fields.List(fields.Nested(holding_model)),
    'summary': fields.Nested(portfolio_summary_model)
})

allocation_model = api.model('Allocation', {
    'symbol': fields.String(description='Stock symbol'),
    'allocation': fields.Float(description='Percentage of portfolio'),
    'value': fields.Float(description='Value in portfolio')
})

performance_model = api.model('Performance', {
    'date': fields.DateTime(description='Date of performance data'),
    'value': fields.Float(description='Portfolio value on that date'),
    'gainLoss': fields.Float(description='Gain or loss on that date')
})

analytics_model = api.model('Analytics', {
    'sharpeRatio': fields.Float(description='Sharpe ratio'),
    'volatility': fields.Float(description='Portfolio volatility'),
    'beta': fields.Float(description='Beta coefficient'),
    'maxDrawdown': fields.Float(description='Maximum drawdown percentage'),
    'annualizedReturn': fields.Float(description='Annualized return percentage')
})

@api.route('/portfolios')
class PortfolioList(Resource):
    @api.doc('Get all portfolios for the user')
    @api.marshal_list_with(portfolio_list_model, code=200)
    @api.response(200, 'List of user portfolios')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Retrieve all portfolios for the authenticated user"""
        try:
            user_id = get_jwt_identity()
            portfolios = portfolio_service.get_all_portfolios(user_id)
            logger.debug(f"Retrieved {len(portfolios)} portfolios for user {user_id}")
            return portfolios, 200
        except Exception as e:
            logger.error(f"Error retrieving all portfolios: {e}")
            return {'message': 'Failed to retrieve portfolios'}, 500

    @api.doc('Create a new portfolio')
    @api.expect(portfolio_creation_model, validate=True)
    @api.marshal_with(portfolio_list_model, code=201)
    @api.response(201, 'Portfolio created successfully')
    @api.response(400, 'Invalid portfolio name or already exists')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=10, period=60)
    def post(self):
        """Create a new portfolio for the authenticated user"""
        try:
            user_id = get_jwt_identity()
            data = request.json
            portfolio_name = data.get('portfolio_name')

            if not portfolio_name:
                return {'message': 'Portfolio name is required'}, 400

            success, result = portfolio_service.create_portfolio(user_id, portfolio_name)

            if success:
                logger.info(f"Portfolio '{portfolio_name}' created for user {user_id}")
                return result, 201
            else:
                logger.warning(f"Failed to create portfolio '{portfolio_name}' for user {user_id}: {result}")
                return {'message': result}, 400
        except Exception as e:
            logger.error(f"Error creating portfolio: {e}")
            return {'message': 'Failed to create portfolio'}, 500

@api.route('/portfolios/<string:portfolio_id>')
class PortfolioDetail(Resource):
    @api.doc('Delete a portfolio')
    @api.response(200, 'Portfolio deleted successfully')
    @api.response(400, 'Cannot delete Main Portfolio')
    @api.response(401, 'Not authenticated')
    @api.response(404, 'Portfolio not found')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=10, period=60)
    def delete(self, portfolio_id):
        """Delete a portfolio by its ID"""
        try:
            user_id = get_jwt_identity()

            success, message = portfolio_service.delete_portfolio(user_id, portfolio_id)

            if success:
                logger.info(f"Portfolio {portfolio_id} deleted for user {user_id}")
                return {'message': message}, 200
            else:
                logger.warning(f"Failed to delete portfolio {portfolio_id} for user {user_id}: {message}")
                if "not found" in message:
                    return {'message': message}, 404
                elif "Cannot delete Main Portfolio" in message:
                    return {'message': message}, 400
                return {'message': message}, 400
        except Exception as e:
            logger.error(f"Error deleting portfolio: {e}")
            return {'message': 'Failed to delete portfolio'}, 500

@api.route('')
class Portfolio(Resource):
    @api.doc('Get portfolio')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    @api.marshal_with(portfolio_model, code=200)
    @api.response(200, 'Portfolio data')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Retrieve user's complete portfolio"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=str)
            holdings = portfolio_service.get_holdings(user_id, portfolio_id)
            summary = portfolio_service.get_summary(user_id, portfolio_id)
            logger.debug(f"Retrieved portfolio for user {user_id}")
            return {'holdings': holdings, 'summary': summary}, 200
        except Exception as e:
            logger.error(f"Error retrieving portfolio: {e}")
            return {'message': 'Failed to retrieve portfolio'}, 500

@api.route('/summary')
class PortfolioSummary(Resource):
    @api.doc('Get portfolio summary')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    @api.marshal_with(portfolio_summary_model, code=200)
    @api.response(200, 'Portfolio summary')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Get portfolio summary with key metrics"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=str)
            summary = portfolio_service.get_summary(user_id, portfolio_id)
            logger.debug(f"Retrieved portfolio summary for user {user_id}")
            return summary, 200
        except Exception as e:
            logger.error(f"Error retrieving portfolio summary: {e}")
            return {'message': 'Failed to retrieve portfolio summary'}, 500

@api.route('/holdings')
class Holdings(Resource):
    @api.doc('Get portfolio holdings')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    @api.marshal_with(holding_model, code=200, as_list=True)
    @api.response(200, 'List of holdings')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Retrieve all portfolio holdings"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=str)
            holdings = portfolio_service.get_holdings(user_id, portfolio_id)
            logger.debug(f"Retrieved {len(holdings)} holdings for user {user_id}")
            return holdings, 200
        except Exception as e:
            logger.error(f"Error retrieving holdings: {e}")
            return {'message': 'Failed to retrieve holdings'}, 500

@api.route('/holdings/<string:symbol>')
class HoldingDetail(Resource):
    @api.doc('Get specific holding')
    @api.param('symbol', 'Stock symbol', required=True)
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    @api.marshal_with(holding_model, code=200)
    @api.response(200, 'Holding details')
    @api.response(404, 'Holding not found')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self, symbol):
        """Get details for a specific holding"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=str)
            holding = portfolio_service.get_holding(user_id, symbol, portfolio_id)
            if not holding:
                return {'message': 'Holding not found'}, 404
            logger.debug(f"Retrieved holding {symbol} for user {user_id}")
            return holding, 200
        except Exception as e:
            logger.error(f"Error retrieving holding: {e}")
            return {'message': 'Failed to retrieve holding'}, 500

@api.route('/allocation')
class Allocation(Resource):
    @api.doc('Get portfolio allocation')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    @api.marshal_with(allocation_model, code=200, as_list=True)
    @api.response(200, 'Portfolio allocation')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Get portfolio allocation by sector or stock"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=str)
            allocation = portfolio_service.get_allocation(user_id, portfolio_id)
            logger.debug(f"Retrieved portfolio allocation for user {user_id}")
            return allocation, 200
        except Exception as e:
            logger.error(f"Error retrieving allocation: {e}")
            return {'message': 'Failed to retrieve allocation'}, 500

@api.route('/performance')
class PerformanceHistory(Resource):
    @api.doc('Get portfolio performance history')
    @api.param('days', 'Number of days', type=int, default=30)
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=str, required=False)
    # Return a wrapper with performance list; omit marshal for flexibility
    @api.response(200, 'Performance history')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Get portfolio performance history"""
        try:
            user_id = get_jwt_identity()
            days = request.args.get('days', 30, type=int)
            portfolio_id = request.args.get('portfolio_id', type=str)
            performance = portfolio_service.get_performance(user_id, days=days, portfolio_id=portfolio_id)
            logger.debug(f"Retrieved performance history for user {user_id}")
            return performance, 200
        except Exception as e:
            logger.error(f"Error retrieving performance: {e}")
            return {'message': 'Failed to retrieve performance'}, 500

@api.route('/analytics')
class Analytics(Resource):
    @api.doc('Get portfolio analytics')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=int, required=False)
    @api.marshal_with(analytics_model, code=200)
    @api.response(200, 'Portfolio analytics')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=100, period=60)
    def get(self):
        """Get portfolio analytics and risk metrics"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id', type=int)
            analytics = portfolio_service.get_analytics(user_id, portfolio_id)
            logger.debug(f"Retrieved analytics for user {user_id}")
            return analytics, 200
        except Exception as e:
            logger.error(f"Error retrieving analytics: {e}")
            return {'message': 'Failed to retrieve analytics'}, 500

@api.route('/benchmark-comparison')
class BenchmarkComparison(Resource):
    @api.doc('Get portfolio benchmark comparison data')
    @api.param('period', 'Time period for comparison (e.g., 1M, 3M, 6M, 1Y, YTD, ALL)', type=str, default='1M')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=int, required=False)
    @api.marshal_with(benchmark_comparison_model, code=200)
    @api.response(200, 'Benchmark comparison data')
    @api.response(400, 'Invalid period specified')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @rate_limit_per_user(limit=10, period=60)
    def get(self):
        """Get portfolio performance benchmarked against Nifty 50"""
        try:
            user_id = get_jwt_identity()
            period = request.args.get('period', '1M')
            portfolio_id = request.args.get('portfolio_id', type=int)
            comparison_data = benchmark_service_instance.get_benchmark_comparison_data(user_id, period, portfolio_id)
            logger.debug(f"Retrieved benchmark comparison data for user {user_id} for period {period}")
            return comparison_data, 200
        except ValueError as e:
            logger.error(f"Invalid period specified: {e}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error retrieving benchmark comparison: {e}")
            return {'message': 'Failed to retrieve benchmark comparison data'}, 500

@api.route('/reset')
class ResetPortfolio(Resource):
    @api.doc('Reset portfolio')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=int, required=False)
    @api.response(200, 'Portfolio reset successfully')
    @api.response(401, 'Not authenticated')
    @api.response(429, 'Too many requests')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self):
        """Reset portfolio to initial state"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id')
            data = request.get_json() or {}
            start_balance = data.get('start_balance')
            result = portfolio_service.reset_portfolio(user_id, portfolio_id, start_balance)
            if result:
                logger.info(f"Portfolio reset for user {user_id}")
                return {'message': 'Portfolio reset successfully'}, 200
            else:
                logger.error(f"Failed to reset portfolio for user {user_id}")
                return {'message': 'Failed to reset portfolio'}, 500
        except Exception as e:
            logger.error(f"Error resetting portfolio: {e}")
            return {'message': 'Failed to reset portfolio'}, 500

@api.route('/update-balance')
class UpdateBalance(Resource):
    @api.doc('Update portfolio balance')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=int, required=False)
    @api.expect(api.model('UpdateBalance', {
        'balance': fields.Float(required=True, description='New balance amount')
    }))
    @api.response(200, 'Balance updated successfully')
    @api.response(400, 'Invalid input')
    @api.response(401, 'Not authenticated')
    @api.response(500, 'Internal server error')
    @jwt_required()
    @limiter.limit("50 per minute")
    def post(self):
        """Update portfolio cash balance without clearing history"""
        try:
            user_id = get_jwt_identity()
            portfolio_id = request.args.get('portfolio_id')
            data = request.get_json() or {}
            new_balance = data.get('balance')
            
            if new_balance is None:
                return {'message': 'Balance is required'}, 400
                
            success = portfolio_service.update_balance(user_id, portfolio_id, new_balance)
            if success:
                logger.info(f"Portfolio balance updated for user {user_id}")
                return {'message': 'Balance updated successfully'}, 200
            else:
                return {'message': 'Failed to update balance'}, 500
        except Exception as e:
            logger.error(f"Error updating balance: {e}")
            return {'message': 'Failed to update balance'}, 500

@api.route('/export')
class PortfolioExport(Resource):
    @api.doc('Export portfolio as PDF report')
    @api.param('format', 'Export format (pdf)', type=str, default='pdf')
    @api.param('portfolio_id', 'ID of the portfolio (defaults to Main Portfolio)', type=int, required=False)
    @api.param('start_date', 'Start date for filtering (YYYY-MM-DD)', type=str, required=False)
    @api.param('end_date', 'End date for filtering (YYYY-MM-DD)', type=str, required=False)
    @jwt_required()
    @rate_limit_per_user(limit=10, period=60)
    def get(self):
        """Generate and download PDF portfolio report"""
        try:
            user_id = get_jwt_identity()
            format_type = request.args.get('format', 'pdf')
            if format_type != 'pdf':
                return {'message': 'Only PDF format supported'}, 400
            portfolio_id = request.args.get('portfolio_id', type=int)
            start_date = request.args.get('start_date')
            end_date = request.args.get('end_date')
            report_data = portfolio_service.get_report_data(user_id, portfolio_id, start_date, end_date)
            if not report_data:
                return {'message': 'No portfolio data found'}, 404
            pdf_buffer = generate_portfolio_pdf(report_data)
            filename = f"portfolio_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
            return send_file(
                pdf_buffer,
                as_attachment=True,
                download_name=filename,
                mimetype='application/pdf'
            )
        except Exception as e:
            logger.error(f"Error generating portfolio export: {e}")
            return {'message': 'Failed to generate export'}, 500
