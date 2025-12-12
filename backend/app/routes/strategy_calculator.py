# Strategy Calculation API Routes using Flask-RESTX
# File: backend/app/routes/strategy_calculator.py

from flask_restx import Namespace, Resource, fields
from flask import request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.utils.rate_limit import rate_limit_per_user

from app.utils.options_pnl import generate_payoff_chart_data, calculate_max_profit, calculate_max_loss, calculate_breakeven_points, calculate_margin

from app.utils.options_calculator import (
    calculate_delta, calculate_gamma, calculate_theta, calculate_vega,
    calculate_option_fair_value, calculate_implied_volatility
)
from app.utils.strategy_builder import build_strategy
import logging

logger = logging.getLogger(__name__)

api = Namespace('strategy', description='Strategy calculation operations')

# Request/Response models for API documentation
leg_model = api.model('StrategyLeg', {
    'action': fields.String(required=True, description='buy or sell', enum=['buy', 'sell']),
    'type': fields.String(required=True, description='call or put', enum=['call', 'put']),
    'strike': fields.Float(required=True, description='Strike price'),
    'premium': fields.Float(required=True, description='Option premium'),
    'quantity': fields.Integer(required=True, description='Number of lots')
})

payoff_request_model = api.model('PayoffRequest', {
    'legs': fields.List(fields.Nested(leg_model), required=True),
    'spot': fields.Float(required=True, description='Current underlying price')
})

payoff_response_model = api.model('PayoffResponse', {
    'prices': fields.List(fields.Float),
    'pnl': fields.List(fields.Float),
    'pnl_today': fields.List(fields.Float),
    'max_profit': fields.Raw,  # Can be float or "Unlimited"
    'max_loss': fields.Raw,  # Can be float or "Unlimited"
    'breakeven_points': fields.List(fields.Float),
    'net_cost': fields.Float,
    'required_margin': fields.Float
})

greeks_request_model = api.model('GreeksRequest', {
    'legs': fields.List(fields.Nested(leg_model), required=True),
    'spot': fields.Float(required=True),
    'time_to_expiry': fields.Float(required=True, description='Time to expiry in years'),
    'implied_volatility': fields.Float(required=True, description='IV as decimal (0.15 = 15%)'),
    'risk_free_rate': fields.Float(default=0.05, description='Risk-free rate')
})

leg_greeks_model = api.model('LegGreeks', {
    'strike': fields.Float,
    'type': fields.String,
    'action': fields.String,
    'delta': fields.Float,
    'gamma': fields.Float,
    'theta': fields.Float,
    'vega': fields.Float
})

greeks_response_model = api.model('GreeksResponse', {
    'total_delta': fields.Float,
    'total_gamma': fields.Float,
    'total_theta': fields.Float,
    'total_vega': fields.Float,
    'legs': fields.List(fields.Nested(leg_greeks_model))
})


