"""Tests for the SafeLocation model."""

import pytest

from app.models import SafeLocationStatus, SafeLocationType
from tests.helpers import make_event, make_safe_location, rejected


def test_safe_location_defaults(db):
    place = make_safe_location(db)
    db.refresh(place)

    assert place.id is not None
    assert place.status == SafeLocationStatus.OPEN
    assert place.current_occupancy == 0
    assert place.event_id is None
    assert place.address is None


@pytest.mark.parametrize("kind", list(SafeLocationType))
def test_every_location_type_can_be_stored(db, kind):
    place = make_safe_location(db, location_type=kind)
    db.refresh(place)
    assert place.location_type == kind


@pytest.mark.parametrize("status", list(SafeLocationStatus))
def test_every_status_can_be_stored(db, status):
    place = make_safe_location(db, status=status)
    db.refresh(place)
    assert place.status == status


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_name_is_rejected(db, blank):
    with rejected(db):
        make_safe_location(db, name=blank)


def test_negative_capacity_is_rejected(db):
    with rejected(db):
        make_safe_location(db, capacity=-1, current_occupancy=0)


def test_negative_occupancy_is_rejected(db):
    with rejected(db):
        make_safe_location(db, capacity=10, current_occupancy=-1)


def test_occupancy_above_capacity_is_rejected(db):
    with rejected(db):
        make_safe_location(db, capacity=10, current_occupancy=11)


@pytest.mark.parametrize("capacity, occupancy", [(10, 0), (10, 9), (10, 10), (0, 0)])
def test_occupancy_up_to_capacity_is_accepted(db, capacity, occupancy):
    place = make_safe_location(db, capacity=capacity, current_occupancy=occupancy)
    assert place.current_occupancy == occupancy


def test_occupancy_update_that_exceeds_capacity_is_rejected(db):
    place = make_safe_location(db, capacity=5, current_occupancy=5)

    with rejected(db):
        place.current_occupancy = 6
        db.commit()


def test_shelter_can_belong_to_an_event_and_hospital_can_be_standalone(db):
    event = make_event(db)
    shelter = make_safe_location(db, event_id=event.id)
    hospital = make_safe_location(db, location_type=SafeLocationType.HOSPITAL)
    db.refresh(shelter)

    assert shelter.event.id == event.id
    assert hospital.event_id is None
