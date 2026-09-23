"""Declarative base shared by every SQLAlchemy model.

The naming convention gives every index and constraint a predictable name.
That matters for two reasons: error messages/tests can refer to constraints by
name, and a future migration tool (e.g. Alembic) can drop or alter them
without guessing at auto-generated names.

Explicitly named indexes and unique constraints keep their given name; check
constraints are prefixed with the table name (``ck_<table>_<name>``) so the
short names used in the models stay unique database-wide.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
