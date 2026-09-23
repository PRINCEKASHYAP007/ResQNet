"""POST/GET/PATCH /api/v1/disasters."""

import pytest

from app.models import UserRole
from tests.disaster_helpers import disaster_payload, headers_for
from tests.helpers import make_event, make_user

URL = "/api/v1/disasters"
MANAGERS = (UserRole.COORDINATOR, UserRole.ADMIN)
NON_MANAGERS = (UserRole.CITIZEN, UserRole.RESCUER)


# --------------------------------------------------------------------------
# Create: authorization
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", MANAGERS, ids=[r.value for r in MANAGERS])
def test_coordinator_and_admin_can_create_a_disaster(client, db, role):
    response = client.post(URL, json=disaster_payload(), headers=headers_for(db, role))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Test Flood"
    assert body["hazard_type"] == "flood"
    assert body["severity"] == "high"
    assert body["status"] == "active"
    assert body["created_by_id"] is not None


@pytest.mark.parametrize("role", NON_MANAGERS, ids=[r.value for r in NON_MANAGERS])
def test_citizen_and_rescuer_cannot_create_a_disaster(client, db, role):
    response = client.post(URL, json=disaster_payload(), headers=headers_for(db, role))

    assert response.status_code == 403


def test_unauthenticated_cannot_create_a_disaster(client):
    assert client.post(URL, json=disaster_payload()).status_code == 401


def test_created_disaster_records_the_creator(client, db):
    user = headers_for(db, UserRole.ADMIN)
    from app.core.security import decode_access_token

    user_id = int(decode_access_token(user["Authorization"].split()[1])["sub"])

    response = client.post(URL, json=disaster_payload(), headers=user)

    assert response.json()["created_by_id"] == user_id


# --------------------------------------------------------------------------
# Create: server-controlled fields cannot be set by the client
# --------------------------------------------------------------------------


def test_client_cannot_set_id_or_timestamps(client, db):
    response = client.post(
        URL,
        json=disaster_payload(
            id=999999, created_at="2000-01-01T00:00:00Z", updated_at="2000-01-01T00:00:00Z"
        ),
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] != 999999
    assert not body["created_at"].startswith("2000")