@api.route('/calculate-payoff')
class CalculatePayoff(Resource):
    @api.doc('calculate_strategy_payoff')
    @api.expect(payoff_request_model)
    @api.marshal_with(payoff_response_model, code=200)
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        """
        Calculate payoff chart data for a strategy using Python backend.
        
        Uses existing py_vollib calculations for accurate P&L projections.
        """
        try:
            data = request.get_json() or {}
            legs = data.get('legs', [])
            spot = float(data.get('spot', 0))
            
            if not legs:
                return {'message': 'No legs provided'}, 400
                
            # Transform legs to format expected by options_pnl
            holdings = []
            net_cost = 0.0
            
            for leg in legs:
                logger.info(f"Incoming Leg: {leg}")
                
                # Robust Position Type Parsing
                action_str = str(leg.get('action', '')).strip().upper()
                position_type = 'LONG' # Default
                
                if 'BUY' in action_str or 'LONG' in action_str:
                    position_type = 'LONG'
                elif 'SELL' in action_str or 'SHORT' in action_str:
                    position_type = 'SHORT'
                else:
                    logger.warning(f"Unknown action '{action_str}', defaulting to SHORT (writer bias)")
                    position_type = 'SHORT'

                option_type = str(leg.get('type', '')).strip().upper()
                if 'CALL' in option_type or 'CE' in option_type:
                    option_type = 'CE'
                elif 'PUT' in option_type or 'PE' in option_type:
                    option_type = 'PE'
                    
                strike = float(leg.get('strike', 0))
                premium = float(leg.get('premium', 0))
                lots = int(leg.get('quantity', 1)) 
                # Note: frontend sends 'quantity', internal utils often look for 'lots' or 'quantity'
                
                holdings.append({
                    'position_type': position_type,
                    'option_type': option_type,
                    'strike': strike,
                    'premium': premium,
                    'lots': lots,
                    'spot': spot,
                    'action': leg.get('action') # Pass original action for debugging
                })
                
                # Calculate net cost (positive = debit/paid, negative = credit/received)
                if position_type == 'LONG':
                    net_cost += premium * lots
                else:
                    net_cost -= premium * lots
            
            logger.info(f"Calculated Net Cost: {net_cost} for {len(holdings)} legs")
            
            # Generate payoff data using Python backend
            # Use default IV=15% and Days=7 if not provided. Ideally these should come from frontend request.
            iv = float(data.get('iv', 0.15))
            days_to_expiry = float(data.get('days_to_expiry', 1))
            lot_size = float(data.get('lot_size', 1))
            
            payoff_data = generate_payoff_chart_data(holdings, current_iv=iv, days_to_expiry=days_to_expiry, lot_size=lot_size)
            
            # Calculate summary metrics
            max_profit = calculate_max_profit(holdings, lot_size=lot_size)
            max_loss = calculate_max_loss(holdings, lot_size=lot_size)
            breakeven = calculate_breakeven_points(holdings)
            
            return {
                'prices': payoff_data['prices'],
                'pnl': payoff_data['pnl'],
                'pnl_today': payoff_data.get('pnl_today', []),
                'max_profit': max_profit,
                'max_loss': max_loss,
                'breakeven_points': breakeven,
                'net_cost': net_cost,
                'required_margin': float(payoff_data.get('required_margin', 0.0)),
                'margin_breakdown': payoff_data.get('margin_breakdown', {})
            }, 200
            
        except Exception as e:
            logger.error(f"Error calculating strategy payoff: {str(e)}")
            return {'message': str(e)}, 500


@api.route('/calculate-greeks')
class CalculateGreeks(Resource):
    @api.doc('calculate_strategy_greeks')
    @api.expect(greeks_request_model)
    @api.marshal_with(greeks_response_model, code=200)
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        """
        Calculate Greeks for strategy legs using Black-Scholes.
        
        Uses py_vollib for industry-standard Greek calculations.
        """
        try:
            data = request.get_json() or {}
            legs = data.get('legs', [])
            spot = float(data.get('spot', 0))
            time_to_expiry = float(data.get('time_to_expiry', 0.0833))
            iv = float(data.get('implied_volatility', 0.15))
            r = float(data.get('risk_free_rate', 0.05))
            
            if not legs:
                return {'message': 'No legs provided'}, 400
                
            total_delta = 0.0
            total_gamma = 0.0
            total_theta = 0.0
            total_vega = 0.0
            
            leg_greeks = []
            
            for leg in legs:
                strike = float(leg.get('strike', 0))
                option_type = 'CE' if leg.get('type', '').lower() == 'call' else 'PE'
                action = leg.get('action', 'buy').upper()
                quantity = int(leg.get('quantity', 1))
                
                # Calculate individual Greeks
                delta = calculate_delta(spot, strike, time_to_expiry, iv, option_type, r)
                gamma = calculate_gamma(spot, strike, time_to_expiry, iv, r)
                theta = calculate_theta(spot, strike, time_to_expiry, iv, option_type, r)
                vega = calculate_vega(spot, strike, time_to_expiry, iv, r)
                
                # Adjust for position (long/short) and quantity
                multiplier = quantity if action == 'BUY' else -quantity
                
                total_delta += delta * multiplier
                total_gamma += gamma * multiplier
                total_theta += theta * multiplier
                total_vega += vega * multiplier
                
                leg_greeks.append({
                    'strike': strike,
                    'type': option_type,
                    'action': action,
                    'delta': delta,
                    'gamma': gamma,
                    'theta': theta,
                    'vega': vega
                })
            
            return {
                'total_delta': total_delta,
                'total_gamma': total_gamma,
                'total_theta': total_theta,
                'total_vega': total_vega,
                'legs': leg_greeks
            }, 200
            
        except Exception as e:
            logger.error(f"Error calculating strategy Greeks: {str(e)}")
            return {'message': str(e)}, 500


