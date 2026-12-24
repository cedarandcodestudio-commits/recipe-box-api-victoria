from datetime import datetime, timedelta, timezone

import jwt
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from services.users.models import User
from services.users.limits import limiter

users_bp = Blueprint("users", __name__)


def read_credentials():
    """Return (username, password) or None if the body is missing/invalid."""
    data = request.get_json(silent=True) or {}
    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    username = username.strip()
    if not username or not password:
        return None
    return username, password


@users_bp.post("/register")
@limiter.limit("5 per minute")
def register():
    creds = read_credentials()
    if creds is None:
        return jsonify({"error": "username and password are required"}), 400
    username, password = creds
    user = User(username=username, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "username already taken"}), 409
    return jsonify({"id": user.id, "username": user.username}), 201


@users_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    creds = read_credentials()
    if creds is None:
        return jsonify({"error": "username and password are required"}), 400
    username, password = creds
    user = db.session.execute(
        db.select(User).filter_by(username=username)
    ).scalar_one_or_none()
    # Same 401 for "no such user" and "wrong password" so attackers
    # can't tell which usernames exist.
    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "invalid username or password"}), 401

    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": "user",  # no role column yet, same default as before
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")

    return jsonify({
        "message": "login successful",
        "username": user.username,
        "token": token,
    })



@users_bp.get("/me")
def me():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return jsonify({"error": "invalid or missing user token"}), 401
    try:
        claims = jwt.decode(
            header[len("Bearer "):].strip(),
            current_app.config["JWT_SECRET"],
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError:
        return jsonify({"error": "invalid or missing user token"}), 401

    user = db.session.get(User, int(claims["sub"]))
    if user is None:
        return jsonify({"error": "user not found"}), 404
    return jsonify({"id": user.id, "username": user.username})