from flask import Flask, app, jsonify
import httpx
from flask import Flask, jsonify, request
import asyncio
from .config import GatewayConfig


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
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                app.config["USERS_SERVICE_URL"] + "/login",
                json=request.get_json(silent=True) or {},
                timeout=5.0,  # per-call timeout
            )

        return (resp.text, resp.status_code, {"Content-Type": "application/json"})

    return app

@app.get("/me")
async def me():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return jsonify({"error": "missing or invalid Authorization header"}), 401

    token = auth_header.removeprefix("Bearer ").strip()

    async with httpx.AsyncClient() as client:
        users_task = client.get(
            app.config["USERS_SERVICE_URL"] + "/me",
            headers={"Authorization": f"Bearer {token}"},
            timeout=5.0,
        )
        recipes_task = client.get(
            app.config["RECIPES_SERVICE_URL"] + "/recipes",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Internal-Service-Token": app.config["INTERNAL_SERVICE_TOKEN"],
            },
            timeout=5.0,
        )

        users_resp, recipes_resp = await asyncio.gather(users_task, recipes_task)

    return jsonify({
        "user": users_resp.json(),
        "recipes": recipes_resp.json(),
    }), 200