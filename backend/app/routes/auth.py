"""
Authentication routes with Flask-RESTX documentation
"""
from flask import Blueprint, request, jsonify, current_app
from flask_restx import Namespace, Resource, fields
from werkzeug.utils import secure_filename
import os
from flask_jwt_extended import jwt_required, create_access_token, create_refresh_token, get_jwt_identity
from flask_jwt_extended import set_refresh_cookies, set_access_cookies, unset_jwt_cookies
from app.extensions import db, limiter
from app.models import User, Portfolio
import uuid
from app.utils.auth import hash_password, verify_password
from app.utils.logger import get_logger

# Create the auth namespace
api = Namespace('auth', description='Authentication operations')

# Define models for documentation
login_model = api.model('Login', {
    'username': fields.String(required=False, description='Username'),
    'email': fields.String(required=False, description='Email address'),
    'password': fields.String(required=True, description='Password')
})

register_model = api.model('Register', {
    'email': fields.String(required=True, description='Email address'),
    'password': fields.String(required=True, description='Password'),
    'username': fields.String(required=False, description='Username'),
    'full_name': fields.String(required=False, description='Full name')
})

profile_model = api.model('Profile', {
    'email': fields.String(description='Email address'),
    'username': fields.String(description='Username'),
    'full_name': fields.String(description='Full name'),
    'avatar_url': fields.String(description='Avatar URL'),
    'createdAt': fields.DateTime(description='Account creation date'),
    'starting_balance': fields.Float(description='Starting Balance'),
    'current_balance': fields.Float(description='Current Balance'),
    'pnl': fields.Float(description='Profit and Loss'),
    'pnl_percent': fields.Float(description='P&L Percentage'),
})

register_response_model = api.model('RegisterResponse', {
    'access_token': fields.String(description='Access token'),
    'email': fields.String(description='Email address'),
    'username': fields.String(description='Username'),
    'full_name': fields.String(description='Full name'),
    'createdAt': fields.DateTime(description='Account creation date')
})

refresh_model = api.model('RefreshToken', {
    'refresh_token': fields.String(required=True, description='Refresh token')
})

# Create a logger
logger = get_logger('auth')

@api.route('/register')
class Register(Resource):
    @api.doc('Register a new user')
    @api.expect(register_model)
    @api.response(201, 'Registered')
    @api.response(400, 'Username or email already exists')
    @api.response(429, 'Too many requests')
    @limiter.limit("5 per minute")
    def post(self):
        """Register a new user"""
        try:
            data = request.get_json(silent=True) or {}
            if not data and hasattr(request, 'form') and request.form:
                try:
                    data = request.form.to_dict()
                except Exception:
                    data = {}
            email = (data.get('email') or '').strip().lower()
            password = data.get('password') or ''
            username = (data.get('username') or '').strip() or (email.split('@')[0] if email else None)
            full_name = (data.get('full_name') or '').strip() or None

            if not email or not password:
                return {'message': 'Email and password are required'}, 400

            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                return {'message': 'Email already exists'}, 400

            if username:
                # Ensure username uniqueness; if taken, generate a unique variant
                base = username
                i = 0
                while User.query.filter_by(username=username).first():
                    i += 1
                    username = f"{base}{i}"
                    if i > 50:
                        username = None
                        break

            new_user = User(
                username=username,
                email=email,
                full_name=full_name,
                password_hash=hash_password(password)
            )

            db.session.add(new_user)
            db.session.commit()

            try:
                main_portfolio = Portfolio(
                    id=str(uuid.uuid4()),
                    user_id=new_user.id,
                    portfolio_name='Main Portfolio',
                    cash_balance=new_user.starting_balance,
                    total_invested=0.0,
                    total_value=new_user.starting_balance,
                    total_pnl=0.0,
                    today_pnl=0.0,
                )
                db.session.add(main_portfolio)
                db.session.commit()
                logger.info(f"Created default portfolio for user: {new_user.email}")
            except Exception as pe:
                logger.error(f"Default portfolio creation failed: {pe}")

            logger.info(f"New user registered: {new_user.email}")

            access_token = create_access_token(identity=new_user.id)
            refresh_token = create_refresh_token(identity=new_user.id)
            user_data = {
                'id': new_user.id,
                'email': new_user.email,
                'username': new_user.username,
                'full_name': new_user.full_name,
                'current_balance': new_user.current_balance,
                'starting_balance': new_user.starting_balance,
                'avatar_url': new_user.avatar_url,
                'createdAt': new_user.created_at.isoformat() if new_user.created_at else None
            }
            payload = {
                'access_token': access_token,
                'user': user_data
            }
            resp = jsonify(payload)
            set_refresh_cookies(resp, refresh_token)
            set_access_cookies(resp, access_token)
            resp.status_code = 201
            return resp
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return {'message': 'Registration failed'}, 500

