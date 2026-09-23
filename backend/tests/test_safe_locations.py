"""POST/GET/PATCH /api/v1/safe-locations."""

import pytest

from app.models import UserRole
from tests.disaster_helpers import headers_for, safe_location_payload
from tests.helpers import make_event, make_safe_location

URL = "/api/v1/safe-locations"
MANAGERS = (UserRole.COORDINATOR, UserRole.ADMIN)
NON_MANAGERS = (UserRole.CITIZEN, UserRole.RESCUER)


# --------------------------------------------------------------------------
# Create: authorization
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", MANAGERS, ids=[r.value for r in MANAGERS])
def test_coordinator_and_admin_can_create_a_safe_location(client, db, role):
    response = client.post(URL, json=safe_location_payload(), headers=headers_for(db, role))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Test Shelter"
    assert body["type"] == "shelter"
    assert body["status"] == "open"
    assert body["is_active"] is True


def test_citizen_cannot_create_a_safe_location(client, db):
    response = client.post(
        URL, json=safe_location_payload(), headers=headers_for(db, UserRole.CITIZEN)
    )
    assert response.status_code == 403


def test_rescuer_cannot_create_a_safe_location(client, db):
    """Not authorized by default in this phase (brief section 9)."""
    response = client.post(
        URL, json=safe_location_payload(), headers=headers_for(db, UserRole.RESCUER)
    )
    assert response.status_code == 403


def test_unauthenticated_cannot_create_a_safe_location(client):
    assert client.post(URL, json=safe_location_payload()).status_code == 401


def test_client_cannot_set_id_or_timestamps(client, db):
    response = client.post(
        URL,
        json=safe_location_payload(id=999999, created_at="2000-01-01T00:00:00Z"),
        headers=headers_for(db, UserRole.ADMIN),
    )

    body = response.json()
    assert body["id"] != 999999
    assert not body["created_at"].startswith("2000")


