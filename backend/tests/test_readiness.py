from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_readiness_when_database_is_connected():
    with patch(
        "app.main.session.check_db_connection",
        return_value=True,
    ), patch(
        "app.main.session.check_db_tables_exist",
        return_value=True,
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_when_database_is_disconnected():
    with patch(
        "app.main.session.check_db_connection",
        return_value=False,
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not ready"
    assert response.json()["reason"] == "Database connection is unavailable"
    assert response.json()["request_id"] is not None


def test_readiness_when_database_schema_missing():
    with patch(
        "app.main.session.check_db_connection",
        return_value=True,
    ), patch(
        "app.main.session.check_db_tables_exist",
        return_value=False,
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not ready"
    assert (
        response.json()["reason"]
        == "Database schema is unavailable or migrations not applied"
    )
    assert response.json()["request_id"] is not None