@api.route('/login')
class Login(Resource):
    @api.doc('User login')
    @api.expect(login_model)
    @api.response(200, 'Logged in')
    @api.response(401, 'Invalid credentials')
    @api.response(429, 'Too many requests')
    @limiter.limit("5 per minute")
    def post(self):
        """Authenticate user and return tokens"""
        try:
            data = request.get_json(silent=True) or {}
            if not data and hasattr(request, 'form') and request.form:
                try:
                    data = request.form.to_dict()
                except Exception:
                    data = {}
            email = (data.get('email') or '').strip().lower() or None
            username = (data.get('username') or '').strip() or None
            password = data.get('password')
            if not password or (not email and not username):
                return {'message': 'Email/username and password are required'}, 400
            user = None
            if email:
                user = User.query.filter_by(email=email).first()
            elif username:
                user = User.query.filter_by(username=username).first()
            
            if user and verify_password(password, user.password_hash):
                access_token = create_access_token(identity=user.id)
                refresh_token = create_refresh_token(identity=user.id)
                logger.info(f"User logged in: {user.email}")
                user_data = {
                    'id': user.id,
                    'email': user.email,
                    'username': user.username,
                    'full_name': user.full_name,
                    'current_balance': user.current_balance,
                    'starting_balance': user.starting_balance,
                    'avatar_url': user.avatar_url,
                    'createdAt': user.created_at.isoformat() if user.created_at else None
                }
                payload = {
                    'access_token': access_token,
                    'user': user_data
                }
                resp = jsonify(payload)
                set_refresh_cookies(resp, refresh_token)
                set_access_cookies(resp, access_token)
                resp.status_code = 200
                return resp
            else:
                logger.warning(f"Failed login attempt for: {email or username}")
                return {'message': 'Invalid credentials'}, 401
        except Exception as e:
            logger.error(f"Login error: {e}")
            return {'message': 'Login failed'}, 500

@api.route('/refresh')
class Refresh(Resource):
    @api.doc('Refresh access token')
    @api.response(200, 'Refreshed')
    @api.response(401, 'Invalid refresh token')
    @api.response(429, 'Too many requests')
    @limiter.limit("5 per minute")
    @jwt_required(refresh=True, locations=["cookies"])
    def post(self):
        try:
            identity = get_jwt_identity()
            access_token = create_access_token(identity=identity)
            resp = jsonify({'access_token': access_token})
            set_access_cookies(resp, access_token)
            resp.status_code = 200
            return resp
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            return {'message': 'Token refresh failed'}, 401

@api.route('/me')
class Me(Resource):
    @api.doc('Get current user profile')
    @api.marshal_with(profile_model, code=200)
    @api.response(401, 'Not authenticated')
    @jwt_required()
    def get(self):
        """Get current user profile"""
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            
            if user:
                try:
                    av = user.avatar_url or (user.preferences or {}).get('avatarUrl') or (user.preferences or {}).get('avatar_url')
                except Exception:
                    av = None
                return {
                    'email': user.email,
                    'username': user.username,
                    'full_name': user.full_name,
                    'avatar_url': av,
                    'createdAt': user.created_at.isoformat() if hasattr(user, 'created_at') and user.created_at else None,
                    'starting_balance': user.starting_balance,
                    'current_balance': user.current_balance,
                    'pnl': user.current_balance - user.starting_balance if user.starting_balance else 0.0,
                    'pnl_percent': ((user.current_balance - user.starting_balance) / user.starting_balance * 100.0) if user.starting_balance else 0.0,
                }, 200
            else:
                return {'message': 'User not found'}, 404
        except Exception as e:
            logger.error(f"Profile retrieval error: {e}")
            return {'message': 'Failed to retrieve profile'}, 500

@api.route('/profile')
class Profile(Resource):
    @api.doc('Get user profile')
    @api.marshal_with(profile_model, code=200)
    @api.response(401, 'Not authenticated')
    @api.response(404, 'User not found')
    @jwt_required()
    def get(self):
        """Get user profile"""
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            
            if user:
                try:
                    av = user.avatar_url or (user.preferences or {}).get('avatarUrl') or (user.preferences or {}).get('avatar_url')
                except Exception:
                    av = None
                return {
                    'email': user.email,
                    'username': user.username,
                    'full_name': user.full_name,
                    'avatar_url': av,
                    'createdAt': user.created_at.isoformat() if hasattr(user, 'created_at') and user.created_at else None
                }, 200
            else:
                return {'message': 'User not found'}, 404
        except Exception as e:
            logger.error(f"Profile retrieval error: {e}")
            return {'message': 'Failed to retrieve profile'}, 500

    @api.doc('Update user profile')
    @api.expect(api.model('UpdateProfile', {
        'full_name': fields.String(required=False, description='Full name'),
        'username': fields.String(required=False, description='Username')
    }))
    @api.response(200, 'Profile updated')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    def put(self):
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return {'message': 'User not found'}, 404
            data = request.get_json(silent=True) or {}
            fn = (data.get('full_name') or '').strip()
            if fn:
                user.full_name = fn
            un = (data.get('username') or '').strip()
            if un:
                existing = User.query.filter(User.username == un, User.id != user.id).first()
                if existing:
                    return {'message': 'Username already exists'}, 400
                user.username = un
            db.session.commit()
            try:
                av = user.avatar_url or (user.preferences or {}).get('avatarUrl') or (user.preferences or {}).get('avatar_url')
            except Exception:
                av = None
            return {
                'email': user.email,
                'username': user.username,
                'full_name': user.full_name,
                'avatar_url': av,
                'createdAt': user.created_at.isoformat() if hasattr(user, 'created_at') and user.created_at else None
            }, 200
        except Exception as e:
            logger.error(f"Profile update error: {e}")
            return {'message': 'Failed to update profile'}, 500

