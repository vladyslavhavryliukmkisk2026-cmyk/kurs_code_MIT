import threading
import time
from collections import OrderedDict
from urllib.parse import quote, urlparse

import httpx
from fastapi import HTTPException

from app.models import IngredientOption, RecipeDetail, RecipeIngredient, RecipeSummary
from app.services.ingredients import normalize_name


CACHE_TTL = 300.0
CACHE_SIZE = 128


def text(value, limit: int | None = None) -> str:
    result = value.strip() if isinstance(value, str) else ""
    return result[:limit] if limit else result


def safe_url(value) -> str | None:
    url = text(value, 2000)
    if not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    return url if parsed.scheme == "https" and parsed.netloc else None


class MealDB:
    def __init__(self, key: str, *, transport: httpx.BaseTransport | None = None):
        self.client = httpx.Client(
            base_url=f"https://www.themealdb.com/api/json/v1/{quote(key, safe='')}/",
            timeout=httpx.Timeout(8.0, connect=4.0),
            transport=transport,
            headers={"User-Agent": "CookMate/1.0 (student project)"},
        )
        self.cache: OrderedDict[tuple, tuple[float, list[dict]]] = OrderedDict()
        self.lock = threading.Lock()

    def close(self) -> None:
        self.client.close()

    def _get(self, endpoint: str, **params: str) -> list[dict]:
        cache_key = (endpoint, tuple(sorted(params.items())))
        with self.lock:
            cached = self.cache.get(cache_key)
            if cached and cached[0] > time.monotonic():
                self.cache.move_to_end(cache_key)
                return cached[1]
            self.cache.pop(cache_key, None)
        try:
            response = self.client.get(endpoint, params=params)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or "meals" not in payload:
                raise ValueError("Unexpected response")
            meals = payload["meals"]
            if meals is None:
                meals = []
            if not isinstance(meals, list) or not all(isinstance(row, dict) for row in meals):
                raise ValueError("Unexpected recipe list")
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(503, "Каталог рецептів тимчасово недоступний") from error
        with self.lock:
            self.cache[cache_key] = (time.monotonic() + CACHE_TTL, meals)
            self.cache.move_to_end(cache_key)
            while len(self.cache) > CACHE_SIZE:
                self.cache.popitem(last=False)
        return meals

    @staticmethod
    def _summary(row: dict) -> RecipeSummary:
        recipe_id = text(row.get("idMeal"), 20)
        title = text(row.get("strMeal"), 250)
        if not recipe_id or not title:
            raise HTTPException(503, "Некоректна відповідь каталогу")
        return RecipeSummary(
            id=recipe_id,
            title=title,
            image=safe_url(row.get("strMealThumb")),
            category=text(row.get("strCategory"), 100) or None,
            area=text(row.get("strArea"), 100) or None,
        )

    def ingredients(self, query: str = "", limit: int = 40) -> list[IngredientOption]:
        normalized = normalize_name(query)
        names = {
            text(row.get("strIngredient"), 100)
            for row in self._get("list.php", i="list")
        }
        matches = sorted(
            (name for name in names if name and normalized in normalize_name(name)),
            key=lambda name: (not normalize_name(name).startswith(normalized), name.casefold()),
        )
        return [IngredientOption(name=name) for name in matches[:limit]]

    def search_name(self, name: str) -> list[RecipeSummary]:
        return [self._summary(row) for row in self._get("search.php", s=name)[:60]]

    def search_ingredient(self, ingredient: str) -> list[RecipeSummary]:
        value = normalize_name(ingredient).replace(" ", "_")
        return [self._summary(row) for row in self._get("filter.php", i=value)[:60]]

    def detail(self, recipe_id: str) -> RecipeDetail:
        rows = self._get("lookup.php", i=recipe_id)
        if not rows:
            raise HTTPException(404, "Рецепт не знайдено")
        row = rows[0]
        ingredients = []
        for index in range(1, 21):
            name = text(row.get(f"strIngredient{index}"), 100)
            if name:
                ingredients.append(RecipeIngredient(
                    name=name, measure=text(row.get(f"strMeasure{index}"), 120)
                ))
        return RecipeDetail(
            **self._summary(row).model_dump(),
            instructions=text(row.get("strInstructions"), 24000),
            ingredients=ingredients,
            source_url=safe_url(row.get("strSource")),
        )
