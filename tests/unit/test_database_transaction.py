# ============================================================
# TradePulse - Database Transaction Management Tests
# ============================================================
#
# Purpose:
# Verify automatic commit, rollback, atomicity, exception
# propagation, session cleanup and transaction recovery.
#
# Safety:
# All tests use isolated in-memory databases.
# The persistent TradePulse database is never modified.
#
# Future integration:
# These tests will run automatically through CI/CD.
# ============================================================

import pytest

from sqlalchemy import Column, Integer, String, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.database.session import create_database_engine
from app.database.transaction import database_transaction


# ------------------------------------------------------------
# Temporary database and session factory.
# ------------------------------------------------------------

@pytest.fixture
def transaction_database():

    engine = create_database_engine("sqlite:///:memory:")

    factory = sessionmaker(bind=engine)

    with engine.begin() as connection:

        connection.exec_driver_sql(
            "CREATE TABLE transaction_test ("
            "id INTEGER PRIMARY KEY, "
            "value TEXT NOT NULL UNIQUE)"
        )

    try:

        yield engine, factory

    finally:

        engine.dispose()


def insert_record(session, record_id, value):
    """Insert a temporary test record."""

    session.execute(
        text(
            "INSERT INTO transaction_test (id, value) "
            "VALUES (:id, :value)"
        ),
        {"id": record_id, "value": value},
    )


def read_records(engine):
    """Read committed test records."""

    with engine.connect() as connection:

        return [
            tuple(row)
            for row in connection.exec_driver_sql(
                "SELECT id, value "
                "FROM transaction_test ORDER BY id"
            ).all()
        ]


# ------------------------------------------------------------
# Test 1: Successful transaction.
# ------------------------------------------------------------

def test_transaction_commits_successful_operations(
    transaction_database,
):

    engine, factory = transaction_database

    with database_transaction(factory) as session:

        insert_record(session, 1, "COMMITTED")

    assert read_records(engine) == [
        (1, "COMMITTED")
    ]


# ------------------------------------------------------------
# Test 2: Failed transaction.
# ------------------------------------------------------------

def test_transaction_rolls_back_failed_operations(
    transaction_database,
):

    engine, factory = transaction_database

    with pytest.raises(RuntimeError):

        with database_transaction(factory) as session:

            insert_record(session, 1, "ROLLBACK")

            raise RuntimeError("Simulated failure")

    assert read_records(engine) == []


# ------------------------------------------------------------
# Test 3: Multiple operations must remain atomic.
# ------------------------------------------------------------

def test_transaction_multiple_operations_are_atomic(
    transaction_database,
):

    engine, factory = transaction_database

    with pytest.raises(RuntimeError):

        with database_transaction(factory) as session:

            insert_record(session, 1, "FIRST")
            insert_record(session, 2, "SECOND")
            insert_record(session, 3, "THIRD")

            raise RuntimeError("Atomic transaction failure")

    assert read_records(engine) == []


# ------------------------------------------------------------
# Test 4: Original exceptions must propagate.
# ------------------------------------------------------------

def test_transaction_propagates_original_exception(
    transaction_database,
):

    _, factory = transaction_database

    original_error = ValueError("Original transaction error")

    with pytest.raises(ValueError) as captured:

        with database_transaction(factory):

            raise original_error

    assert captured.value is original_error


# ------------------------------------------------------------
# Test 5: Previously committed records remain protected.
# ------------------------------------------------------------

def test_transaction_preserves_previous_records(
    transaction_database,
):

    engine, factory = transaction_database

    with database_transaction(factory) as session:

        insert_record(session, 1, "ORIGINAL")

    with pytest.raises(RuntimeError):

        with database_transaction(factory) as session:

            insert_record(session, 2, "FAILED")

            raise RuntimeError("Simulated failure")

    assert read_records(engine) == [
        (1, "ORIGINAL")
    ]


# ------------------------------------------------------------
# Test 6: Database constraint violations trigger rollback.
# ------------------------------------------------------------

