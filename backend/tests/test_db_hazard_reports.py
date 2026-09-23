"""Tests for the HazardReport model."""

import pytest

from app.models import HazardReport, ReportStatus
from tests.helpers import make_event, make_hazard_report, make_user, rejected


def test_report_defaults(db):
    report = make_hazard_report(db)
    db.refresh(report)

    assert report.id is not None
    assert report.status == ReportStatus.PENDING
    assert report.event_id is None
    assert report.reporter_id is None
    assert report.description is None


@pytest.mark.parametrize("status", list(ReportStatus))
def test_every_report_status_can_be_stored(db, status):
    report = make_hazard_report(db, status=status)
    db.refresh(report)
    assert report.status == status


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_title_is_rejected(db, blank):
    with rejected(db):
        make_hazard_report(db, title=blank)


def test_report_can_exist_without_event_or_reporter(db):
    """Anonymous / not-yet-triaged reports are valid."""
    assert make_hazard_report(db, event_id=None, reporter_id=None).id is not None


def test_report_links_to_event_and_reporter(db):
    event = make_event(db)
    reporter = make_user(db)
    report = make_hazard_report(db, event_id=event.id, reporter_id=reporter.id)
    db.refresh(report)

    assert report.event.id == event.id
    assert report.reporter.id == reporter.id
    assert [r.id for r in reporter.hazard_reports] == [report.id]


def test_reports_for_an_event_can_be_queried_by_status(db):
    event = make_event(db)
    pending = make_hazard_report(db, event_id=event.id)
    verified = make_hazard_report(db, event_id=event.id, status=ReportStatus.VERIFIED)
    make_hazard_report(db)  # unrelated report

    rows = (
        db.query(HazardReport)
        .filter(
            HazardReport.event_id == event.id,
            HazardReport.status == ReportStatus.VERIFIED,
        )
        .all()
    )

    assert [r.id for r in rows] == [verified.id]
    assert pending.id != verified.id
