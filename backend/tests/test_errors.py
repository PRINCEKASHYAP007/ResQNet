from unittest.mock import patch

from fastapi import Request
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_validation_error():
    @app.get("/tests/validation/{value}")
    def validation_route(value: int):
        return {"value": value}

    response = client.get("/tests/validation/not-an-int")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["request_id"] is not None


def test_http_error():
    response = client.get("/this-route-does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HTTP_ERROR"
    assert response.json()["request_id"] is not None


def test_unexpected_error():
    with patch(
        "app.main.session.check_db_connection",
        side_effect=RuntimeError("database failure"),
    ):
        response = TestClient(
            app,
            raise_server_exceptions=False,
        ).get("/ready")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert response.json()["request_id"] is not None
