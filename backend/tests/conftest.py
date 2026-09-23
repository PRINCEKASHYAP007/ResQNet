"""Shared pytest fixtures for the database tests.

Which database is used
----------------------
* By default the tests run against an **in-memory SQLite** database, so
  ``pytest`` works anywhere with no infrastructure.
* Set ``TEST_DATABASE_URL`` to run the very same tests against **PostgreSQL**
  (the production target), e.g.::

      TEST_DATABASE_URL=postgresql://disaster_user:disaster_pass@localhost:5432/disaster_test pytest

  PostgreSQL additionally exercises native ENUM types and reflection checks
  that SQLite cannot provide.

Safety
------
The fixtures create and **drop every table** in the target database. To make it
impossible to wipe a development database by accident, a non-SQLite
``TEST_DATABASE_URL`` must point at a database whose name contains ``test``.
The application's own ``DATABASE_URL`` is never used by these fixtures.

The Phase 2 API tests do not use these fixtures and are unaffected.
"""

import os

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  - registers every table on Base.metadata
from app.db.base import Base

SQLITE_MEMORY_URL = "sqlite+pysqlite:///:memory:"


def _resolve_test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", SQLITE_MEMORY_URL)
    parsed = make_url(url)

    if parsed.get_backend_name() != "sqlite" and "test" not in (parsed.database or "").lower():
        raise pytest.UsageError(
            "Refusing to run database tests: the database name in "
            "TEST_DATABASE_URL must contain 'test' because the tests drop all "
            f"tables. Got database={parsed.database!r}."
        )
    return url


def _build_engine(url: str) -> Engine:
    if make_url(url).get_backend_name() == "sqlite":
        engine = create_engine(
            url,
            poolclass=StaticPool,  # one shared connection => one in-memory DB
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _record):
            # SQLite ignores foreign keys unless this is switched on per connection.
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(url, pool_pre_ping=True)


@pytest.fixture()
def engine():
    """A fresh, empty schema for every test."""
    engine = _build_engine(_resolve_test_database_url())
    Base.metadata.drop_all(engine)  # clear leftovers from an aborted run
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def dialect(engine: Engine) -> str:
    """Name of the database dialect under test ('sqlite' or 'postgresql')."""
    return engine.dialect.name


@pytest.fixture()
def db(engine: Engine):
    """A session configured like the application's ``SessionLocal``."""
    session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, class_=Session
    )
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def session_factory(engine: Engine):
    """A sessionmaker bound to the per-test schema (for code under test)."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


@pytest.fixture()
def client(session_factory):
    """A ``TestClient`` for the real application, wired to the test database.

    The app's ``get_db`` dependency is overridden so requests use the same
    per-test schema (SQLite by default, PostgreSQL via ``TEST_DATABASE_URL``)
    as the ``db`` fixture. Each request gets its own session, exactly like
    production, so a missing ``commit()`` in the code under test would be
    caught rather than hidden by a shared session.
    """
    from fastapi.testclient import TestClient

    from app.db.session import get_db
    from app.main import app

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