def test_client_cannot_set_created_by(client, db):
    other = make_user(db)
    response = client.post(
        URL, json=disaster_payload(created_by_id=other.id), headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.json()["created_by_id"] != other.id


# --------------------------------------------------------------------------
# Create: validation
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"latitude": 90.1},
        {"latitude": -90.1},
        {"longitude": 180.1},
        {"longitude": -180.1},
        {"hazard_type": "asteroid"},
        {"severity": "extreme"},
        {"status": "cancelled"},
        {"name": ""},
        {"name": "   "},
        {"radius_km": 0},
        {"radius_km": -5},
    ],
)
def test_invalid_disaster_data_is_rejected(client, db, overrides):
    response = client.post(
        URL, json=disaster_payload(**overrides), headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("missing", ["name", "hazard_type", "severity", "latitude", "longitude"])
def test_missing_required_field_is_rejected(client, db, missing):
    payload = disaster_payload()
    del payload[missing]

    response = client.post(URL, json=payload, headers=headers_for(db, UserRole.ADMIN))

    assert response.status_code == 422


def test_boundary_coordinates_are_accepted(client, db):
    response = client.post(
        URL,
        json=disaster_payload(latitude=90, longitude=180),
        headers=headers_for(db, UserRole.ADMIN),
    )
    assert response.status_code == 201


# --------------------------------------------------------------------------
# List
# --------------------------------------------------------------------------


def test_unauthenticated_cannot_list_disasters(client):
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("role", list(UserRole), ids=[r.value for r in UserRole])
def test_any_authenticated_role_can_list_disasters(client, db, role):
    make_event(db)
    assert client.get(URL, headers=headers_for(db, role)).status_code == 200


def test_list_returns_created_disasters(client, db):
    make_event(db, title="Alpha")
    make_event(db, title="Bravo")

    response = client.get(URL, headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 200
    names = {d["name"] for d in response.json()}
    assert {"Alpha", "Bravo"} <= names


def test_filter_by_hazard_type(client, db):
    make_event(db, hazard_type="flood")
    make_event(db, hazard_type="wildfire")

    response = client.get(f"{URL}?hazard_type=wildfire", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 200
    assert all(d["hazard_type"] == "wildfire" for d in response.json())
    assert len(response.json()) == 1


def test_filter_by_severity(client, db):
    make_event(db, severity="low")
    make_event(db, severity="critical")

    response = client.get(f"{URL}?severity=critical", headers=headers_for(db, UserRole.CITIZEN))

    assert all(d["severity"] == "critical" for d in response.json())


def test_filter_by_status(client, db):
    make_event(db, status="monitoring")
    make_event(db, status="resolved")

    response = client.get(f"{URL}?status=resolved", headers=headers_for(db, UserRole.CITIZEN))

    assert all(d["status"] == "resolved" for d in response.json())


def test_combined_filters(client, db):
    make_event(db, hazard_type="flood", severity="high")
    make_event(db, hazard_type="flood", severity="low")
    make_event(db, hazard_type="wildfire", severity="high")

    response = client.get(
        f"{URL}?hazard_type=flood&severity=high", headers=headers_for(db, UserRole.CITIZEN)
    )

    assert len(response.json()) == 1


def test_invalid_filter_value_is_rejected(client, db):
    response = client.get(f"{URL}?severity=extreme", headers=headers_for(db, UserRole.CITIZEN))
    assert response.status_code == 422


def test_list_respects_limit(client, db):
    for _ in range(5):
        make_event(db)

    response = client.get(f"{URL}?limit=2", headers=headers_for(db, UserRole.CITIZEN))

    assert len(response.json()) == 2


# --------------------------------------------------------------------------
# Get one
# --------------------------------------------------------------------------


def test_get_nonexistent_disaster_returns_standard_404(client, db):
    response = client.get(f"{URL}/999999", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["request_id"]


def test_get_disaster_unauthenticated_is_401(client, db):
    event = make_event(db)
    assert client.get(f"{URL}/{event.id}").status_code == 401


def test_get_existing_disaster(client, db):
    event = make_event(db, title="Specific Flood")

    response = client.get(f"{URL}/{event.id}", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 200
    assert response.json()["name"] == "Specific Flood"


# --------------------------------------------------------------------------
# Update
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", MANAGERS, ids=[r.value for r in MANAGERS])
def test_coordinator_and_admin_can_update_a_disaster(client, db, role):
    event = make_event(db, title="Old Name")

    response = client.patch(
        f"{URL}/{event.id}", json={"name": "New Name"}, headers=headers_for(db, role)
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


@pytest.mark.parametrize("role", NON_MANAGERS, ids=[r.value for r in NON_MANAGERS])
def test_citizen_and_rescuer_cannot_update_a_disaster(client, db, role):
    event = make_event(db)

    response = client.patch(
        f"{URL}/{event.id}", json={"name": "Hacked"}, headers=headers_for(db, role)
    )

    assert response.status_code == 403


def test_update_nonexistent_disaster_returns_404(client, db):
    response = client.patch(
        f"{URL}/999999", json={"name": "X"}, headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 404


def test_partial_update_only_changes_given_fields(client, db):
    event = make_event(db, title="Keep", description="Also keep", severity="low")

    response = client.patch(
        f"{URL}/{event.id}", json={"severity": "critical"}, headers=headers_for(db, UserRole.ADMIN)
    )

    body = response.json()
    assert body["name"] == "Keep"
    assert body["description"] == "Also keep"
    assert body["severity"] == "critical"


def test_update_cannot_change_id_or_created_by(client, db):
    event = make_event(db)
    other = make_user(db)

    response = client.patch(
        f"{URL}/{event.id}",
        json={"id": 999999, "created_by_id": other.id, "name": "Still allowed"},
        headers=headers_for(db, UserRole.ADMIN),
    )

    body = response.json()
    assert body["id"] == event.id
    assert body["created_by_id"] != other.id


def test_update_invalid_data_is_rejected(client, db):
    event = make_event(db)

    response = client.patch(
        f"{URL}/{event.id}", json={"severity": "extreme"}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.status_code == 422


# --------------------------------------------------------------------------
# Resolution lifecycle
# --------------------------------------------------------------------------


def test_resolving_a_disaster_sets_status_and_ended_at(client, db):
    event = make_event(db, status="active")
    assert event.ended_at is None

    response = client.patch(
        f"{URL}/{event.id}", json={"status": "resolved"}, headers=headers_for(db, UserRole.ADMIN)
    )

    body = response.json()
    assert body["status"] == "resolved"
    assert body["ended_at"] is not None


def test_resolving_with_explicit_ended_at_is_respected(client, db):
    from datetime import datetime, timezone

    event = make_event(db, status="active", started_at=datetime(2025, 1, 1, tzinfo=timezone.utc))

    response = client.patch(
        f"{URL}/{event.id}",
        json={"status": "resolved", "ended_at": "2026-01-01T00:00:00Z"},
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.json()["ended_at"].startswith("2026-01-01")


def test_updating_an_already_resolved_disaster_does_not_move_ended_at_again(client, db):
    from datetime import datetime, timezone

    event = make_event(
        db,
        status="resolved",
        started_at=datetime(2019, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )

    response = client.patch(
        f"{URL}/{event.id}", json={"description": "note"}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.json()["ended_at"].startswith("2020-01-01")


def test_disaster_lifecycle_moves_through_statuses(client, db):
    event = make_event(db, status="monitoring")
    hdr = headers_for(db, UserRole.COORDINATOR)

    for status in ("active", "contained", "resolved"):
        response = client.patch(f"{URL}/{event.id}", json={"status": status}, headers=hdr)
        assert response.status_code == 200
        assert response.json()["status"] == status


def test_no_delete_endpoint(client, db):
    event = make_event(db)
    response = client.delete(f"{URL}/{event.id}", headers=headers_for(db, UserRole.ADMIN))

    assert response.status_code in (404, 405)


# --------------------------------------------------------------------------
# Regression: existing endpoints untouched
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/", "/health", "/api/v1/test"])
def test_existing_public_endpoints_still_work(client, path):
    assert client.get(path).status_code == 200
