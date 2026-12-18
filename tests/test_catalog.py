import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.mealdb import MealDB


HEADERS = {"X-API-Key": "test-key"}
MEAL = {
    "idMeal": "12345", "strMeal": "Tomato Pasta",
    "strMealThumb": "https://www.themealdb.com/images/media/meals/example.jpg",
    "strInstructions": "Cook the pasta.", "strIngredient1": "Tomato",
    "strMeasure1": "2 pcs", "strIngredient2": "Pasta", "strMeasure2": "100 g",
}


def test_catalog_and_cache(tmp_path):
    calls = []

    def handler(request):
        endpoint = request.url.path.rsplit("/", 1)[-1]
        calls.append(endpoint)
        if endpoint == "list.php":
            return httpx.Response(200, json={"meals": [{"strIngredient": "Tomato"}, {"strIngredient": "Onion"}]})
        if endpoint == "lookup.php" and request.url.params.get("i") != "12345":
            return httpx.Response(200, json={"meals": None})
        return httpx.Response(200, json={"meals": [MEAL]})

    catalog = MealDB("1", transport=httpx.MockTransport(handler))
    with TestClient(create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)) as client:
        assert client.get("/catalog/ingredients?q=tom", headers=HEADERS).json() == [{"name": "Tomato"}]
        assert client.get("/catalog/recipes?name=pasta", headers=HEADERS).json()[0]["id"] == "12345"
        assert client.get("/catalog/recipes?ingredient=tomato", headers=HEADERS).status_code == 200
        detail = client.get("/catalog/recipes/12345", headers=HEADERS).json()
        assert detail["ingredients"] == [{"name": "Tomato", "measure": "2 pcs"}, {"name": "Pasta", "measure": "100 g"}]
        assert client.get("/catalog/recipes/12345", headers=HEADERS).status_code == 200
        assert calls.count("lookup.php") == 1
        assert client.get("/catalog/recipes/999", headers=HEADERS).status_code == 404
        assert client.get("/catalog/recipes", headers=HEADERS).status_code == 422


def test_catalog_unavailable(tmp_path):
    catalog = MealDB("1", transport=httpx.MockTransport(lambda request: httpx.Response(503)))
    with TestClient(create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)) as client:
        assert client.get("/catalog/recipes?name=soup", headers=HEADERS).status_code == 503
        assert client.get("/pantry", headers=HEADERS).status_code == 200
