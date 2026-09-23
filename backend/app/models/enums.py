"""Domain enumerations used by the database models.

Each enum is a ``StrEnum`` so members compare equal to their string value and
serialise cleanly to JSON later on. The *value* (lowercase) is what is stored
in the database, not the member name.

Note for PostgreSQL: these become native ``ENUM`` types. Adding a value later
needs ``ALTER TYPE ... ADD VALUE``; removing one needs a type rebuild. Keep
that in mind when a migration tool is introduced.
"""

from enum import StrEnum


class UserRole(StrEnum):
    """Role of a platform user (data only - no authorisation logic yet)."""

    CITIZEN = "citizen"
    RESCUER = "rescuer"
    COORDINATOR = "coordinator"
    ADMIN = "admin"


class HazardType(StrEnum):
    """Kind of hazard. Shared by disaster events and hazard reports."""

    FLOOD = "flood"
    EARTHQUAKE = "earthquake"
    CYCLONE = "cyclone"
    WILDFIRE = "wildfire"
    LANDSLIDE = "landslide"
    TSUNAMI = "tsunami"
    HEATWAVE = "heatwave"
    OTHER = "other"


class SeverityLevel(StrEnum):
    """How severe an event or a reported hazard is."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class EventStatus(StrEnum):
    """Lifecycle of a disaster event."""

    MONITORING = "monitoring"
    ACTIVE = "active"
    CONTAINED = "contained"
    RESOLVED = "resolved"


class ReportStatus(StrEnum):
    """Moderation/lifecycle state of a hazard report."""

    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    RESOLVED = "resolved"


class RequestPriority(StrEnum):
    """Triage priority of a rescue request."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RequestStatus(StrEnum):
    """Lifecycle of a rescue request."""

    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TeamType(StrEnum):
    """Speciality of a rescue team."""

    SEARCH_AND_RESCUE = "search_and_rescue"
    MEDICAL = "medical"
    FIRE = "fire"
    WATER_RESCUE = "water_rescue"
    LOGISTICS = "logistics"
    GENERAL = "general"


class TeamStatus(StrEnum):
    """Availability of a rescue team."""

    AVAILABLE = "available"
    DEPLOYED = "deployed"
    OFF_DUTY = "off_duty"


class TeamMemberRole(StrEnum):
    """Role of a user within a rescue team."""

    LEADER = "leader"
    MEMBER = "member"


class AssignmentStatus(StrEnum):
    """Lifecycle of a team's assignment to a rescue request."""

    ASSIGNED = "assigned"
    EN_ROUTE = "en_route"
    ON_SCENE = "on_scene"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


#: Assignment states in which the assignment is still "live".
ACTIVE_ASSIGNMENT_STATUSES = (
    AssignmentStatus.ASSIGNED,
    AssignmentStatus.EN_ROUTE,
    AssignmentStatus.ON_SCENE,
)


class SafeLocationType(StrEnum):
    """Kind of safe location."""

    SHELTER = "shelter"
    HOSPITAL = "hospital"
    EVACUATION_POINT = "evacuation_point"
    SUPPLY_DEPOT = "supply_depot"


class SafeLocationStatus(StrEnum):
    """Operational state of a safe location."""

    OPEN = "open"
    FULL = "full"
    CLOSED = "closed"
