import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.auth import Workspace
from app.db import Database, database
from app.models import PantryCreate, PantryItem, PantryUpdate
from app.services.ingredients import normalize_name


router = APIRouter(prefix="/pantry", tags=["Мої продукти"])
DB = Annotated[Database, Depends(database)]


@router.get("", response_model=list[PantryItem], summary="Перелік продуктів")
def list_pantry(workspace: Workspace, db: DB):
    with db.connection() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT id, ingredient, quantity, unit FROM pantry_items "
            "WHERE workspace_id = ? ORDER BY ingredient COLLATE NOCASE, id",
            (workspace,),
        )]


@router.post("", response_model=PantryItem, status_code=201, summary="Додати продукт")
def add_pantry(payload: PantryCreate, workspace: Workspace, db: DB):
    try:
        with db.connection(write=True) as conn:
            result = conn.execute(
                "INSERT INTO pantry_items(workspace_id, ingredient, normalized, quantity, unit) "
                "VALUES (?, ?, ?, ?, ?)",
                (workspace, payload.ingredient, normalize_name(payload.ingredient),
                 payload.quantity, payload.unit),
            )
            return {"id": result.lastrowid, **payload.model_dump()}
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Цей продукт уже є у списку") from error


@router.patch("/{item_id}", response_model=PantryItem, summary="Змінити продукт")
def update_pantry(item_id: int, payload: PantryUpdate, workspace: Workspace, db: DB):
    try:
        with db.connection(write=True) as conn:
            row = conn.execute(
                "SELECT id, ingredient, quantity, unit FROM pantry_items "
                "WHERE id = ? AND workspace_id = ?",
                (item_id, workspace),
            ).fetchone()
            if row is None:
                raise HTTPException(404, "Продукт не знайдено")
            item = dict(row) | payload.model_dump(exclude_unset=True)
            conn.execute(
                "UPDATE pantry_items SET ingredient = ?, normalized = ?, quantity = ?, unit = ? "
                "WHERE id = ? AND workspace_id = ?",
                (item["ingredient"], normalize_name(item["ingredient"]), item["quantity"],
                 item["unit"], item_id, workspace),
            )
            return item
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Цей продукт уже є у списку") from error


@router.delete("/{item_id}", status_code=204, summary="Видалити продукт")
def remove_pantry(item_id: int, workspace: Workspace, db: DB):
    with db.connection(write=True) as conn:
        result = conn.execute(
            "DELETE FROM pantry_items WHERE id = ? AND workspace_id = ?",
            (item_id, workspace),
        )
        if not result.rowcount:
            raise HTTPException(404, "Продукт не знайдено")
    return Response(status_code=204)
