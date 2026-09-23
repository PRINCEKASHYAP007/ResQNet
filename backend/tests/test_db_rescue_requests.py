"""Tests for the RescueRequest model."""

import pytest

from app.models import RequestPriority, RequestStatus, RescueRequest
from tests.helpers import make_event, make_rescue_request, make_user, rejected


def test_request_defaults(db):
    request = make_rescue_request(db)
    db.refresh(request)

    assert request.id is not None
    assert request.people_count == 1
    assert request.priority == RequestPriority.MEDIUM
    assert request.status == RequestStatus.PENDING
    assert request.event_id is None
    assert request.requester_id is None
    assert request.assignments == []


@pytest.mark.parametrize("priority", list(RequestPriority))
def test_every_priority_can_be_stored(db, priority):
    request = make_rescue_request(db, priority=priority)
    db.refresh(request)
    assert request.priority == priority


@pytest.mark.parametrize("status", list(RequestStatus))
def test_every_status_can_be_stored(db, status):
    request = make_rescue_request(db, status=status)
    db.refresh(request)
    assert request.status == status


@pytest.mark.parametrize("count", [0, -1, -50])
def test_people_count_below_one_is_rejected(db, count):
    with rejected(db):
        make_rescue_request(db, people_count=count)


def test_people_count_of_many_is_accepted(db):
    assert make_rescue_request(db, people_count=40).people_count == 40


def test_request_can_be_made_without_a_registered_requester(db):
    """E.g. a request phoned in on someone's behalf."""
    request = make_rescue_request(db, requester_id=None, contact_phone="+91 98000 00000")
    assert request.requester_id is None
    assert request.contact_phone == "+91 98000 00000"


def test_request_links_to_event_and_requester(db):
    event = make_event(db)
    requester = make_user(db)
    request = make_rescue_request(db, event_id=event.id, requester_id=requester.id)
    db.refresh(request)

    assert request.event.id == event.id
    assert request.requester.id == requester.id
    assert [r.id for r in requester.rescue_requests] == [request.id]


def test_open_requests_can_be_queried_by_status_and_priority(db):
    critical = make_rescue_request(db, priority=RequestPriority.CRITICAL)
    make_rescue_request(db, priority=RequestPriority.LOW)
    make_rescue_request(
        db, priority=RequestPriority.CRITICAL, status=RequestStatus.COMPLETED
    )

    rows = (
        db.query(RescueRequest)
        .filter(
            RescueRequest.status == RequestStatus.PENDING,
            RescueRequest.priority == RequestPriority.CRITICAL,
        )
        .all()
    )

    assert [r.id for r in rows] == [critical.id]