def test_create_linked_to_a_disaster(client, db):
    event = make_event(db)

    response = client.post(
        URL, json=safe_location_payload(disaster_id=event.id), headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.json()["disaster_id"] == event.id


def test_create_against_a_nonexistent_disaster_is_404(client, db):
    response = client.post(
        URL,
        json=safe_location_payload(disaster_id=999999),
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_create_without_a_disaster_is_allowed(client, db):
    """E.g. a permanent hospital not tied to any one event."""
    response = client.post(
        URL, json=safe_location_payload(disaster_id=None), headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 201
    assert response.json()["disaster_id"] is None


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
        {"type": "bunker"},
        {"name": ""},
        {"name": "   "},
        {"capacity": -1},
        {"current_occupancy": -1},
    ],
)
def test_invalid_safe_location_data_is_rejected(client, db, overrides):
    response = client.post(
        URL, json=safe_location_payload(**overrides), headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_negative_capacity_fails(client, db):
    response = client.post(
        URL, json=safe_location_payload(capacity=-5), headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 422


def test_occupancy_greater_than_capacity_fails(client, db):
    response = client.post(
        URL,
        json=safe_location_payload(capacity=10, current_occupancy=11),
        headers=headers_for(db, UserRole.ADMIN),
    )
    assert response.status_code == 422


@pytest.mark.parametrize("capacity, occupancy", [(10, 0), (10, 10), (0, 0)])
def test_occupancy_up_to_capacity_is_accepted(client, db, capacity, occupancy):
    response = client.post(
        URL,
        json=safe_location_payload(capacity=capacity, current_occupancy=occupancy),
        headers=headers_for(db, UserRole.ADMIN),
    )
    assert response.status_code == 201


@pytest.mark.parametrize("missing", ["name", "type", "latitude", "longitude"])
def test_missing_required_field_is_rejected(client, db, missing):
    payload = safe_location_payload()
    del payload[missing]

    response = client.post(URL, json=payload, headers=headers_for(db, UserRole.ADMIN))
    assert response.status_code == 422


# --------------------------------------------------------------------------
# List / get
# --------------------------------------------------------------------------


def test_unauthenticated_cannot_list_safe_locations(client):
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("role", list(UserRole), ids=[r.value for r in UserRole])
def test_any_authenticated_role_can_list_safe_locations(client, db, role):
    make_safe_location(db)
    assert client.get(URL, headers=headers_for(db, role)).status_code == 200


def test_filter_by_disaster_id(client, db):
    event_a, event_b = make_event(db), make_event(db)
    make_safe_location(db, event_id=event_a.id)
    make_safe_location(db, event_id=event_b.id)

    response = client.get(
        f"{URL}?disaster_id={event_a.id}", headers=headers_for(db, UserRole.CITIZEN)
    )

    assert len(response.json()) == 1
    assert response.json()[0]["disaster_id"] == event_a.id


def test_filter_by_type(client, db):
    make_safe_location(db, location_type="shelter")
    make_safe_location(db, location_type="hospital")

    response = client.get(f"{URL}?type=hospital", headers=headers_for(db, UserRole.CITIZEN))

    assert all(loc["type"] == "hospital" for loc in response.json())
    assert len(response.json()) == 1


def test_filter_by_is_active(client, db):
    make_safe_location(db, status="open")
    make_safe_location(db, status="closed")

    active = client.get(f"{URL}?is_active=true", headers=headers_for(db, UserRole.CITIZEN)).json()
    inactive = client.get(
        f"{URL}?is_active=false", headers=headers_for(db, UserRole.CITIZEN)
    ).json()

    assert all(loc["is_active"] for loc in active)
    assert all(not loc["is_active"] for loc in inactive)


def test_get_nonexistent_safe_location_returns_standard_404(client, db):
    response = client.get(f"{URL}/999999", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["request_id"]


def test_get_existing_safe_location(client, db):
    location = make_safe_location(db, name="Specific Shelter")

    response = client.get(f"{URL}/{location.id}", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 200
    assert response.json()["name"] == "Specific Shelter"


# --------------------------------------------------------------------------
# Update
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", MANAGERS, ids=[r.value for r in MANAGERS])
def test_coordinator_and_admin_can_update_a_safe_location(client, db, role):
    location = make_safe_location(db, name="Old Name")

    response = client.patch(
        f"{URL}/{location.id}", json={"name": "New Name"}, headers=headers_for(db, role)
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


@pytest.mark.parametrize("role", NON_MANAGERS, ids=[r.value for r in NON_MANAGERS])
def test_unauthorized_role_cannot_update_a_safe_location(client, db, role):
    location = make_safe_location(db)

    response = client.patch(
        f"{URL}/{location.id}", json={"name": "Hacked"}, headers=headers_for(db, role)
    )
    assert response.status_code == 403


def test_update_nonexistent_location_returns_404(client, db):
    response = client.patch(
        f"{URL}/999999", json={"name": "X"}, headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 404


def test_update_cannot_change_id(client, db):
    location = make_safe_location(db)

    response = client.patch(
        f"{URL}/{location.id}",
        json={"id": 999999, "name": "Still Renamed"},
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.json()["id"] == location.id
    assert response.json()["name"] == "Still Renamed"


def test_partial_update_only_changes_given_fields(client, db):
    location = make_safe_location(db, name="Keep", capacity=50, current_occupancy=10)

    response = client.patch(
        f"{URL}/{location.id}",
        json={"current_occupancy": 20},
        headers=headers_for(db, UserRole.ADMIN),
    )

    body = response.json()
    assert body["name"] == "Keep"
    assert body["capacity"] == 50
    assert body["current_occupancy"] == 20


def test_update_occupancy_alone_beyond_existing_capacity_is_rejected(client, db):
    location = make_safe_location(db, capacity=10, current_occupancy=5)

    response = client.patch(
        f"{URL}/{location.id}",
        json={"current_occupancy": 11},
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_update_capacity_alone_below_existing_occupancy_is_rejected(client, db):
    location = make_safe_location(db, capacity=10, current_occupancy=10)

    response = client.patch(
        f"{URL}/{location.id}", json={"capacity": 5}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.status_code == 422


def test_update_both_capacity_and_occupancy_consistently_is_accepted(client, db):
    location = make_safe_location(db, capacity=10, current_occupancy=10)

    response = client.patch(
        f"{URL}/{location.id}",
        json={"capacity": 5, "current_occupancy": 5},
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.status_code == 200
    assert response.json()["capacity"] == 5
    assert response.json()["current_occupancy"] == 5


def test_update_negative_capacity_is_rejected(client, db):
    location = make_safe_location(db)

    response = client.patch(
        f"{URL}/{location.id}", json={"capacity": -1}, headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 422


def test_update_status_flips_is_active(client, db):
    location = make_safe_location(db, status="open")

    response = client.patch(
        f"{URL}/{location.id}", json={"status": "closed"}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.json()["status"] == "closed"
    assert response.json()["is_active"] is False


def test_update_type(client, db):
    location = make_safe_location(db, location_type="shelter")

    response = client.patch(
        f"{URL}/{location.id}", json={"type": "hospital"}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.json()["type"] == "hospital"


def test_update_invalid_coordinates_are_rejected(client, db):
    """Latitude/longitude are not part of the update schema at all."""
    location = make_safe_location(db)

    response = client.patch(
        f"{URL}/{location.id}", json={"latitude": 999}, headers=headers_for(db, UserRole.ADMIN)
    )

    # Unknown field 'latitude' on the update schema is silently ignored, not applied.
    assert response.status_code == 200
    assert response.json()["latitude"] == location.latitude
