from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator


IngredientName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Unit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Quantity = Annotated[float, Field(gt=0, le=1_000_000, allow_inf_nan=False)]
RecipeSource = Literal["external", "own"]


class PantryCreate(BaseModel):
    ingredient: IngredientName
    quantity: Quantity | None = None
    unit: Unit | None = None


class PantryUpdate(BaseModel):
    ingredient: IngredientName | None = None
    quantity: Quantity | None = None
    unit: Unit | None = None

    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("Вкажіть поле для оновлення")
        if "ingredient" in self.model_fields_set and self.ingredient is None:
            raise ValueError("Назва інгредієнта обов’язкова")
        return self


class PantryItem(PantryCreate):
    id: int


class IngredientOption(BaseModel):
    name: str


class RecipeIngredient(BaseModel):
    name: IngredientName
    measure: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""


class RecipeSummary(BaseModel):
    id: str
    source: RecipeSource = "external"
    title: str
    image: str | None = None
    category: str | None = None
    area: str | None = None


class RecipeDetail(RecipeSummary):
    instructions: str
    ingredients: list[RecipeIngredient]
    source_url: str | None = None


class RecipeRecommendation(BaseModel):
    recipe: RecipeSummary
    available: list[RecipeIngredient]
    missing: list[RecipeIngredient]
    match_percent: int