def test_transaction_rolls_back_constraint_violation(
    transaction_database,
):

    engine, factory = transaction_database

    with pytest.raises(IntegrityError):

        with database_transaction(factory) as session:

            insert_record(session, 1, "DUPLICATE")
            insert_record(session, 2, "DUPLICATE")

    assert read_records(engine) == []


# ------------------------------------------------------------
# Test 7: Transactions recover after a failure.
# ------------------------------------------------------------

def test_transaction_recovers_after_failure(
    transaction_database,
):

    engine, factory = transaction_database

    with pytest.raises(RuntimeError):

        with database_transaction(factory) as session:

            insert_record(session, 1, "FAILED")

            raise RuntimeError("Simulated failure")

    with database_transaction(factory) as session:

        insert_record(session, 2, "RECOVERED")

    assert read_records(engine) == [
        (2, "RECOVERED")
    ]


# ------------------------------------------------------------
# Track session closure independently of transaction state.
# ------------------------------------------------------------

class TrackingSession(Session):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.close_called = False

    def close(self):

        self.close_called = True

        super().close()


# ------------------------------------------------------------
# Test 8: Session closes after successful transactions.
# ------------------------------------------------------------

def test_transaction_closes_session_after_success(
    transaction_database,
):

    engine, _ = transaction_database

    factory = sessionmaker(
        bind=engine,
        class_=TrackingSession,
    )

    with database_transaction(factory) as session:

        insert_record(session, 1, "SUCCESS")

    assert session.close_called is True
    assert not session.in_transaction()


# ------------------------------------------------------------
# Test 9: Session closes after failed transactions.
# ------------------------------------------------------------

def test_transaction_closes_session_after_failure(
    transaction_database,
):

    engine, _ = transaction_database

    factory = sessionmaker(
        bind=engine,
        class_=TrackingSession,
    )

    with pytest.raises(RuntimeError):

        with database_transaction(factory) as session:

            insert_record(session, 1, "FAILED")

            raise RuntimeError("Simulated failure")

    assert session.close_called is True
    assert not session.in_transaction()
    assert read_records(engine) == []


# ------------------------------------------------------------
# Test 10: Default application session factory.
# ------------------------------------------------------------

def test_transaction_uses_default_session_factory(
    transaction_database,
    monkeypatch,
):

    engine, factory = transaction_database

    monkeypatch.setattr(
        "app.database.transaction.get_session_factory",
        lambda: factory,
    )

    with database_transaction() as session:

        insert_record(session, 1, "DEFAULT_FACTORY")

    assert read_records(engine) == [
        (1, "DEFAULT_FACTORY")
    ]


# ------------------------------------------------------------
# Test 11: Empty transactions complete safely.
# ------------------------------------------------------------

def test_empty_transaction_completes_safely(
    transaction_database,
):

    engine, factory = transaction_database

    with database_transaction(factory):

        pass

    assert read_records(engine) == []


# ------------------------------------------------------------
# Test 12: Commit-time ORM failures trigger rollback.
# ------------------------------------------------------------

def test_transaction_rolls_back_commit_time_failure(
    transaction_database,
):

    engine, factory = transaction_database

    TestBase = declarative_base()

    class TestRecord(TestBase):

        __tablename__ = "transaction_test"

        id = Column(Integer, primary_key=True)

        value = Column(
            String,
            nullable=False,
            unique=True,
        )

    with pytest.raises(IntegrityError):

        with database_transaction(factory) as session:

            session.add_all(
                [
                    TestRecord(id=1, value="DUPLICATE"),
                    TestRecord(id=2, value="DUPLICATE"),
                ]
            )

            # No explicit flush or commit.
            # The managed transaction attempts to commit
            # when the context manager exits.

    assert read_records(engine) == []

    with database_transaction(factory) as session:

        insert_record(session, 3, "RECOVERED")

    assert read_records(engine) == [
        (3, "RECOVERED")
    ]
