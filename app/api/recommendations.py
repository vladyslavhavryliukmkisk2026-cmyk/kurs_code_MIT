from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.catalog import Catalog
from app.auth import Workspace
from app.db import Database, database
from app.models import RecipeRecommendation
from app.services.ingredients import normalize_name
from app.services.recipes import own_detail
from app.services.recommendations import rank_recipes


router = APIRouter(tags=["Рекомендації"])
DB = Annotated[Database, Depends(database)]


@router.get(
    "/recommendations", response_model=list[RecipeRecommendation],
    summary="Підібрати страви за наявними продуктами",
)
def recommendations(
    workspace: Workspace,
    db: DB,
    catalog: Catalog,
    ingredient: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=15)] = 10,
):
    with db.connection() as conn:
        items = conn.execute(
            "SELECT ingredient, normalized FROM pantry_items WHERE workspace_id = ? ORDER BY id",
            (workspace,),
        ).fetchall()
        own_recipes = [
            own_detail(conn, workspace, row["id"])
            for row in conn.execute(
                "SELECT id FROM recipes WHERE workspace_id = ? ORDER BY id DESC", (workspace,)
            )
        ]
    if not items:
        return []
    pantry = {item["normalized"] for item in items}
    main_ingredient = normalize_name(ingredient) if ingredient else items[0]["normalized"]
    if main_ingredient not in pantry:
        raise HTTPException(422, "Виберіть продукт зі своїх запасів")

    candidates = catalog.search_ingredient(main_ingredient)[:limit]
    details = [
        recipe for recipe in own_recipes
        if any(normalize_name(item.name) == main_ingredient for item in recipe.ingredients)
    ]
    for recipe in candidates:
        try:
            details.append(catalog.detail(recipe.id))
        except HTTPException as error:
            if error.status_code != 404:
                raise
    return rank_recipes(details, pantry)[:limit]
