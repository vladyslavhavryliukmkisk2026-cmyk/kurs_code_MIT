from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from app.auth import Workspace
from app.models import IngredientOption, RecipeDetail, RecipeSummary
from app.services.mealdb import MealDB


router = APIRouter(prefix="/catalog", tags=["Каталог TheMealDB"])


def mealdb(request: Request) -> MealDB:
    return request.app.state.mealdb


Catalog = Annotated[MealDB, Depends(mealdb)]


@router.get("/ingredients", response_model=list[IngredientOption], summary="Пошук інгредієнтів")
def search_ingredients(
    workspace: Workspace,
    catalog: Catalog,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
):
    return catalog.ingredients(q.strip(), limit)


@router.get("/recipes", response_model=list[RecipeSummary], summary="Пошук рецептів")
def search_recipes(
    workspace: Workspace,
    catalog: Catalog,
    name: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    ingredient: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
):
    name = name.strip() if name else None
    ingredient = ingredient.strip() if ingredient else None
    if bool(name) == bool(ingredient):
        raise HTTPException(422, "Вкажіть назву страви або один інгредієнт")
    return catalog.search_name(name) if name else catalog.search_ingredient(ingredient)


@router.get("/recipes/{recipe_id}", response_model=RecipeDetail, summary="Деталі рецепта")
def recipe_detail(
    recipe_id: Annotated[str, Path(pattern=r"^[0-9]{1,12}$")],
    workspace: Workspace,
    catalog: Catalog,
):
    return catalog.detail(recipe_id)
