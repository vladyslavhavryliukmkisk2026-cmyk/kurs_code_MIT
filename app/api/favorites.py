import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.catalog import Catalog
from app.auth import Workspace
from app.db import Database, database
from app.models import FavoriteItem, RecipeReference, RecipeSummary
from app.services.recipes import own_detail


router = APIRouter(prefix="/favorites", tags=["Обране"])
DB = Annotated[Database, Depends(database)]


def favorite(row: sqlite3.Row) -> FavoriteItem:
    return FavoriteItem(
        id=row["id"],
        recipe=RecipeSummary(
            id=row["recipe_id"], source=row["source"], title=row["title"],
            image=row["image"], category=row["category"], area=row["area"],
        ),
    )


@router.get("", response_model=list[FavoriteItem], summary="Перелік обраних рецептів")
def list_favorites(workspace: Workspace, db: DB):
    with db.connection() as conn:
        return [favorite(row) for row in conn.execute(
            "SELECT * FROM favorites WHERE workspace_id = ? ORDER BY id DESC", (workspace,)
        )]


@router.post("", response_model=FavoriteItem, status_code=201, summary="Додати рецепт в обране")
def add_favorite(payload: RecipeReference, workspace: Workspace, db: DB, catalog: Catalog):
    detail = catalog.detail(payload.recipe_id) if payload.source == "external" else None
    try:
        with db.connection(write=True) as conn:
            if detail is None:
                detail = own_detail(conn, workspace, int(payload.recipe_id))
            result = conn.execute(
                "INSERT INTO favorites(workspace_id, source, recipe_id, title, image, category, area) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (workspace, detail.source, detail.id, detail.title, detail.image,
                 detail.category, detail.area),
            )
            row = conn.execute("SELECT * FROM favorites WHERE id = ?", (result.lastrowid,)).fetchone()
            return favorite(row)
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Рецепт уже в обраному") from error


@router.delete("/{favorite_id}", status_code=204, summary="Видалити рецепт з обраного")
def remove_favorite(favorite_id: int, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        result = conn.execute(
            "DELETE FROM favorites WHERE id = ? AND workspace_id = ?", (favorite_id, workspace)
        )
        if not result.rowcount:
            raise HTTPException(404, "Рецепт в обраному не знайдено")
    return Response(status_code=204)
