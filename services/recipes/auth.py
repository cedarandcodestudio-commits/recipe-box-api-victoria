import hmac
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

SERVICE_TOKEN_HEADER = "X-Internal-Service-Token"


def has_valid_service_token():
    sent = request.headers.get(SERVICE_TOKEN_HEADER, "")
    expected = current_app.config["INTERNAL_SERVICE_TOKEN"]
    return hmac.compare_digest(sent.encode(), expected.encode())


def get_user_claims():
    """Return the verified JWT claims, or None if missing/invalid/expired."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        return jwt.decode(
            header[len("Bearer "):].strip(),
            current_app.config["JWT_SECRET"],
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError:
        return None


def protected(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        claims = get_user_claims()
        if claims is None:
            return jsonify({"error": "invalid or missing user token"}), 401
        if not has_valid_service_token():
            return jsonify({"error": "caller not allowed"}), 403
        g.user_id = int(claims["sub"])
        g.role = claims.get("role", "user")
        return f(*args, **kwargs)
    return wrapper