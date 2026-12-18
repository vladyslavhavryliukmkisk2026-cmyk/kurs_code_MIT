import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.catalog import Catalog
from app.auth import Workspace
from app.db import Database, database
from app.models import RecipeReference, ShoppingCreate, ShoppingFromRecipe, ShoppingItem, ShoppingUpdate
from app.services.ingredients import normalize_name
from app.services.recipes import own_detail
from app.services.recommendations import match_ingredients


router = APIRouter(prefix="/shopping-list", tags=["Список покупок"])
DB = Annotated[Database, Depends(database)]


FIELDS = "id, ingredient, quantity, unit, measure, purchased"


def get_item(conn: sqlite3.Connection, workspace: str, item_id: int) -> dict:
    row = conn.execute(
        f"SELECT {FIELDS} FROM shopping_items WHERE id = ? AND workspace_id = ?",
        (item_id, workspace),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Запис не знайдено")
    return dict(row)


def add_or_reactivate(conn: sqlite3.Connection, workspace: str, payload: ShoppingCreate):
    normalized = normalize_name(payload.ingredient)
    row = conn.execute(
        "SELECT id, purchased FROM shopping_items WHERE workspace_id = ? AND normalized = ?",
        (workspace, normalized),
    ).fetchone()
    if row is not None:
        if not row["purchased"]:
            return None
        item_id = row["id"]
        conn.execute(
            "UPDATE shopping_items SET ingredient = ?, quantity = ?, unit = ?, measure = ?, "
            "purchased = 0 WHERE id = ? AND workspace_id = ?",
            (payload.ingredient, payload.quantity, payload.unit, payload.measure, item_id, workspace),
        )
    else:
        result = conn.execute(
            "INSERT INTO shopping_items(workspace_id, ingredient, normalized, quantity, unit, measure) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (workspace, payload.ingredient, normalized, payload.quantity, payload.unit, payload.measure),
        )
        item_id = result.lastrowid
    return get_item(conn, workspace, item_id)


@router.get("", response_model=list[ShoppingItem], summary="Переглянути список покупок")
def list_shopping(workspace: Workspace, db: DB):
    with db.connection() as conn:
        return [dict(row) for row in conn.execute(
            f"SELECT {FIELDS} FROM shopping_items WHERE workspace_id = ? ORDER BY purchased, id",
            (workspace,),
        )]


@router.post("", response_model=ShoppingItem, status_code=201, summary="Додати продукт для покупки")
def add_shopping(payload: ShoppingCreate, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        item = add_or_reactivate(conn, workspace, payload)
        if item is None:
            raise HTTPException(409, "Продукт уже є у списку покупок")
        return item


@router.post(
    "/from-recipe", response_model=ShoppingFromRecipe,
    summary="Додати відсутні інгредієнти за рецептом",
)
def from_recipe(payload: RecipeReference, workspace: Workspace, db: DB, catalog: Catalog):
    detail = catalog.detail(payload.recipe_id) if payload.source == "external" else None
    with db.connection(write=True) as conn:
        if detail is None:
            detail = own_detail(conn, workspace, int(payload.recipe_id))
        pantry = {row["normalized"] for row in conn.execute(
            "SELECT normalized FROM pantry_items WHERE workspace_id = ?", (workspace,)
        )}
        _, missing = match_ingredients(detail.ingredients, pantry)
        added = []
        skipped = []
        for ingredient in missing:
            item = add_or_reactivate(
                conn, workspace,
                ShoppingCreate(ingredient=ingredient.name, measure=ingredient.measure or None),
            )
            if item is None:
                skipped.append(ingredient.name)
            else:
                added.append(item)
        return {"added": added, "skipped": skipped}


@router.patch("/{item_id}", response_model=ShoppingItem, summary="Оновити запис про покупку")
def update_shopping(item_id: int, payload: ShoppingUpdate, workspace: Workspace, db: DB):
    try:
        with db.connection(write=True) as conn:
            item = get_item(conn, workspace, item_id) | payload.model_dump(exclude_unset=True)
            conn.execute(
                "UPDATE shopping_items SET ingredient = ?, normalized = ?, quantity = ?, "
                "unit = ?, measure = ?, purchased = ? WHERE id = ? AND workspace_id = ?",
                (item["ingredient"], normalize_name(item["ingredient"]), item["quantity"],
                 item["unit"], item["measure"], item["purchased"], item_id, workspace),
            )
            return item
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Продукт уже є у списку покупок") from error


@router.delete("/{item_id}", status_code=204, summary="Видалити запис зі списку покупок")
def delete_shopping(item_id: int, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        result = conn.execute(
            "DELETE FROM shopping_items WHERE id = ? AND workspace_id = ?",
            (item_id, workspace),
        )
        if not result.rowcount:
            raise HTTPException(404, "Запис не знайдено")
    return Response(status_code=204)
