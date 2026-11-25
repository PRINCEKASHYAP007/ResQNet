import pytest

from app.models.enums import AssignmentStatus, UserRole
from tests.auth_helpers import auth_headers, make_login_user
from tests.helpers import (
    make_assignment,
    make_member,
    make_rescue_request,
    make_team,
)


def setup_assignment(db):
    """Create a rescue request, team, and assignment for authorization tests."""
    request = make_rescue_request(
        db,
        description="Test emergency",
        people_count=2,
        address="Test location",
    )
    team = make_team(db)
    assignment = make_assignment(db, request, team)

    return request, team, assignment


@pytest.mark.parametrize(
    "role",
    [UserRole.CITIZEN, UserRole.RESCUER],
)
def test_non_coordinator_cannot_create_assignment(client, db, role):
    user = make_login_user(db, role=role)
    request, team, _ = setup_assignment(db)

    response = client.post(
        "/api/v1/rescue-assignments",
        headers=auth_headers(user),
        json={
            "request_id": request.id,
            "team_id": team.id,
        },
    )

    assert response.status_code == 403


def test_non_member_rescuer_cannot_list_team_assignments(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    _, team, _ = setup_assignment(db)

    response = client.get(
        f"/api/v1/rescue-assignments/team/{team.id}",
        headers=auth_headers(rescuer),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_team_member_can_list_team_assignments(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    _, team, assignment = setup_assignment(db)
    make_member(db, team, rescuer)

    response = client.get(
        f"/api/v1/rescue-assignments/team/{team.id}",
        headers=auth_headers(rescuer),
    )

    assert response.status_code == 200
    assert any(item["id"] == assignment.id for item in response.json())


def test_non_member_rescuer_cannot_access_assigned_request(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    _, _, assignment = setup_assignment(db)

    response = client.get(
        f"/api/v1/rescue-assignments/{assignment.id}/request",
        headers=auth_headers(rescuer),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_team_member_can_access_assigned_request(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    request, team, assignment = setup_assignment(db)
    make_member(db, team, rescuer)

    response = client.get(
        f"/api/v1/rescue-assignments/{assignment.id}/request",
        headers=auth_headers(rescuer),
    )

    assert response.status_code == 200
    assert response.json()["id"] == request.id


def test_non_member_rescuer_cannot_update_assignment(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    _, _, assignment = setup_assignment(db)

    response = client.patch(
        f"/api/v1/rescue-assignments/{assignment.id}/status",
        headers=auth_headers(rescuer),
        json={"status": AssignmentStatus.EN_ROUTE.value},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_team_member_can_update_assignment_status(client, db):
    rescuer = make_login_user(db, role=UserRole.RESCUER)
    _, team, assignment = setup_assignment(db)
    make_member(db, team, rescuer)

    response = client.patch(
        f"/api/v1/rescue-assignments/{assignment.id}/status",
        headers=auth_headers(rescuer),
        json={"status": AssignmentStatus.EN_ROUTE.value},
    )

    assert response.status_code == 200
    assert response.json()["status"] == AssignmentStatus.EN_ROUTE.value


def test_only_rescuers_can_access_my_teams(client, db):
    citizen = make_login_user(db, role=UserRole.CITIZEN)

    response = client.get(
        "/api/v1/rescue-teams/my-teams",
        headers=auth_headers(citizen),
    )

    assert response.status_code == 403
