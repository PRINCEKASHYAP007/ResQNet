"""Allow optional coordinates for rescue requests."""
import sqlalchemy as sa
from alembic import op


revision = "b7d2e9f4a610"
down_revision = "c9af4ce88a27"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "rescue_requests",
        "latitude",
        existing_type=None,
        nullable=True,
    )

    op.alter_column(
        "rescue_requests",
        "longitude",
        existing_type=None,
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "rescue_requests",
        "longitude",
        existing_type=sa.Float(),
        nullable=False,
    )

    op.alter_column(
        "rescue_requests",
        "latitude",
        existing_type=sa.Float(),
        nullable=False,
    )