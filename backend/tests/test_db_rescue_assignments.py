"""Tests for the RescueAssignment model."""

from datetime import datetime, timedelta, timezone

import pytest

from app.models import (
    ACTIVE_ASSIGNMENT_STATUSES,
    AssignmentStatus,
    RescueAssignment,
)
from tests.helpers import (
    make_assignment,
    make_rescue_request,
    make_team,
    make_user,
    rejected,
)

FINISHED = [AssignmentStatus.COMPLETED, AssignmentStatus.CANCELLED]


def test_assignment_defaults(db):
    assignment = make_assignment(db, make_rescue_request(db), make_team(db))
    db.refresh(assignment)

    assert assignment.id is not None
    assert assignment.status == AssignmentStatus.ASSIGNED
    assert assignment.assigned_at is not None
    assert assignment.completed_at is None
    assert assignment.assigned_by_id is None
    assert assignment.notes is None


@pytest.mark.parametrize("status", list(AssignmentStatus))
def test_every_assignment_status_can_be_stored(db, status):
    assignment = make_assignment(
        db, make_rescue_request(db), make_team(db), status=status
    )
    db.refresh(assignment)
    assert assignment.status == status


def test_active_statuses_constant_matches_the_lifecycle():
    assert set(ACTIVE_ASSIGNMENT_STATUSES) == {
        AssignmentStatus.ASSIGNED,
        AssignmentStatus.EN_ROUTE,
        AssignmentStatus.ON_SCENE,
    }


def test_assignment_relationships_work_in_both_directions(db):
    request, team, coordinator = make_rescue_request(db), make_team(db), make_user(db)
    assignment = make_assignment(db, request, team, assigned_by_id=coordinator.id)
    for obj in (assignment, request, team, coordinator):
        db.refresh(obj)

    assert assignment.request.id == request.id
    assert assignment.team.id == team.id
    assert assignment.assigned_by.id == coordinator.id
    assert [a.id for a in request.assignments] == [assignment.id]
    assert [a.id for a in team.assignments] == [assignment.id]
    assert [a.id for a in coordinator.assignments_made] == [assignment.id]


# --------------------------------------------------------------------------
# "Only one ACTIVE assignment per (request, team)" partial unique index
# --------------------------------------------------------------------------


@pytest.mark.parametrize("status", list(ACTIVE_ASSIGNMENT_STATUSES))
def test_same_team_cannot_have_two_active_assignments_on_a_request(db, status):
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team, status=status)

    with rejected(db):
        make_assignment(db, request, team)  # a new, active one


@pytest.mark.parametrize("finished", FINISHED)
def test_team_can_be_reassigned_after_a_finished_assignment(db, finished):
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team, status=finished)

    again = make_assignment(db, request, team)  # active again - allowed

    assert again.status == AssignmentStatus.ASSIGNED


def test_history_of_finished_assignments_is_unbounded(db):
    request, team = make_rescue_request(db), make_team(db)
    for _ in range(3):
        make_assignment(db, request, team, status=AssignmentStatus.CANCELLED)
        make_assignment(db, request, team, status=AssignmentStatus.COMPLETED)

    count = db.query(RescueAssignment).filter_by(request_id=request.id).count()
    assert count == 6


def test_reactivating_a_finished_assignment_is_rejected_if_another_is_active(db):
    request, team = make_rescue_request(db), make_team(db)
    old = make_assignment(db, request, team, status=AssignmentStatus.CANCELLED)
    make_assignment(db, request, team)  # currently active

    with rejected(db):
        old.status = AssignmentStatus.ASSIGNED
        db.commit()


def test_progressing_an_assignment_through_its_lifecycle_is_allowed(db):
    request, team = make_rescue_request(db), make_team(db)
    assignment = make_assignment(db, request, team)

    for status in (
        AssignmentStatus.EN_ROUTE,
        AssignmentStatus.ON_SCENE,
        AssignmentStatus.COMPLETED,
    ):
        assignment.status = status
        db.commit()
        db.refresh(assignment)
        assert assignment.status == status


def test_several_teams_can_work_on_the_same_request(db):
    request = make_rescue_request(db)
    make_assignment(db, request, make_team(db))
    make_assignment(db, request, make_team(db))
    db.refresh(request)

    assert len(request.assignments) == 2


def test_one_team_can_work_on_several_requests(db):
    team = make_team(db)
    make_assignment(db, make_rescue_request(db), team)
    make_assignment(db, make_rescue_request(db), team)
    db.refresh(team)

    assert len(team.assignments) == 2


# --------------------------------------------------------------------------
# Timing
# --------------------------------------------------------------------------


def test_completed_before_assigned_is_rejected(db):
    assigned = datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc)

    with rejected(db):
        make_assignment(
            db,
            make_rescue_request(db),
            make_team(db),
            assigned_at=assigned,
            completed_at=assigned - timedelta(minutes=5),
        )


def test_completed_after_assigned_is_accepted(db):
    assigned = datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc)

    assignment = make_assignment(
        db,
        make_rescue_request(db),
        make_team(db),
        status=AssignmentStatus.COMPLETED,
        assigned_at=assigned,
        completed_at=assigned + timedelta(hours=2),
    )

    assert assignment.id is not None
