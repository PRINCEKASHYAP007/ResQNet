"""Relationships, ON DELETE behaviour and an end-to-end workflow.

Deletion policy under test
--------------------------
* Deleting a **user** keeps the records they authored (FK -> NULL) and removes
  their team memberships.
* Deleting an **event** keeps its reports, requests and safe locations (FK -> NULL).
* Deleting a **rescue request** removes its assignments.
* Deleting a **team** removes its memberships, but is *blocked* while it has
  any assignments (RESTRICT), so assignment history is never lost silently.

Each rule is checked through the ORM and (for the important ones) through raw
SQL, proving the database itself enforces it and not just SQLAlchemy.
"""

from sqlalchemy import text

from app.models import (
    AssignmentStatus,
    DisasterEvent,
    HazardReport,
    HazardType,
    RequestPriority,
    RequestStatus,
    RescueAssignment,
    RescueRequest,
    RescueTeam,
    SafeLocation,
    SafeLocationType,
    SeverityLevel,
    TeamMember,
    TeamMemberRole,
    User,
    UserRole,
)
from tests.helpers import (
    make_assignment,
    make_event,
    make_hazard_report,
    make_member,
    make_rescue_request,
    make_safe_location,
    make_team,
    make_user,
    rejected,
)


def _count(db, model) -> int:
    return db.query(model).count()


# --------------------------------------------------------------------------
# Deleting a user
# --------------------------------------------------------------------------


def _build_user_footprint(db):
    user = make_user(db)
    other = make_user(db)
    team = make_team(db)
    request = make_rescue_request(db, requester_id=user.id)
    return {
        "user": user,
        "event": make_event(db, created_by_id=user.id),
        "report": make_hazard_report(db, reporter_id=user.id),
        "request": request,
        "assignment": make_assignment(db, request, team, assigned_by_id=user.id),
        "membership": make_member(db, team, user),
        "other_membership": make_member(db, team, other),
        "team": team,
    }


def test_deleting_a_user_keeps_their_records_and_nulls_the_reference(db):
    f = _build_user_footprint(db)

    db.delete(f["user"])
    db.commit()

    assert db.get(DisasterEvent, f["event"].id).created_by_id is None
    assert db.get(HazardReport, f["report"].id).reporter_id is None
    assert db.get(RescueRequest, f["request"].id).requester_id is None
    assert db.get(RescueAssignment, f["assignment"].id).assigned_by_id is None


def test_deleting_a_user_removes_only_their_team_membership(db):
    f = _build_user_footprint(db)
    membership_id = f["membership"].id
    other_membership_id = f["other_membership"].id
    team_id = f["team"].id

    db.delete(f["user"])
    db.commit()

    assert db.get(TeamMember, membership_id) is None
    assert db.get(TeamMember, other_membership_id) is not None
    assert db.get(RescueTeam, team_id) is not None


def test_deleting_a_user_works_even_when_their_collections_are_loaded(db):
    f = _build_user_footprint(db)
    user = f["user"]
    # Touch every collection so the ORM (not just the database) knows the children.
    _ = (
        user.created_events,
        user.hazard_reports,
        user.rescue_requests,
        user.assignments_made,
        user.team_memberships,
    )

    event_id = f["event"].id
    membership_id = f["membership"].id

    db.delete(user)
    db.commit()

    assert db.get(DisasterEvent, event_id).created_by_id is None
    assert db.get(TeamMember, membership_id) is None


def test_database_enforces_user_delete_policy_without_the_orm(db):
    f = _build_user_footprint(db)
    user_id = f["user"].id
    event_id = f["event"].id
    membership_id = f["membership"].id

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
    db.commit()
    db.expire_all()

    assert db.get(DisasterEvent, event_id).created_by_id is None
    assert db.get(TeamMember, membership_id) is None


# --------------------------------------------------------------------------
# Deleting an event
# --------------------------------------------------------------------------


def test_deleting_an_event_keeps_its_children_and_nulls_the_reference(db):
    event = make_event(db)
    report = make_hazard_report(db, event_id=event.id)
    request = make_rescue_request(db, event_id=event.id)
    shelter = make_safe_location(db, event_id=event.id)

    db.delete(event)
    db.commit()

    assert db.get(HazardReport, report.id).event_id is None
    assert db.get(RescueRequest, request.id).event_id is None
    assert db.get(SafeLocation, shelter.id).event_id is None


