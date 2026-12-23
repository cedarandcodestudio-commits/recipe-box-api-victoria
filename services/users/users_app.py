import os

from flask import Flask
from flask_migrate import Migrate
from app.extensions import db
from services.users.models import User
from services.users.routes import users_bp

migrate = Migrate()


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"

    jwt_secret = os.getenv("JWT_SECRET")
    if not jwt_secret:
        raise RuntimeError("JWT_SECRET is not set. Set it before starting the app.")
    app.config["JWT_SECRET"] = jwt_secret

    db.init_app(app)
    migrate.init_app(app, db, directory="services/users/migrations")

    app.register_blueprint(users_bp)

    return app