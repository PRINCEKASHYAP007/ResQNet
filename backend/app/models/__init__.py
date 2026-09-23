"""Database models package.

Importing this package registers every model on ``Base.metadata``. Anything
that needs the complete schema (``Base.metadata.create_all``, a migration
tool's ``target_metadata``, the test suite) should ``import app.models``.
"""

from app.db.base import Base
from app.models.disaster_event import DisasterEvent
from app.models.enums import (
    ACTIVE_ASSIGNMENT_STATUSES,
    AssignmentStatus,
    EventStatus,
    HazardType,
    ReportStatus,
    RequestPriority,
    RequestStatus,
    SafeLocationStatus,
    SafeLocationType,
    SeverityLevel,
    TeamMemberRole,
    TeamStatus,
    TeamType,
    UserRole,
)
from app.models.hazard_report import HazardReport
from app.models.rescue_assignment import RescueAssignment
from app.models.rescue_request import RescueRequest
from app.models.rescue_team import RescueTeam
from app.models.safe_location import SafeLocation
from app.models.team_member import TeamMember
from app.models.user import User

__all__ = [
    "Base",
    # models
    "User",
    "DisasterEvent",
    "HazardReport",
    "RescueRequest",
    "RescueTeam",
    "TeamMember",
    "RescueAssignment",
    "SafeLocation",
    # enums
    "ACTIVE_ASSIGNMENT_STATUSES",
    "AssignmentStatus",
    "EventStatus",
    "HazardType",
    "ReportStatus",
    "RequestPriority",
    "RequestStatus",
    "SafeLocationStatus",
    "SafeLocationType",
    "SeverityLevel",
    "TeamMemberRole",
    "TeamStatus",
    "TeamType",
    "UserRole",
]
