from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


HEADERS = {"X-API-Key": "test-key"}


def test_pantry_crud(tmp_path):
    app = create_app(Settings("test-key", tmp_path / "db.sqlite3"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/pantry").status_code == 401
        assert client.get("/pantry", headers={"X-API-Key": "wrong"}).status_code == 401
        assert client.get("/pantry", headers=HEADERS).json() == []
        response = client.post(
            "/pantry", headers=HEADERS,
            json={"ingredient": " Chicken Breast ", "quantity": 2, "unit": "pcs"},
        )
        assert response.status_code == 201
        item = response.json()
        assert item["ingredient"] == "Chicken Breast"
        path = f"/pantry/{item['id']}"
        assert client.post("/pantry", headers=HEADERS,
                           json={"ingredient": "chicken_breast"}).status_code == 409
        response = client.patch(path, headers=HEADERS, json={"quantity": 3})
        assert response.status_code == 200 and response.json()["quantity"] == 3
        assert client.patch(path, headers=HEADERS, json={"quantity": 0}).status_code == 422
        assert client.patch(path, headers=HEADERS, json={"ingredient": None}).status_code == 422
        assert client.get("/pantry", headers={**HEADERS, "X-CookMate-Workspace": "missing"}).status_code == 404
        assert client.delete(path, headers=HEADERS).status_code == 204
        assert client.delete(path, headers=HEADERS).status_code == 404
        assert client.get("/pantry", headers=HEADERS).json() == []


def test_rate_limit(tmp_path):
    app = create_app(Settings("test-key", tmp_path / "db.sqlite3", rate_limit=1))
    with TestClient(app) as client:
        assert client.get("/pantry", headers=HEADERS).status_code == 200
        response = client.get("/pantry", headers=HEADERS)
        assert response.status_code == 429
        assert response.headers["retry-after"]
        assert client.get("/health").status_code == 200
