from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_guest_workspace_isolation(tmp_path):
    app = create_app(Settings("secret-key", tmp_path / "db.sqlite3"))
    with TestClient(app) as first, TestClient(app) as second:
        assert first.get("/web/pantry").status_code == 401
        page = first.get("/")
        assert page.status_code == 200 and "secret-key" not in page.text
        cookie = page.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie
        assert second.get("/").status_code == 200
        assert first.get("/pantry").status_code == 401
        assert first.post("/web/pantry", json={"ingredient": "Tomato"}).status_code == 403
        assert first.post(
            "/web/pantry", headers={"Origin": "https://other.example"},
            json={"ingredient": "Tomato"},
        ).status_code == 403
        response = first.post(
            "/web/pantry", headers={"Origin": "http://testserver"},
            json={"ingredient": "Tomato"},
        )
        assert response.status_code == 201
        assert first.get("/web/pantry").json()[0]["ingredient"] == "Tomato"
        assert second.get("/web/pantry").json() == []
        assert first.get("/web/docs").status_code == 404
        assert first.get("/pantry", headers={"X-API-Key": "secret-key"}).json() == []
