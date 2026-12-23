from flask import Flask
from app.extensions import db


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"

    db.init_app(app)

    # users blueprint (/register, /login) gets registered here next

    return app