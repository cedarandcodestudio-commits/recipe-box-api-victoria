import asyncio

import httpx
from flask import Flask, jsonify, request

from .config import GatewayConfig

UPSTREAM_TIMEOUT = 5.0  # seconds, applied to each call separately


async def fetch_json(client, url, headers):
    """Return (status, data). Data is None unless the call fully succeeded."""
    try:
        resp = await client.get(url, headers=headers, timeout=UPSTREAM_TIMEOUT)
        return resp.status_code, (resp.json() if resp.status_code == 200 else None)
    except (httpx.HTTPError, ValueError):
        return None, None


def create_app():
    app = Flask(__name__)
    app.config.from_object(GatewayConfig)

    if not app.config["INTERNAL_SERVICE_TOKEN"]:
        raise RuntimeError("INTERNAL_SERVICE_TOKEN is not set. Set it before starting the app.")

    @app.get("/health")
    async def health():
        return jsonify({
            "status": "ok",
            "service": "gateway",
            "users_url": app.config["USERS_SERVICE_URL"],
            "recipes_url": app.config["RECIPES_SERVICE_URL"],
        }), 200

    @app.post("/login")
    async def login():
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    app.config["USERS_SERVICE_URL"] + "/login",
                    json=request.get_json(silent=True) or {},
                    timeout=UPSTREAM_TIMEOUT,
                )
        except httpx.HTTPError:
            return jsonify({"error": "users service unavailable"}), 503

        return (resp.text, resp.status_code, {"Content-Type": "application/json"})

    @app.get("/me")
    async def me():
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "missing or invalid Authorization header"}), 401

        user_headers = {"Authorization": auth_header}
        recipe_headers = {
            "Authorization": auth_header,
            "X-Internal-Service-Token": app.config["INTERNAL_SERVICE_TOKEN"],
        }

        async with httpx.AsyncClient() as client:
            (user_status, user_data), (recipes_status, recipes_data) = await asyncio.gather(
                fetch_json(client, app.config["USERS_SERVICE_URL"] + "/me", user_headers),
                fetch_json(client, app.config["RECIPES_SERVICE_URL"] + "/recipes", recipe_headers),
            )

        # A rejected token is a login problem, not a partial response
        if 401 in (user_status, recipes_status):
            return jsonify({"error": "invalid or missing user token"}), 401

        missing = []
        if user_data is None:
            missing.append("user")
        if recipes_data is None:
            missing.append("recipes")

        body = {
            "user": user_data,
            "recipes": recipes_data,
            "partial": bool(missing),
            "missing": missing,
        }
        return jsonify(body), (503 if len(missing) == 2 else 200)

    return app