# ============================================================
# TradePulse - Database Transaction Management
# ============================================================
#
# Purpose:
# Provide reusable database transaction management with
# automatic commit, rollback and session cleanup.
#
# Safety:
# Failed database operations must not leave partially
# committed financial records.
#
# Future integration:
# Market data ingestion, strategy results, risk assessments,
# trading signals, paper trading and audit records.
#
# Important:
# External API calls and notifications are not transactional.
# Avoid holding database transactions open during network calls.
# ============================================================

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session, sessionmaker

from app.database.session import get_session_factory


@contextmanager
def database_transaction(
    session_factory: sessionmaker[Session] | None = None,
) -> Iterator[Session]:
    """
    Provide a managed database transaction.

    Successful operations are committed automatically.

    Failed operations are rolled back automatically,
    and the original exception is propagated.

    Database sessions are always closed.

    A custom session factory can be supplied for isolated
    automated testing.
    """

    factory = (
        session_factory
        if session_factory is not None
        else get_session_factory()
    )

    with factory() as session:

        with session.begin():

            yield session
