import os


class GatewayConfig:
    USERS_SERVICE_URL = os.getenv("USERS_SERVICE_URL", "http://127.0.0.1:5001")
    RECIPES_SERVICE_URL = os.getenv("RECIPES_SERVICE_URL", "http://127.0.0.1:5002")
    INTERNAL_SERVICE_TOKEN = os.getenv("INTERNAL_SERVICE_TOKEN")