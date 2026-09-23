from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_api_v1_endpoint():
    response = client.get("/api/v1/test")

    assert response.status_code == 200
    assert response.json() == {"message": "API v1 is working"}
