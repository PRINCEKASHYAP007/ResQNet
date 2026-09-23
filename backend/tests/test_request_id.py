import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_request_id_is_generated():
    response = client.get("/api/v1/test")

    request_id = response.headers.get("X-Request-ID")

    assert request_id is not None
    uuid.UUID(request_id)


def test_request_id_is_propagated():
    request_id = "test-request-id-123"

    response = client.get(
        "/api/v1/test",
        headers={"X-Request-ID": request_id},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
