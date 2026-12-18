from app.models import RecipeDetail, RecipeIngredient, RecipeRecommendation, RecipeSummary
from app.services.ingredients import normalize_name


def match_ingredients(
    ingredients: list[RecipeIngredient], pantry: set[str]
) -> tuple[list[RecipeIngredient], list[RecipeIngredient]]:
    available = []
    missing = []
    seen = set()
    for ingredient in ingredients:
        name = normalize_name(ingredient.name)
        if not name or name in seen:
            continue
        seen.add(name)
        (available if name in pantry else missing).append(ingredient)
    return available, missing


def rank_recipes(
    recipes: list[RecipeDetail], pantry: set[str]
) -> list[RecipeRecommendation]:
    ranked = []
    for recipe in recipes:
        available, missing = match_ingredients(recipe.ingredients, pantry)
        total = len(available) + len(missing)
        if not total or not available:
            continue
        ranked.append(RecipeRecommendation(
            recipe=RecipeSummary(**recipe.model_dump()),
            available=available,
            missing=missing,
            match_percent=round(100 * len(available) / total),
        ))
    return sorted(
        ranked,
        key=lambda item: (-item.match_percent, -len(item.available), item.recipe.title.casefold()),
    )
