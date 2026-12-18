from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator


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


RecipeTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
RecipeTag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
ImageURL = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


def validate_image(value: str | None) -> str | None:
    if value is None:
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Дозволено лише HTTPS-адресу зображення")
    return value


class RecipeCreate(BaseModel):
    title: RecipeTitle
    instructions: Instructions
    ingredients: Annotated[list[RecipeIngredient], Field(min_length=1, max_length=50)]
    image: ImageURL | None = None
    category: RecipeTag | None = None
    area: RecipeTag | None = None

    _check_image = field_validator("image")(validate_image)


class RecipeUpdate(BaseModel):
    title: RecipeTitle | None = None
    instructions: Instructions | None = None
    ingredients: Annotated[list[RecipeIngredient], Field(min_length=1, max_length=50)] | None = None
    image: ImageURL | None = None
    category: RecipeTag | None = None
    area: RecipeTag | None = None

    _check_image = field_validator("image")(validate_image)

    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("Вкажіть поле для оновлення")
        for field in ("title", "instructions", "ingredients"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError("Назва, інгредієнти та інструкції обов’язкові")
        return self


class RecipeReference(BaseModel):
    source: RecipeSource
    recipe_id: Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,11}$")]


class FavoriteItem(BaseModel):
    id: int
    recipe: RecipeSummary


Measure = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class ShoppingCreate(PantryCreate):
    measure: Measure | None = None


class ShoppingUpdate(PantryUpdate):
    measure: Measure | None = None
    purchased: bool | None = None

    @model_validator(mode="after")
    def validate_purchase(self):
        if "purchased" in self.model_fields_set and self.purchased is None:
            raise ValueError("Вкажіть, чи придбано продукт")
        return self


class ShoppingItem(ShoppingCreate):
    id: int
    purchased: bool


class ShoppingFromRecipe(BaseModel):
    added: list[ShoppingItem]
    skipped: list[str]
