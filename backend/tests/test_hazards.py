"""POST/GET/PATCH /api/v1/hazards."""

import pytest

from app.models import UserRole
from tests.disaster_helpers import hazard_payload, headers_for
from tests.helpers import make_event, make_hazard_report, make_user

URL = "/api/v1/hazards"
OPERATIONAL = (UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN)


# --------------------------------------------------------------------------
# Create: any authenticated role
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", list(UserRole), ids=[r.value for r in UserRole])
def test_any_authenticated_role_can_submit_a_hazard_report(client, db, role):
    event = make_event(db)

    response = client.post(URL, json=hazard_payload(event.id), headers=headers_for(db, role))

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Flooded road"
    assert body["status"] == "pending"
    assert body["disaster_id"] == event.id


def test_unauthenticated_cannot_submit_a_hazard_report(client, db):
    event = make_event(db)
    assert client.post(URL, json=hazard_payload(event.id)).status_code == 401


def test_reported_by_comes_from_the_authenticated_user_not_the_body(client, db):
    event = make_event(db)
    other = make_user(db)
    headers = headers_for(db, UserRole.CITIZEN)

    response = client.post(
        URL, json=hazard_payload(event.id, reported_by=other.id), headers=headers
    )

    assert response.json()["reported_by"] != other.id


def test_client_cannot_set_id_status_or_timestamps(client, db):
    event = make_event(db)

    response = client.post(
        URL,
        json=hazard_payload(
            event.id, id=999999, status="resolved", created_at="2000-01-01T00:00:00Z"
        ),
        headers=headers_for(db, UserRole.CITIZEN),
    )

    body = response.json()
    assert body["id"] != 999999
    assert body["status"] == "pending"
    assert not body["created_at"].startswith("2000")


def test_cannot_report_against_a_nonexistent_disaster(client, db):
    response = client.post(
        URL, json=hazard_payload(999999), headers=headers_for(db, UserRole.CITIZEN)
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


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
        {"hazard_type": "meteor"},
        {"severity": "extreme"},
        {"title": ""},
        {"title": "   "},
    ],
)
def test_invalid_hazard_data_is_rejected(client, db, overrides):
    event = make_event(db)

    response = client.post(
        URL, json=hazard_payload(event.id, **overrides), headers=headers_for(db, UserRole.CITIZEN)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "missing", ["disaster_id", "title", "hazard_type", "severity", "latitude", "longitude"]
)
def test_missing_required_field_is_rejected(client, db, missing):
    event = make_event(db)
    payload = hazard_payload(event.id)
    del payload[missing]

    response = client.post(URL, json=payload, headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 422


# --------------------------------------------------------------------------
# List / get
# --------------------------------------------------------------------------


def test_unauthenticated_cannot_list_hazards(client):
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("role", list(UserRole), ids=[r.value for r in UserRole])
def test_any_authenticated_role_can_list_hazards(client, db, role):
    make_hazard_report(db)
    assert client.get(URL, headers=headers_for(db, role)).status_code == 200


def test_filter_by_disaster_id(client, db):
    event_a, event_b = make_event(db), make_event(db)
    make_hazard_report(db, event_id=event_a.id)
    make_hazard_report(db, event_id=event_b.id)

    response = client.get(
        f"{URL}?disaster_id={event_a.id}", headers=headers_for(db, UserRole.CITIZEN)
    )

    assert all(h["disaster_id"] == event_a.id for h in response.json())
    assert len(response.json()) == 1


def test_filter_by_hazard_type_and_severity_and_status(client, db):
    make_hazard_report(db, hazard_type="flood", severity="low", status="pending")
    make_hazard_report(db, hazard_type="wildfire", severity="critical", status="verified")

    response = client.get(
        f"{URL}?hazard_type=wildfire&severity=critical&status=verified",
        headers=headers_for(db, UserRole.CITIZEN),
    )

    assert len(response.json()) == 1
    assert response.json()[0]["hazard_type"] == "wildfire"


def test_get_nonexistent_hazard_returns_standard_404(client, db):
    response = client.get(f"{URL}/999999", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["request_id"]


def test_get_existing_hazard(client, db):
    report = make_hazard_report(db, title="Specific Hazard")

    response = client.get(f"{URL}/{report.id}", headers=headers_for(db, UserRole.CITIZEN))

    assert response.status_code == 200
    assert response.json()["title"] == "Specific Hazard"


# --------------------------------------------------------------------------
# Status update
# --------------------------------------------------------------------------


@pytest.mark.parametrize("role", OPERATIONAL, ids=[r.value for r in OPERATIONAL])
def test_operational_roles_can_update_hazard_status(client, db, role):
    report = make_hazard_report(db, status="pending")

    response = client.patch(
        f"{URL}/{report.id}", json={"status": "verified"}, headers=headers_for(db, role)
    )

    assert response.status_code == 200
    assert response.json()["status"] == "verified"


def test_citizen_cannot_modify_hazard_status(client, db):
    report = make_hazard_report(db)

    response = client.patch(
        f"{URL}/{report.id}", json={"status": "verified"}, headers=headers_for(db, UserRole.CITIZEN)
    )

    assert response.status_code == 403


def test_unauthenticated_cannot_modify_hazard_status(client, db):
    report = make_hazard_report(db)
    assert client.patch(f"{URL}/{report.id}", json={"status": "verified"}).status_code == 401


def test_update_nonexistent_hazard_returns_404(client, db):
    response = client.patch(
        f"{URL}/999999", json={"status": "verified"}, headers=headers_for(db, UserRole.ADMIN)
    )
    assert response.status_code == 404


@pytest.mark.parametrize("status", ["pending", "verified", "rejected", "resolved"])
def test_all_defined_statuses_are_reachable(client, db, status):
    report = make_hazard_report(db, status="pending")

    response = client.patch(
        f"{URL}/{report.id}", json={"status": status}, headers=headers_for(db, UserRole.COORDINATOR)
    )

    assert response.json()["status"] == status


def test_invalid_status_value_is_rejected(client, db):
    report = make_hazard_report(db)

    response = client.patch(
        f"{URL}/{report.id}", json={"status": "escalated"}, headers=headers_for(db, UserRole.ADMIN)
    )

    assert response.status_code == 422


def test_status_update_ignores_other_fields(client, db):
    report = make_hazard_report(db, title="Original")

    response = client.patch(
        f"{URL}/{report.id}",
        json={"status": "verified", "title": "Hacked"},
        headers=headers_for(db, UserRole.ADMIN),
    )

    assert response.json()["title"] == "Original"
