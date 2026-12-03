import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from app.main import create_app

@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    app = create_app(database_engine=engine, enable_background=False)
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()

@pytest.fixture()
def admin_token(client):
    response = client.post("/api/auth/login", json={"email":"admin@autoinsight.local", "password":"ChangeThisAdminPassword!2026"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]

@pytest.fixture()
def customer_token(client):
    response = client.post("/api/auth/login", json={"email":"demo.customer1@autoinsight.local", "password":"CustomerDemo!2026"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]
