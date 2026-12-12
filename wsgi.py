import os
import sqlite3
import datetime
from datetime import timedelta
from functools import wraps

import jwt
from flask import Blueprint, Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db  # NEW

DATABASE = "recipes.db"

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set. Set it before starting the app.")

bp = Blueprint("main", __name__)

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
            return jsonify({"error": "authentication token has expired, please log in again"}), 401
        except jwt.PyJWTError:
            return jsonify({"error": "invalid authentication token"}), 401

        g.user_id = int(payload["sub"])
        g.role = payload.get("role", "user")
        return f(*args, **kwargs)
    return wrapper

@bp.post("/register")
def register():
    ...

@bp.post("/login")
def login():
    ...

@bp.get("/recipes")

@token_required

def list_recipes():
    ...


def create_app():
    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///recipes.db"
    
    db.init_app(app)          # wire SQLAlchemy
    app.register_blueprint(bp)

    app.teardown_appcontext(close_db)  # only if close_db is defined above

    return app
# ... your get_db / teardown / init_users_table / routes stay below, using @app as before

def hash_password(plaintext_password: str) -> str:
    return generate_password_hash(plaintext_password)


def verify_password(stored_hash: str, candidate_password: str) -> bool:
    return check_password_hash(stored_hash, candidate_password)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# --- Week 8: users table -------------------------------------------------

def init_users_table():
    """Create the users table if it doesn't exist yet."""
    with app.app_context():
        db = get_db()
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
            """
        )
        db.commit()


init_users_table()


def read_credentials():
    """Return (username, password) or None if the body is missing/invalid."""
    print("DEBUG raw data:", request.data)
    data = request.get_json(silent=True) or {}
    print("DEBUG parsed json:", data)
    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    username = username.strip()
    if not username or not password:
        return None
    return username, password

# --- Week 8: auth routes -------------------------------------------------

@app.post("/register")
def register():
    creds = read_credentials()
    if creds is None:
        return jsonify({"error": "username and password are required"}), 400
    username, password = creds
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "username already taken"}), 409
    return jsonify({"id": cur.lastrowid, "username": username}), 201


@app.post("/login")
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

    # Credentials are valid: issue a signed JWT
    user_id = row["id"]
    now = datetime.datetime.utcnow()
    exp = now + timedelta(hours=1)

    payload = {
    "sub": str(user_id),
    "username": row["username"],
    "role": row["role"],
    "exp": int(exp.timestamp()),
}

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")


    return jsonify({
        "message": "login successful",
        "username": row["username"],
        "token": token,
    })


# --- Recipes (unchanged) -------------------------------------------------

def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


@app.get("/")
def hello():
    return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})


@app.get("/recipes")
def list_recipes():
    rows = get_db().execute("SELECT * FROM recipes ORDER BY id").fetchall()
    return jsonify([recipe_to_dict(r) for r in rows])


@app.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    return jsonify(recipe_to_dict(row))


@app.post("/recipes")
def create_recipe():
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
        return jsonify({
            "error": "invalid authentication token"
        }), 401

    user_id = payload["user_id"]  # use whatever key your login route puts in the token

    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    if not data.get("title") or not data.get("ingredients"):
        return jsonify({"error": "title and ingredients are required"}), 400
    payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    user_id = int(payload["sub"])
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO recipes (title, ingredients, instructions, is_public, owner_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                data["title"],
                data["ingredients"],
                data.get("instructions", ""),
                1 if data.get("is_public", True) else 0,
                user_id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201

@app.patch("/recipes/<int:recipe_id>")
def update_recipe(recipe_id):
    # 1–2. Verify the token and get user_id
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

    user_id = int(payload["sub"])

    # 3–5. Check the recipe exists and belongs to this user
    db = get_db()
    existing = db.execute(
        "SELECT owner_id FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    role = payload.get("role", "user")

    if existing is None:
        return jsonify({"error": "recipe not found"}), 404
    
    if existing["owner_id"] != user_id and role != "admin":
        return jsonify({"error": "you can only edit your own recipes"}), 403

    # 6. Your original update logic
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
        db.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?", values
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    return jsonify(recipe_to_dict(row))
@app.delete("/recipes/<int:recipe_id>")
@token_required
def delete_recipe(recipe_id):
    db = get_db()

    existing = db.execute(
        "SELECT owner_id FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if existing is None:
        return jsonify({"error": "recipe not found"}), 404

    if existing["owner_id"] != g.user_id and g.role != "admin":
        return jsonify({"error": "you can only delete your own recipes"}), 403

    db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()
    return "", 204

if __name__ == "__main__":
    app.run(debug=True)