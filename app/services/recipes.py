import sqlite3

from fastapi import HTTPException

from app.models import RecipeCreate, RecipeDetail, RecipeIngredient, RecipeSummary


def own_summary(row: sqlite3.Row) -> RecipeSummary:
    return RecipeSummary(
        id=str(row["id"]), source="own", title=row["title"],
        image=row["image"], category=row["category"], area=row["area"],
    )


def own_detail(conn: sqlite3.Connection, workspace: str, recipe_id: int) -> RecipeDetail:
    row = conn.execute(
        "SELECT * FROM recipes WHERE workspace_id = ? AND id = ?",
        (workspace, recipe_id),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Рецепт не знайдено")
    ingredients = [
        RecipeIngredient(name=item["name"], measure=item["measure"])
        for item in conn.execute(
            "SELECT name, measure FROM recipe_ingredients WHERE recipe_id = ? ORDER BY position",
            (recipe_id,),
        )
    ]
    return RecipeDetail(
        **own_summary(row).model_dump(),
        instructions=row["instructions"],
        ingredients=ingredients,
    )


def replace_ingredients(
    conn: sqlite3.Connection, recipe_id: int, ingredients: list[RecipeIngredient]
) -> None:
    conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
    conn.executemany(
        "INSERT INTO recipe_ingredients(recipe_id, position, name, measure) VALUES (?, ?, ?, ?)",
        [(recipe_id, position, item.name, item.measure) for position, item in enumerate(ingredients)],
    )


def own_recipe_data(detail: RecipeDetail) -> RecipeCreate:
    return RecipeCreate(**detail.model_dump())
