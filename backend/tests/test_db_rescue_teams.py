"""Tests for the RescueTeam and TeamMember models."""

import pytest

from app.models import TeamMemberRole, TeamStatus, TeamType
from tests.helpers import make_member, make_team, make_user, rejected


# --------------------------------------------------------------------------
# RescueTeam
# --------------------------------------------------------------------------


def test_team_defaults(db):
    team = make_team(db)
    db.refresh(team)

    assert team.id is not None
    assert team.team_type == TeamType.GENERAL
    assert team.status == TeamStatus.AVAILABLE
    assert team.is_active is True
    assert team.latitude is None and team.longitude is None
    assert team.members == []
    assert team.assignments == []


@pytest.mark.parametrize("team_type", list(TeamType))
def test_every_team_type_can_be_stored(db, team_type):
    team = make_team(db, team_type=team_type)
    db.refresh(team)
    assert team.team_type == team_type


@pytest.mark.parametrize("status", list(TeamStatus))
def test_every_team_status_can_be_stored(db, status):
    team = make_team(db, status=status)
    db.refresh(team)
    assert team.status == status


def test_team_name_must_be_unique(db):
    make_team(db, name="Alpha")

    with rejected(db):
        make_team(db, name="Alpha")


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_team_name_is_rejected(db, blank):
    with rejected(db):
        make_team(db, name=blank)


@pytest.mark.parametrize(
    "lat, lon", [(28.6, None), (None, 77.2)], ids=["lat-only", "lon-only"]
)
def test_position_must_have_both_coordinates_or_neither(db, lat, lon):
    with rejected(db):
        make_team(db, latitude=lat, longitude=lon)


def test_team_position_with_both_coordinates_is_accepted(db):
    team = make_team(db, latitude=28.6, longitude=77.2)
    assert (team.latitude, team.longitude) == (28.6, 77.2)


def test_team_can_be_deactivated_without_deleting(db):
    team = make_team(db)
    team.is_active = False
    db.commit()
    db.refresh(team)
    assert team.is_active is False


# --------------------------------------------------------------------------
# TeamMember
# --------------------------------------------------------------------------


def test_member_defaults_to_member_role(db):
    team, user = make_team(db), make_user(db)
    membership = make_member(db, team, user)
    db.refresh(membership)

    assert membership.role == TeamMemberRole.MEMBER
    assert membership.created_at is not None


def test_membership_relationships_work_in_both_directions(db):
    team, user = make_team(db), make_user(db)
    membership = make_member(db, team, user)
    db.refresh(team)
    db.refresh(user)

    assert membership.team.id == team.id
    assert membership.user.id == user.id
    assert [m.id for m in team.members] == [membership.id]
    assert [m.id for m in user.team_memberships] == [membership.id]


def test_user_cannot_join_the_same_team_twice(db):
    team, user = make_team(db), make_user(db)
    make_member(db, team, user)

    with rejected(db):
        make_member(db, team, user)


def test_user_can_belong_to_several_teams(db):
    user = make_user(db)
    make_member(db, make_team(db), user)
    make_member(db, make_team(db), user)
    db.refresh(user)

    assert len(user.team_memberships) == 2


def test_team_can_have_many_regular_members(db):
    team = make_team(db)
    for _ in range(4):
        make_member(db, team, make_user(db))
    db.refresh(team)

    assert len(team.members) == 4


def test_team_cannot_have_two_leaders(db):
    team = make_team(db)
    make_member(db, team, make_user(db), role=TeamMemberRole.LEADER)

    with rejected(db):
        make_member(db, team, make_user(db), role=TeamMemberRole.LEADER)


def test_promoting_a_second_member_to_leader_is_rejected(db):
    team = make_team(db)
    make_member(db, team, make_user(db), role=TeamMemberRole.LEADER)
    other = make_member(db, team, make_user(db))

    with rejected(db):
        other.role = TeamMemberRole.LEADER
        db.commit()


def test_leadership_can_be_handed_over(db):
    team = make_team(db)
    old = make_member(db, team, make_user(db), role=TeamMemberRole.LEADER)
    new = make_member(db, team, make_user(db))

    old.role = TeamMemberRole.MEMBER
    db.commit()
    new.role = TeamMemberRole.LEADER
    db.commit()
    db.refresh(new)

    assert new.role == TeamMemberRole.LEADER


def test_different_teams_can_each_have_a_leader(db):
    make_member(db, make_team(db), make_user(db), role=TeamMemberRole.LEADER)
    second = make_member(db, make_team(db), make_user(db), role=TeamMemberRole.LEADER)
    assert second.id is not None


def test_same_user_can_lead_two_teams(db):
    user = make_user(db)
    make_member(db, make_team(db), user, role=TeamMemberRole.LEADER)
    second = make_member(db, make_team(db), user, role=TeamMemberRole.LEADER)
    assert second.id is not None
