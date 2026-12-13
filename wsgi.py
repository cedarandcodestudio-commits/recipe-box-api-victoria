"""Recipe Box API — BE104 course skeleton.

Week 8: users table, POST /register and POST /login, JWT auth.
Refactored into a create_app() factory + Blueprint.
"""

import os
import sqlite3
import datetime
from datetime import timedelta
from functools import wraps

import jwt
from flask import Blueprint, Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

DATABASE = "recipes.db"

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set. Set it before starting the app.")

bp = Blueprint("main", __name__)


# --- Database helpers ----------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_users_table():
    """Create the users table if it doesn't exist yet.
    Must be called inside an app context (create_app does this)."""
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
        """
    )
    conn.commit()


# --- Auth helpers --------------------------------------------------------

def hash_password(plaintext_password: str) -> str:
    return generate_password_hash(plaintext_password)


def verify_password(stored_hash: str, candidate_password: str) -> bool:
    return check_password_hash(stored_hash, candidate_password)


def token_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "authentication token required"}), 401

        token = auth_header[len("Bearer "):].strip()
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return jsonify({
                "error": "authentication token has expired, please log in again"
            }), 401
        except jwt.PyJWTError:
            return jsonify({"error": "invalid authentication token"}), 401

        g.user_id = int(payload["sub"])
        g.role = payload.get("role", "user")
        return f(*args, **kwargs)
    return wrapper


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


# --- Auth routes ---------------------------------------------------------

@bp.post("/register")
def register():
    creds = read_credentials()
    if creds is None:
        return jsonify({"error": "username and password are required"}), 400
    username, password = creds
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "username already taken"}), 409
    return jsonify({"id": cur.lastrowid, "username": username}), 201


@bp.post("/login")
def login():
    creds = read_credentials()
    if creds is None:
        return jsonify({"error": "username and password are required"}), 400
    username, password = creds
    row = get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    # Same 401 for "no such user" and "wrong password" so attackers
    # can't tell which usernames exist.
    if row is None or not verify_password(row["password_hash"], password):
        return jsonify({"error": "invalid username or password"}), 401

    now = datetime.datetime.now(datetime.timezone.utc)
    exp = now + timedelta(hours=1)
    # The users table may not have a role column yet; default to "user".
    role = row["role"] if "role" in row.keys() else "user"

    payload = {
        "sub": str(row["id"]),
        "username": row["username"],
        "role": role,
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

    return jsonify({
        "message": "login successful",
        "username": row["username"],
        "token": token,
    })


# --- Recipes -------------------------------------------------------------

def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


@bp.get("/")
def hello():
    return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})


@bp.get("/recipes")
def list_recipes():
    rows = get_db().execute("SELECT * FROM recipes ORDER BY id").fetchall()
    return jsonify([recipe_to_dict(r) for r in rows])


@bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    return jsonify(recipe_to_dict(row))


@bp.post("/recipes")
@token_required
def create_recipe():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    if not data.get("title") or not data.get("ingredients"):
        return jsonify({"error": "title and ingredients are required"}), 400

    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO recipes (title, ingredients, instructions, is_public, owner_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                data["title"],
                data["ingredients"],
                data.get("instructions", ""),
                1 if data.get("is_public", True) else 0,
                g.user_id,
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = conn.execute(
        "SELECT * FROM recipes WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201


@bp.patch("/recipes/<int:recipe_id>")
@token_required
def update_recipe(recipe_id):
    conn = get_db()
    existing = conn.execute(
        "SELECT owner_id FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if existing is None:
        return jsonify({"error": "recipe not found"}), 404
    if existing["owner_id"] != g.user_id and g.role != "admin":
        return jsonify({"error": "you can only edit your own recipes"}), 403

    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            fields.append(f"{column} = ?")
            values.append(data[column])
    if "is_public" in data:
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)
    if not fields:
        return jsonify({"error": "nothing to update"}), 400
    values.append(recipe_id)

    try:
        conn.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?", values
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = conn.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    return jsonify(recipe_to_dict(row))


@bp.delete("/recipes/<int:recipe_id>")
@token_required
def delete_recipe(recipe_id):
    conn = get_db()
    existing = conn.execute(
        "SELECT owner_id FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if existing is None:
        return jsonify({"error": "recipe not found"}), 404
    if existing["owner_id"] != g.user_id and g.role != "admin":
        return jsonify({"error": "you can only delete your own recipes"}), 403

    conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    conn.commit()
    return "", 204


# --- App factory ---------------------------------------------------------

def create_app():
    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///instance/recipe-box.sqlite"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    app.register_blueprint(bp)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_users_table()

    return app


if __name__ == "__main__":
    create_app().run(debug=True)