def test_database_enforces_event_delete_policy_without_the_orm(db):
    event = make_event(db)
    report = make_hazard_report(db, event_id=event.id)

    db.execute(text("DELETE FROM disaster_events WHERE id = :id"), {"id": event.id})
    db.commit()
    db.expire_all()

    assert db.get(HazardReport, report.id).event_id is None


# --------------------------------------------------------------------------
# Deleting a rescue request
# --------------------------------------------------------------------------


def test_deleting_a_request_removes_its_assignments_but_not_the_team(db):
    request, team = make_rescue_request(db), make_team(db)
    assignment_id = make_assignment(db, request, team).id
    team_id = team.id

    db.delete(request)
    db.commit()

    assert db.get(RescueAssignment, assignment_id) is None
    assert db.get(RescueTeam, team_id) is not None


def test_database_cascades_request_deletion_without_the_orm(db):
    request, team = make_rescue_request(db), make_team(db)
    assignment_id = make_assignment(db, request, team).id

    db.execute(text("DELETE FROM rescue_requests WHERE id = :id"), {"id": request.id})
    db.commit()
    db.expire_all()

    assert db.get(RescueAssignment, assignment_id) is None


def test_removing_an_assignment_from_the_collection_deletes_it(db):
    """delete-orphan: an assignment cannot exist detached from its request."""
    request, team = make_rescue_request(db), make_team(db)
    assignment = make_assignment(db, request, team)
    assignment_id = assignment.id

    request.assignments.remove(assignment)
    db.commit()

    assert db.get(RescueAssignment, assignment_id) is None


# --------------------------------------------------------------------------
# Deleting a team
# --------------------------------------------------------------------------


def test_deleting_a_team_removes_its_memberships_but_not_the_users(db):
    team, user = make_team(db), make_user(db)
    membership_id = make_member(db, team, user).id
    user_id = user.id

    db.delete(team)
    db.commit()

    assert db.get(TeamMember, membership_id) is None
    assert db.get(User, user_id) is not None


def test_removing_a_member_from_the_collection_deletes_the_membership(db):
    team, user = make_team(db), make_user(db)
    membership = make_member(db, team, user)
    membership_id = membership.id

    team.members.remove(membership)
    db.commit()

    assert db.get(TeamMember, membership_id) is None
    assert db.get(User, user.id) is not None


def test_team_with_assignments_cannot_be_deleted(db):
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team)

    with rejected(db):
        db.delete(team)
        db.commit()

    assert db.get(RescueTeam, team.id) is not None
    assert _count(db, RescueAssignment) == 1


def test_team_with_only_finished_assignments_still_cannot_be_deleted(db):
    """History is protected, not just live work."""
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team, status=AssignmentStatus.COMPLETED)

    with rejected(db):
        db.delete(team)
        db.commit()

    assert db.get(RescueTeam, team.id) is not None


def test_database_restricts_team_deletion_without_the_orm(db):
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team)

    with rejected(db):
        db.execute(text("DELETE FROM rescue_teams WHERE id = :id"), {"id": team.id})
        db.commit()

    assert db.get(RescueTeam, team.id) is not None


def test_team_can_be_deleted_once_its_assignments_are_gone(db):
    request, team = make_rescue_request(db), make_team(db)
    make_assignment(db, request, team)

    db.delete(request)  # cascades the assignment away
    db.commit()
    db.delete(team)
    db.commit()

    assert db.get(RescueTeam, team.id) is None


# --------------------------------------------------------------------------
# Building object graphs through relationships
# --------------------------------------------------------------------------


