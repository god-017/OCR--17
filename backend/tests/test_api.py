"""Tests for FastAPI HTTP Endpoints."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db, init_db
from app.services.credential_manager import clear_baidu_credentials

@pytest.fixture(autouse=True)
def init_database(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

def test_health_check():
    """Verify health endpoint."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "OpenNotebook AI" in data["app"]

def test_notebook_crud():
    """Test creating, reading, updating, and deleting notebooks."""
    # 1. Create notebook
    res_create = client.post("/api/notebooks", json={
        "name": "Research Papers 2026",
        "description": "Collection of AI papers"
    })
    assert res_create.status_code == 201
    nb_data = res_create.json()
    nb_id = nb_data["id"]
    assert nb_data["name"] == "Research Papers 2026"

    # 2. Get notebook
    res_get = client.get(f"/api/notebooks/{nb_id}")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == nb_id

    # 3. Update notebook
    res_put = client.put(f"/api/notebooks/{nb_id}", json={
        "name": "Updated AI Research",
        "description": "Updated description"
    })
    assert res_put.status_code == 200
    assert res_put.json()["name"] == "Updated AI Research"

    # 4. List notebooks
    res_list = client.get("/api/notebooks")
    assert res_list.status_code == 200
    assert any(n["id"] == nb_id for n in res_list.json())

    # 5. Delete notebook
    res_del = client.delete(f"/api/notebooks/{nb_id}")
    assert res_del.status_code == 204

    # Verify deleted
    res_get_deleted = client.get(f"/api/notebooks/{nb_id}")
    assert res_get_deleted.status_code == 404

def test_ocr_settings_endpoint():
    """Test getting and updating OCR settings."""
    clear_baidu_credentials()

    res = client.get("/api/ocr/settings")
    assert response_ok(res)
    data = res.json()
    assert "current_engine" in data
    assert data["baidu_free_quota"] == 2000

    # Switching to Baidu without credentials should be rejected
    res_switch = client.post("/api/ocr/settings", json={"engine": "baidu"})
    assert res_switch.status_code == 400
    assert "credentials" in res_switch.json()["detail"].lower()

def response_ok(r):
    return 200 <= r.status_code < 300