@api.route('/change-password')
class ChangePassword(Resource):
    @api.doc('Change user password')
    @api.expect(api.model('ChangePassword', {
        'current_password': fields.String(required=True, description='Current password'),
        'new_password': fields.String(required=True, description='New password')
    }))
    @api.response(200, 'Password changed successfully')
    @api.response(400, 'Invalid current password')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    def post(self):
        """Change user password"""
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            data = request.get_json()
            
            if not user or not verify_password(data['current_password'], user.password_hash):
                return {'message': 'Invalid current password'}, 400
            
            user.password_hash = hash_password(data['new_password'])
            db.session.commit()
            
            logger.info(f"Password changed for user: {user.username}")
            
            return {'message': 'Password changed successfully'}, 200
        except Exception as e:
            logger.error(f"Password change error: {e}")
            return {'message': 'Failed to change password'}, 500

@api.route('/reset-portfolio')
class ResetPortfolio(Resource):
    @api.doc('Reset user portfolio')
    @api.response(200, 'Portfolio reset successfully')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    def post(self):
        """Reset user's portfolio"""
        try:
            user_id = get_jwt_identity()
            # Logic to reset portfolio would go here
            # This is just a placeholder
            
            logger.info(f"Portfolio reset for user: {user_id}")
            
            return {'message': 'Portfolio reset successfully'}, 200
        except Exception as e:
            logger.error(f"Portfolio reset error: {e}")
            return {'message': 'Failed to reset portfolio'}, 500

@api.route('/preferences')
class Preferences(Resource):
    @api.doc('Get user preferences')
    @jwt_required()
    def get(self):
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return {'message': 'User not found'}, 404
            return {'preferences': user.preferences or {}}, 200
        except Exception as e:
            logger.error(f"Preferences get error: {e}")
            return {'message': 'Failed to get preferences'}, 500

    @api.doc('Update user preferences')
    @jwt_required()
    def put(self):
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return {'message': 'User not found'}, 404
            data = request.get_json() or {}
            prefs = data.get('preferences') or {}
            if not isinstance(prefs, dict):
                return {'message': 'Invalid preferences'}, 400
            merged = dict(user.preferences or {})
            merged.update(prefs)
            user.preferences = merged
            db.session.commit()
            return {'preferences': user.preferences}, 200
        except Exception as e:
            logger.error(f"Preferences update error: {e}")
            return {'message': 'Failed to update preferences'}, 500

@api.route('/avatar')
class Avatar(Resource):
    @api.doc('Upload user avatar')
    @api.response(200, 'Avatar uploaded')
    @api.response(400, 'Invalid image')
    @api.response(401, 'Not authenticated')
    @jwt_required()
    def post(self):
        try:
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return {'message': 'User not found'}, 404
            file = None
            if 'avatar' in request.files:
                file = request.files['avatar']
            elif 'file' in request.files:
                file = request.files['file']
            if not file or not getattr(file, 'filename', ''):
                return {'message': 'No file provided'}, 400
            fname = secure_filename(file.filename)
            ext = os.path.splitext(fname)[1].lower()
            allowed = {'.png', '.jpg', '.jpeg', '.webp'}
            if ext not in allowed:
                return {'message': 'Unsupported file type'}, 400
            max_bytes = 2 * 1024 * 1024
            file.stream.seek(0, os.SEEK_END)
            size = file.stream.tell()
            file.stream.seek(0)
            if size > max_bytes:
                return {'message': 'File too large'}, 400
            root = current_app.root_path
            up_dir = os.path.join(root, 'static', 'uploads', 'avatars')
            os.makedirs(up_dir, exist_ok=True)
            out_name = f"{user.id}{ext}"
            out_path = os.path.join(up_dir, out_name)
            file.save(out_path)
            prefs = dict(user.preferences or {})
            rel_url = f"/static/uploads/avatars/{out_name}"
            prefs['avatarUrl'] = rel_url
            prefs['avatar_url'] = rel_url
            user.preferences = prefs
            try:
                user.avatar_url = rel_url
            except Exception:
                pass
            db.session.commit()
            return {'avatar_url': rel_url}, 200
        except Exception as e:
            logger.error(f"Avatar upload error: {e}")
            return {'message': 'Failed to upload avatar'}, 500

@api.route('/logout')
class Logout(Resource):
    @api.doc('Logout user and clear refresh cookie')
    def post(self):
        try:
            resp = jsonify({'message': 'Logged out'})
            unset_jwt_cookies(resp)
            resp.status_code = 200
            return resp
        except Exception as e:
            logger.error(f"Logout error: {e}")
            return {'message': 'Logout failed'}, 500

# Import this blueprint in your main app to register the routes
