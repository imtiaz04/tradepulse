# ============================================================
# TradePulse - Database URL Unit Tests
# ============================================================
# Purpose:
# Verify portable database path resolution and ensure that
# database configuration behaves consistently across different
# working directories and supported URL formats.
#
# Future integration:
# These tests protect database engine configuration,
# database migrations and deployment portability.
# ============================================================

from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from app.core.config import PROJECT_ROOT
from app.database.database_url import (
    resolve_database_url,
    get_database_url,
)


def test_relative_database_path():
    """Relative paths must resolve against the project root."""

    url = resolve_database_url(
        "sqlite:///./data/tradepulse.db"
    )

    expected = (PROJECT_ROOT / "data/tradepulse.db").resolve()

    assert Path(url.database) == expected


def test_absolute_database_path(tmp_path):
    """Absolute paths must remain independent of the project."""

    database = tmp_path / "test.db"

    url = resolve_database_url(
        f"sqlite:///{database.as_posix()}"
    )

    assert Path(url.database) == database.resolve()


def test_different_working_directory(tmp_path, monkeypatch):
    """Changing the working directory must not change the path."""

    monkeypatch.chdir(tmp_path)

    url = resolve_database_url(
        "sqlite:///./data/tradepulse.db"
    )

    expected = (PROJECT_ROOT / "data/tradepulse.db").resolve()

    assert Path(url.database) == expected


def test_in_memory_database():
    """In-memory databases must remain unchanged."""

    original = make_url("sqlite:///:memory:")

    assert resolve_database_url(original) == original


def test_empty_sqlite_database_url():
    """An empty SQLite database URL must remain unchanged."""

    original = make_url("sqlite://")

    assert resolve_database_url(original) == original


def test_home_directory_expansion(tmp_path, monkeypatch):
    """Home directory paths must expand dynamically."""

    monkeypatch.setenv("HOME", str(tmp_path))

    url = resolve_database_url(
        "sqlite:///~/tradepulse.db"
    )

    assert Path(url.database) == (
        tmp_path / "tradepulse.db"
    ).resolve()


def test_postgresql_url_preservation():
    """Non-SQLite database URLs must remain unchanged."""

    original = make_url(
        "postgresql://testuser:testpassword@localhost/testdb"
    )

    assert resolve_database_url(original) == original


def test_query_parameters_preserved():
    """Database connection options must not be lost."""

    original = make_url(
        "sqlite:///./data/tradepulse.db?timeout=30"
    )

    resolved = resolve_database_url(original)

    assert resolved.query == original.query
    assert resolved.query["timeout"] == "30"


def test_unsupported_sqlite_file_uri():
    """Unsupported SQLite file URI connections must be rejected."""

    with pytest.raises(
        ValueError,
        match="SQLite file URI"
    ):
        resolve_database_url(
            "sqlite:///file:tradepulse.db?uri=true"
        )


def test_application_database_configuration(monkeypatch):
    """Application settings must integrate with URL resolution."""

    from app.database import database_url

    class TestSettings:
        database_url = "sqlite:///./data/tradepulse.db"

    monkeypatch.setattr(
        database_url,
        "get_settings",
        lambda: TestSettings()
    )

    url = get_database_url()

    assert Path(url.database) == (
        PROJECT_ROOT / "data/tradepulse.db"
    ).resolve()


def test_resolution_does_not_create_database(tmp_path):
    """Resolving a URL must not create a database file."""

    database = tmp_path / "not_created.db"

    resolve_database_url(
        f"sqlite:///{database.as_posix()}"
    )

    assert not database.exists()
