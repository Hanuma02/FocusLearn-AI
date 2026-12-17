from functools import wraps
from flask import request, jsonify, session
from backend.database.models import User

def get_current_user():
    # 1. Check Flask session
    user_id = session.get("user_id")
    if user_id:
        return User.query.get(user_id)
        
    # 2. Check Authorization header (Bearer or custom token/id for API/Desktop)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        try:
            # Simple authenticated token mapping: user_id:signature or plain id in development
            if ":" in token:
                uid = int(token.split(":")[0])
            else:
                uid = int(token)
            return User.query.get(uid)
        except Exception:
            return None
            
    # 3. Check X-User-ID header (useful for Electron/local desktop companion)
    custom_uid = request.headers.get("X-User-ID")
    if custom_uid:
        try:
            return User.query.get(int(custom_uid))
        except Exception:
            return None
            
    return None

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({
                "success": False,
                "error": "Authentication required",
                "code": "AUTH_REQUIRED"
            }), 401
        return f(user, *args, **kwargs)
    return decorated_function
