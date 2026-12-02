# ============================================================
# TradePulse - Database Engine and Session Unit Tests
# ============================================================
# Purpose:
# Verify database connectivity, session lifecycle,
# transaction integrity and persistent storage.
#
# Safety:
# Tests use isolated temporary or in-memory databases.
# The actual TradePulse database must not be modified.
#
# Future integration:
# Protect market data, trading signals, risk assessments,
# paper trades and manually recorded trading history.
# ============================================================

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import session as db


@pytest.fixture
def engine():
    """Provide an isolated in-memory database engine."""

    test_engine = db.create_database_engine(
        "sqlite:///:memory:"
    )

    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture
def session_factory(engine):
    """Provide an isolated database session factory."""

    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )


def test_engine_creation(engine):
    """Verify that a valid SQLAlchemy engine is created."""

    assert isinstance(engine, Engine)
    assert engine.url.get_backend_name() == "sqlite"
    assert engine.hide_parameters is True


def test_database_connectivity(engine):
    """Verify database connectivity."""

    assert db.check_database_connection(engine) is True


def test_foreign_key_enforcement(engine):
    """Verify SQLite foreign key protection."""

    with engine.connect() as connection:
        result = connection.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one()

        assert result == 1


def test_connection_timeout(engine):
    """Verify the configured SQLite lock timeout."""

    with engine.connect() as connection:
        result = connection.execute(
            text("PRAGMA busy_timeout")
        ).scalar_one()

        assert result == 30000


def test_portable_database_location(tmp_path):
    """Verify that the engine uses the requested database."""

    database = tmp_path / "test.db"

    test_engine = db.create_database_engine(
        f"sqlite:///{database.as_posix()}"
    )

    try:
        assert Path(test_engine.url.database) == database

        # Engine creation alone must not create the file.
        assert not database.exists()

    finally:
        test_engine.dispose()


def test_session_creation(session_factory):
    """Verify session creation and SQL execution."""

    with session_factory() as session:
        assert isinstance(session, Session)

        result = session.execute(
            text("SELECT 1")
        ).scalar_one()

        assert result == 1


def test_shared_engine(monkeypatch):
    """Verify that the application reuses its engine."""

    db.get_engine.cache_clear()

    monkeypatch.setattr(
        db,
        "get_database_url",
        lambda: "sqlite:///:memory:",
    )

    first = db.get_engine()

    try:
        second = db.get_engine()

        assert first is second

    finally:
        first.dispose()
        db.get_engine.cache_clear()


def test_shared_session_factory(engine, monkeypatch):
    """Verify that the session factory is reused."""

    db.get_session_factory.cache_clear()

    monkeypatch.setattr(
        db,
        "get_engine",
        lambda: engine,
    )

    try:
        first = db.get_session_factory()
        second = db.get_session_factory()

        assert first is second

    finally:
        db.get_session_factory.cache_clear()


def test_transaction_commit(engine, session_factory):
    """Verify that committed records are saved."""

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE test_records "
                "(id INTEGER PRIMARY KEY, value TEXT)"
            )
        )

    with session_factory() as session:
        session.execute(
            text(
                "INSERT INTO test_records (value) "
                "VALUES ('committed')"
            )
        )

        session.commit()

    with session_factory() as session:
        result = session.execute(
            text("SELECT value FROM test_records")
        ).scalar_one()

        assert result == "committed"


def test_transaction_rollback(
    engine, session_factory, monkeypatch
):
    """Verify rollback when an application operation fails."""

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE test_records "
                "(id INTEGER PRIMARY KEY, value TEXT)"
            )
        )

    monkeypatch.setattr(
        db,
        "get_session_factory",
        lambda: session_factory,
    )

    dependency = db.get_db()
    session = next(dependency)

    session.execute(
        text(
            "INSERT INTO test_records (value) "
            "VALUES ('uncommitted')"
        )
    )

    with pytest.raises(RuntimeError, match="Simulated failure"):
        dependency.throw(RuntimeError("Simulated failure"))

    with session_factory() as verification_session:
        count = verification_session.execute(
            text("SELECT COUNT(*) FROM test_records")
        ).scalar_one()

        assert count == 0


def test_session_cleanup(session_factory, monkeypatch):
    """Verify that the dependency closes its session."""

    session = session_factory()
    original_close = session.close
    closed = []

    def tracked_close():
        closed.append(True)
        original_close()

    monkeypatch.setattr(session, "close", tracked_close)

    monkeypatch.setattr(
        db,
        "get_session_factory",
        lambda: lambda: session,
    )

    dependency = db.get_db()

    assert next(dependency) is session

    dependency.close()

    assert closed == [True]


def test_database_persistence(tmp_path):
    """Verify that committed data survives engine disposal."""

    database = tmp_path / "persistence.db"
    url = f"sqlite:///{database.as_posix()}"

    first_engine = db.create_database_engine(url)

    try:
        with first_engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE test_records "
                    "(id INTEGER PRIMARY KEY, value TEXT)"
                )
            )

            connection.execute(
                text(
                    "INSERT INTO test_records (value) "
                    "VALUES ('persistent')"
                )
            )
    finally:
        first_engine.dispose()

    assert database.exists()

    second_engine = db.create_database_engine(url)

    try:
        with second_engine.connect() as connection:
            result = connection.execute(
                text("SELECT value FROM test_records")
            ).scalar_one()

            assert result == "persistent"

    finally:
        second_engine.dispose()
