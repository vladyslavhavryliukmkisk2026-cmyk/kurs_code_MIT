from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from app.auth import Workspace
from app.db import Database, database
from app.models import RecipeCreate, RecipeDetail, RecipeSummary, RecipeUpdate
from app.services.recipes import own_detail, own_recipe_data, own_summary, replace_ingredients


router = APIRouter(prefix="/recipes", tags=["Власні рецепти"])
DB = Annotated[Database, Depends(database)]
RecipeId = Annotated[int, Path(ge=1)]


@router.get("", response_model=list[RecipeSummary], summary="Перелік власних рецептів")
def list_recipes(workspace: Workspace, db: DB):
    with db.connection() as conn:
        return [own_summary(row) for row in conn.execute(
            "SELECT * FROM recipes WHERE workspace_id = ? ORDER BY id DESC", (workspace,)
        )]


@router.post("", response_model=RecipeDetail, status_code=201, summary="Створити рецепт")
def create_recipe(payload: RecipeCreate, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        result = conn.execute(
            "INSERT INTO recipes(workspace_id, title, instructions, image, category, area) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (workspace, payload.title, payload.instructions, payload.image,
             payload.category, payload.area),
        )
        replace_ingredients(conn, result.lastrowid, payload.ingredients)
        return own_detail(conn, workspace, result.lastrowid)


@router.get("/{recipe_id}", response_model=RecipeDetail, summary="Переглянути власний рецепт")
def get_recipe(recipe_id: RecipeId, workspace: Workspace, db: DB):
    with db.connection() as conn:
        return own_detail(conn, workspace, recipe_id)


@router.patch("/{recipe_id}", response_model=RecipeDetail, summary="Редагувати власний рецепт")
def update_recipe(recipe_id: RecipeId, payload: RecipeUpdate, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        existing = own_recipe_data(own_detail(conn, workspace, recipe_id))
        recipe = RecipeCreate.model_validate(
            existing.model_dump() | payload.model_dump(exclude_unset=True)
        )
        conn.execute(
            "UPDATE recipes SET title = ?, instructions = ?, image = ?, category = ?, area = ? "
            "WHERE id = ? AND workspace_id = ?",
            (recipe.title, recipe.instructions, recipe.image, recipe.category, recipe.area,
             recipe_id, workspace),
        )
        conn.execute(
            "UPDATE favorites SET title = ?, image = ?, category = ?, area = ? "
            "WHERE workspace_id = ? AND source = 'own' AND recipe_id = ?",
            (recipe.title, recipe.image, recipe.category, recipe.area, workspace, str(recipe_id)),
        )
        if "ingredients" in payload.model_fields_set:
            replace_ingredients(conn, recipe_id, recipe.ingredients)
        return own_detail(conn, workspace, recipe_id)


@router.delete("/{recipe_id}", status_code=204, summary="Видалити власний рецепт")
def delete_recipe(recipe_id: RecipeId, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        own_detail(conn, workspace, recipe_id)
        conn.execute(
            "DELETE FROM favorites WHERE workspace_id = ? AND source = 'own' AND recipe_id = ?",
            (workspace, str(recipe_id)),
        )
        conn.execute(
            "DELETE FROM recipes WHERE id = ? AND workspace_id = ?", (recipe_id, workspace)
        )
    return Response(status_code=204)
