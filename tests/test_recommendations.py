import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.mealdb import MealDB


HEADERS = {"X-API-Key": "test-key"}


def test_recommendations(tmp_path):
    meals = {
        "10": {"idMeal": "10", "strMeal": "Tomato salad", "strIngredient1": "Tomato",
               "strIngredient2": "Onion", "strMeasure1": "2 pcs"},
        "20": {"idMeal": "20", "strMeal": "Tomato soup", "strIngredient1": "Tomato",
               "strIngredient2": "Cream", "strIngredient3": "Tomato"},
    }

    def handler(request):
        if request.url.path.endswith("filter.php"):
            return httpx.Response(200, json={"meals": [meals["20"], meals["10"]]})
        return httpx.Response(200, json={"meals": [meals[request.url.params["i"]]]})

    catalog = MealDB("1", transport=httpx.MockTransport(handler))
    with TestClient(create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)) as client:
        assert client.get("/recommendations", headers=HEADERS).json() == []
        for ingredient in ("Tomato", "ONION"):
            assert client.post("/pantry", headers=HEADERS, json={"ingredient": ingredient}).status_code == 201
        response = client.get("/recommendations?ingredient=tomato", headers=HEADERS)
        assert response.status_code == 200
        result = response.json()
        assert [item["recipe"]["id"] for item in result] == ["10", "20"]
        assert result[0]["match_percent"] == 100 and not result[0]["missing"]
        assert result[1]["match_percent"] == 50
        assert [ingredient["name"] for ingredient in result[1]["missing"]] == ["Cream"]
        assert client.get("/recommendations?ingredient=rice", headers=HEADERS).status_code == 422
