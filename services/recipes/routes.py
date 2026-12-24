from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from services.recipes.auth import protected
from services.recipes.models import Recipe

recipes_bp = Blueprint("recipes", __name__)

TITLE_TAKEN = {"error": "a recipe with that title already exists"}


def recipe_to_dict(r):
    return {
        "id": r.id,
        "title": r.title,
        "ingredients": r.ingredients,
        "instructions": r.instructions,
        "is_public": bool(r.is_public),
    }


def can_change(recipe):
    return recipe.owner_id == g.user_id or g.role == "admin"


@recipes_bp.get("/recipes/health")
def health():
    return jsonify({"status": "ok"})


@recipes_bp.get("/recipes")
@protected
def list_recipes():
    recipes = db.session.scalars(
        db.select(Recipe).filter_by(owner_id=g.user_id).order_by(Recipe.id)
    )
    return jsonify([recipe_to_dict(r) for r in recipes])


@recipes_bp.get("/recipes/<int:recipe_id>")
@protected
def get_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)
    if recipe is None or not (recipe.is_public or can_change(recipe)):
        return jsonify({"error": "recipe not found"}), 404
    return jsonify(recipe_to_dict(recipe))


@recipes_bp.post("/recipes")
@protected
def create_recipe():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    if not data.get("title") or not data.get("ingredients"):
        return jsonify({"error": "title and ingredients are required"}), 400
    recipe = Recipe(
        title=data["title"],
        ingredients=data["ingredients"],
        instructions=data.get("instructions", ""),
        is_public=1 if data.get("is_public", True) else 0,
        owner_id=g.user_id,
    )
    db.session.add(recipe)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(TITLE_TAKEN), 409
    return jsonify(recipe_to_dict(recipe)), 201


@recipes_bp.patch("/recipes/<int:recipe_id>")
@protected
def update_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)
    if recipe is None:
        return jsonify({"error": "recipe not found"}), 404
    if not can_change(recipe):
        return jsonify({"error": "you can only edit your own recipes"}), 403
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400
    fields = [f for f in ("title", "ingredients", "instructions") if f in data]
    if not fields and "is_public" not in data:
        return jsonify({"error": "nothing to update"}), 400
    for field in fields:
        setattr(recipe, field, data[field])
    if "is_public" in data:
        recipe.is_public = 1 if data["is_public"] else 0
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(TITLE_TAKEN), 409
    return jsonify(recipe_to_dict(recipe))


@recipes_bp.delete("/recipes/<int:recipe_id>")
@protected
def delete_recipe(recipe_id):
    recipe = db.session.get(Recipe, recipe_id)
    if recipe is None:
        return jsonify({"error": "recipe not found"}), 404
    if not can_change(recipe):
        return jsonify({"error": "you can only delete your own recipes"}), 403
    db.session.delete(recipe)
    db.session.commit()
    return "", 204