@api.route('/fair-value')
class CalculateFairValue(Resource):
    @api.doc('calculate_fair_value')
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        """
        Calculate theoretical fair value using Black-Scholes.
        """
        try:
            data = request.get_json() or {}
            spot = float(data.get('spot', 0))
            strike = float(data.get('strike', 0))
            time_to_expiry = float(data.get('time_to_expiry', 0))
            iv = float(data.get('implied_volatility', 0.15))
            option_type = 'CE' if data.get('option_type', '').lower() == 'call' else 'PE'
            r = float(data.get('risk_free_rate', 0.05))
            
            fair_value = calculate_option_fair_value(spot, strike, time_to_expiry, iv, option_type, r)
            
            return {
                'fair_value': fair_value,
                'spot': spot,
                'strike': strike,
                'time_to_expiry': time_to_expiry,
                'implied_volatility': iv,
                'option_type': option_type
            }, 200
            
        except Exception as e:
            logger.error(f"Error calculating fair value: {str(e)}")
            return {'message': str(e)}, 500


@api.route('/build-strategy')
class BuildStrategy(Resource):
    @api.doc('build_complete_strategy')
    @jwt_required()
    @rate_limit_per_user(limit=30, period=60)
    def post(self):
        """
        Build complete strategy from strategy type and option chain.
        Python backend handles ALL calculations: strike selection, premium lookup, payoff.
        """
        try:
            data = request.get_json() or {}
            strategy_type = data.get('strategy_type')
            spot = float(data.get('spot', 0))
            option_chain = data.get('option_chain', [])
            step = float(data.get('step', 50.0))
            distance = int(data.get('distance', 4))
            
            if not strategy_type:
                return {'message': 'strategy_type is required'}, 400
            if not option_chain:
                return {'message': 'option_chain is required'}, 400
            
            # Build strategy using Python backend
            strategy_data = build_strategy(
                strategy_type=strategy_type,
                spot=spot,
                option_chain=option_chain,
                step=step,
                distance=distance
            )
            
            legs = strategy_data['legs']
            
            # Transform legs for payoff calculation
            holdings = []
            net_cost = 0.0
            
            for leg in legs:
                position_type = 'LONG' if leg['action'] == 'buy' else 'SHORT'
                option_type = 'CE' if leg['type'] == 'call' else 'PE'
                strike = float(leg['strike'])
                premium = float(leg['premium'])
                lots = int(leg['quantity'])
                
                holdings.append({
                    'position_type': position_type,
                    'option_type': option_type,
                    'strike': strike,
                    'premium': premium,
                    'lots': lots,
                    'spot': spot,
                    'action': leg.get('action') # Ensure action is passed for fallback logic in margin calc
                })
                
                if position_type == 'LONG':
                    net_cost += premium * lots
                else:
                    net_cost -= premium * lots
            
            # Extract IV, Days, and Lot Size
            iv = float(data.get('iv', 0.15))
            days_to_expiry = float(data.get('days_to_expiry', 1))
            lot_size = float(data.get('lot_size', 1))

            # Calculate payoff
            payoff_data = generate_payoff_chart_data(holdings, current_iv=iv, days_to_expiry=days_to_expiry, lot_size=lot_size)
            max_profit = calculate_max_profit(holdings, lot_size=lot_size)
            max_loss = calculate_max_loss(holdings, lot_size=lot_size)
            breakeven = calculate_breakeven_points(holdings)
            
            # Calculate margin
            margin_data = calculate_margin(holdings, lot_size=lot_size)

            return {
                'legs': legs,
                'payoff': {
                    'prices': payoff_data['prices'],
                    'pnl': payoff_data['pnl'],
                    'pnl_today': payoff_data['pnl_today']
                },
                'summary': {
                    'max_profit': max_profit,
                    'max_loss': max_loss,
                    'breakeven_points': breakeven,
                    'net_cost': net_cost,
                    'required_margin': float(margin_data['final_margin']),
                    'margin_breakdown': margin_data
                },
                'metadata': strategy_data['metadata']
            }, 200
            
        except ValueError as e:
            logger.error(f"Validation error in build-strategy: {str(e)}")
            return {'message': str(e)}, 400
        except Exception as e:
            logger.error(f"Error building strategy: {str(e)}")
            return {'message': str(e)}, 500
