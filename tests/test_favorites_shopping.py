import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.mealdb import MealDB


HEADERS = {"X-API-Key": "test-key"}


def test_favorites_and_shopping(tmp_path):
    meal = {
        "idMeal": "123", "strMeal": "Salad", "strInstructions": "Mix.",
        "strIngredient1": "Tomato", "strIngredient2": "Onion", "strMeasure2": "1 pc",
    }
    catalog = MealDB("1", transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"meals": [meal]})))
    app = create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)
    with app.state.db.connection(write=True) as conn:
        conn.execute("INSERT INTO workspaces(id) VALUES ('other')")
    with TestClient(app) as client:
        reference = {"source": "external", "recipe_id": "123"}
        response = client.post("/favorites", headers=HEADERS, json=reference)
        assert response.status_code == 201
        favorite = response.json()
        assert favorite["recipe"]["title"] == "Salad"
        assert client.post("/favorites", headers=HEADERS, json=reference).status_code == 409
        assert len(client.get("/favorites", headers=HEADERS).json()) == 1
        assert client.get("/favorites", headers={**HEADERS, "X-CookMate-Workspace": "other"}).json() == []
        assert client.delete(f"/favorites/{favorite['id']}", headers=HEADERS).status_code == 204
        client.post("/pantry", headers=HEADERS, json={"ingredient": "Tomato"})
        result = client.post("/shopping-list/from-recipe", headers=HEADERS, json=reference).json()
        assert [item["ingredient"] for item in result["added"]] == ["Onion"]
        assert result["added"][0]["measure"] == "1 pc"
        item_id = result["added"][0]["id"]
        assert client.post("/shopping-list/from-recipe", headers=HEADERS, json=reference).json()["skipped"] == ["Onion"]
        assert client.patch(f"/shopping-list/{item_id}", headers=HEADERS, json={"purchased": True}).json()["purchased"] is True
        result = client.post("/shopping-list/from-recipe", headers=HEADERS, json=reference).json()
        assert result["added"][0]["id"] == item_id
        assert result["added"][0]["purchased"] is False
        assert client.post("/shopping-list", headers=HEADERS, json={"ingredient": "Rice", "quantity": 1, "unit": "kg"}).status_code == 201
        assert len(client.get("/shopping-list", headers=HEADERS).json()) == 2
        assert client.delete(f"/shopping-list/{item_id}", headers=HEADERS).status_code == 204


def test_own_favorite_tracks_recipe(tmp_path):
    catalog = MealDB("1", transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"meals": None})))
    with TestClient(create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)) as client:
        recipe = client.post("/recipes", headers=HEADERS, json={
            "title": "Soup", "instructions": "Boil rice.", "ingredients": [{"name": "Rice"}],
        }).json()
        reference = {"source": "own", "recipe_id": recipe["id"]}
        assert client.post("/favorites", headers=HEADERS, json=reference).status_code == 201
        assert client.patch("/recipes/" + recipe["id"], headers=HEADERS, json={"title": "Rice soup"}).status_code == 200
        assert client.get("/favorites", headers=HEADERS).json()[0]["recipe"]["title"] == "Rice soup"
        assert client.post("/shopping-list/from-recipe", headers=HEADERS, json=reference).json()["added"][0]["ingredient"] == "Rice"
        assert client.delete("/recipes/" + recipe["id"], headers=HEADERS).status_code == 204
        assert client.get("/favorites", headers=HEADERS).json() == []
