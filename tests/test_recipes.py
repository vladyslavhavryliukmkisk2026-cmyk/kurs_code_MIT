import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.mealdb import MealDB


HEADERS = {"X-API-Key": "test-key"}
RECIPE = {
    "title": "Tomato salad", "instructions": "Chop and mix.",
    "ingredients": [{"name": "Tomato", "measure": "2 pcs"}, {"name": "Onion"}],
}


def test_own_recipe_crud_and_recommendations(tmp_path):
    catalog = MealDB("1", transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"meals": None})))
    app = create_app(Settings("test-key", tmp_path / "db.sqlite3"), catalog)
    with app.state.db.connection(write=True) as conn:
        conn.execute("INSERT INTO workspaces(id) VALUES ('other')")
    with TestClient(app) as client:
        response = client.post("/recipes", headers=HEADERS, json=RECIPE)
        assert response.status_code == 201
        recipe = response.json()
        assert recipe["source"] == "own"
        path = "/recipes/" + recipe["id"]
        assert client.get(path, headers=HEADERS).json()["ingredients"][0]["name"] == "Tomato"
        assert client.get(path, headers={**HEADERS, "X-CookMate-Workspace": "other"}).status_code == 404
        assert client.patch(path, headers=HEADERS, json={"title": "Fresh salad"}).json()["title"] == "Fresh salad"
        assert client.patch(path, headers=HEADERS, json={"ingredients": [{"name": "Tomato"}]}).status_code == 200
        assert client.patch(path, headers=HEADERS, json={"instructions": None}).status_code == 422
        client.post("/pantry", headers=HEADERS, json={"ingredient": "Tomato"})
        result = client.get("/recommendations", headers=HEADERS).json()
        assert result[0]["recipe"]["source"] == "own" and result[0]["match_percent"] == 100
        assert client.delete(path, headers=HEADERS).status_code == 204
        assert client.get(path, headers=HEADERS).status_code == 404
        assert client.get("/recipes", headers=HEADERS).json() == []