def test_object_graph_can_be_saved_in_one_commit(db):
    coordinator = User(email="coord@example.com", full_name="Coord", role=UserRole.COORDINATOR)
    event = DisasterEvent(
        title="River flood",
        hazard_type=HazardType.FLOOD,
        severity=SeverityLevel.HIGH,
        latitude=28.6,
        longitude=77.2,
        created_by=coordinator,
    )
    request = RescueRequest(latitude=28.61, longitude=77.21, event=event)
    team = RescueTeam(name="Boat Team 1")
    request.assignments.append(RescueAssignment(team=team, assigned_by=coordinator))
    db.add_all([coordinator, event, request, team])

    db.commit()

    saved = db.query(RescueAssignment).one()
    assert saved.request_id == request.id
    assert saved.team_id == team.id
    assert saved.assigned_by_id == coordinator.id
    assert request.event_id == event.id
    assert event.created_by_id == coordinator.id


def test_appending_to_a_collection_sets_the_foreign_key(db):
    event = make_event(db)
    report = HazardReport(
        title="Rising water",
        hazard_type=HazardType.FLOOD,
        severity=SeverityLevel.MODERATE,
        latitude=28.6,
        longitude=77.2,
    )

    event.hazard_reports.append(report)
    db.commit()

    assert report.event_id == event.id
    assert report.event is event


# --------------------------------------------------------------------------
# End-to-end workflow
# --------------------------------------------------------------------------


def test_full_disaster_response_workflow(db):
    """A realistic run through every table, navigating relationships both ways."""
    # People
    coordinator = make_user(db, full_name="Dana Coordinator", role=UserRole.COORDINATOR)
    citizen = make_user(db, full_name="Chris Citizen")
    leader = make_user(db, full_name="Lee Leader", role=UserRole.RESCUER)
    medic = make_user(db, full_name="Mo Medic", role=UserRole.RESCUER)

    # A disaster, reported by a citizen and confirmed by the coordinator
    event = make_event(
        db, title="Yamuna flooding", created_by_id=coordinator.id, radius_km=15
    )
    report = make_hazard_report(
        db, event_id=event.id, reporter_id=citizen.id, title="Road under water"
    )

    # Somewhere safe to send people
    shelter = make_safe_location(
        db,
        event_id=event.id,
        location_type=SafeLocationType.SHELTER,
        capacity=200,
        current_occupancy=40,
    )

    # The citizen asks for rescue
    request = make_rescue_request(
        db,
        event_id=event.id,
        requester_id=citizen.id,
        people_count=4,
        priority=RequestPriority.CRITICAL,
    )

    # A rescue team is formed
    team = make_team(db, name="Water Rescue 1")
    make_member(db, team, leader, role=TeamMemberRole.LEADER)
    make_member(db, team, medic)

    # The coordinator assigns the team; it works the case through to completion
    assignment = make_assignment(db, request, team, assigned_by_id=coordinator.id)
    for status in (
        AssignmentStatus.EN_ROUTE,
        AssignmentStatus.ON_SCENE,
        AssignmentStatus.COMPLETED,
    ):
        assignment.status = status
        db.commit()
    request.status = RequestStatus.COMPLETED
    db.commit()

    # --- navigate the whole graph -------------------------------------
    for obj in (event, citizen, team, request, coordinator):
        db.refresh(obj)

    assert [r.id for r in event.hazard_reports] == [report.id]
    assert [s.id for s in event.safe_locations] == [shelter.id]
    assert [r.id for r in event.rescue_requests] == [request.id]
    assert {m.user.full_name for m in team.members} == {"Lee Leader", "Mo Medic"}
    assert [m.role for m in team.members if m.role == TeamMemberRole.LEADER] == [
        TeamMemberRole.LEADER
    ]
    assert request.status == RequestStatus.COMPLETED
    assert request.assignments[0].team.name == "Water Rescue 1"
    assert request.assignments[0].status == AssignmentStatus.COMPLETED
    assert request.assignments[0].assigned_by.full_name == "Dana Coordinator"
    assert [r.id for r in citizen.rescue_requests] == [request.id]
    assert [r.id for r in citizen.hazard_reports] == [report.id]
    assert [e.id for e in coordinator.created_events] == [event.id]

    # Closing the event leaves every record in place.
    db.delete(event)
    db.commit()
    assert db.get(HazardReport, report.id).event_id is None
    assert db.get(RescueRequest, request.id).event_id is None
    assert db.get(SafeLocation, shelter.id).event_id is None
    assert db.get(RescueAssignment, assignment.id) is not None
