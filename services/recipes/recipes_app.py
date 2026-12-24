import os

from flask import Flask
from flask_migrate import Migrate

from app.extensions import db
from services.recipes.models import Recipe
from services.recipes.routes import recipes_bp

migrate = Migrate()


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///recipes_service.db"

    for name in ("JWT_SECRET", "INTERNAL_SERVICE_TOKEN"):
        value = os.getenv(name)
        if not value:
            raise RuntimeError(f"{name} is not set. Set it before starting the app.")
        app.config[name] = value

    db.init_app(app)
    migrate.init_app(app, db, directory="services/recipes/migrations")

    app.register_blueprint(recipes_bp)

    return app