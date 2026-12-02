# ============================================================
# TradePulse - Database Initialization Integration Tests
# ============================================================
#
# Purpose:
# Verify portable database initialization, migration safety,
# asset registration and duplicate prevention.
#
# Safety:
# All tests use isolated temporary SQLite databases.
# The persistent TradePulse database is never modified.
#
# Future integration:
# Automated CI/CD and fresh GitHub clone verification.
# ============================================================

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_REVISION = "4a39520ce658"

EXPECTED_TABLES = {
    "asset_categories",
    "assets",
    "market_ticks",
    "market_candles",
    "alembic_version",
}

EXPECTED_ASSETS = {
    "XAUUSD",
    "XAGUSD",
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "BTCUSD",
    "ETHUSD",
    "SPY",
    "QQQ",
}

EXPECTED_CATEGORIES = {
    "METAL",
    "FOREX",
    "CRYPTO",
    "STOCK",
    "ETF",
    "INDEX",
    "COMMODITY",
    "FUTURES",
    "OPTION",
    "BOND",
}


# ------------------------------------------------------------
# Execute setup scripts against isolated temporary databases.
# ------------------------------------------------------------

def run_script(
    script_name,
    database_path,
    *,
    cwd=None,
    supported_assets=None,
    expect_success=True,
):

    database_path = database_path.resolve()

    production_path = (
        PROJECT_ROOT / "data" / "tradepulse.db"
    ).resolve()

    assert database_path != production_path

    environment = os.environ.copy()

    environment.update(
        {
            "DATABASE_URL": f"sqlite:///{database_path}",
            "PYTHONPATH": str(PROJECT_ROOT / "backend"),
            "TRADING_MODE": "paper",
            "AUTO_TRADE_ENABLED": "false",
            "LIVE_TRADING_ENABLED": "false",
            "SUPPORTED_ASSETS": json.dumps(
                sorted(EXPECTED_ASSETS)
                if supported_assets is None
                else supported_assets
            ),
        }
    )

    # Confirm the application resolves the intended test path.

    preflight = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from app.database.database_url "
                "import get_database_url; "
                "print(get_database_url().database)"
            ),
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )

    assert Path(
        preflight.stdout.strip()
    ).resolve() == database_path

    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / script_name),
        ],
        cwd=cwd or PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )

    if expect_success:

        assert result.returncode == 0, (
            result.stdout + result.stderr
        )

    else:

        assert result.returncode != 0

    return result


def query(database_path, statement, parameters=()):
    """Execute SQL against a temporary database."""

    # mode=rw prevents accidental database creation.

    connection = sqlite3.connect(
        database_path.resolve().as_uri() + "?mode=rw",
        uri=True,
    )

    try:

        connection.execute("PRAGMA foreign_keys = ON")

        cursor = connection.execute(
            statement,
            parameters,
        )

        rows = cursor.fetchall()

        connection.commit()

        return rows

    finally:

        connection.close()


def count_records(database_path, table_name):
    """Count records in a known application table."""

    assert table_name in EXPECTED_TABLES

    return query(
        database_path,
        f"SELECT COUNT(*) FROM {table_name}",
    )[0][0]


@pytest.fixture
def initialized_database(tmp_path):

    database_path = tmp_path / "initialization_test.db"

    run_script(
        "initialize_database.py",
        database_path,
    )

    return database_path


@pytest.fixture
def seeded_database(initialized_database):

    run_script(
        "seed_assets.py",
        initialized_database,
    )

    return initialized_database


# ------------------------------------------------------------
# Database initialization tests.
# ------------------------------------------------------------

def test_initialize_new_database(tmp_path):

    database_path = tmp_path / "new_database.db"

    assert not database_path.exists()

    run_script(
        "initialize_database.py",
        database_path,
    )

    assert database_path.is_file()
    assert database_path.stat().st_size > 0


def test_initialization_creates_required_tables(
    initialized_database,
):

    tables = {
        row[0]
        for row in query(
            initialized_database,
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table'",
        )
    }

    assert tables == EXPECTED_TABLES


def test_initialization_applies_correct_revision(
    initialized_database,
):

    assert query(
        initialized_database,
        "SELECT version_num FROM alembic_version",
    ) == [(EXPECTED_REVISION,)]


def test_initialized_database_integrity(
    initialized_database,
):

    assert query(
        initialized_database,
        "PRAGMA integrity_check",
    ) == [("ok",)]

    assert query(
        initialized_database,
        "PRAGMA foreign_key_check",
    ) == []


def test_repeated_initialization_preserves_records(
    seeded_database,
):

    run_script(
        "initialize_database.py",
        seeded_database,
    )

    assert count_records(
        seeded_database,
        "asset_categories",
    ) == 10

    assert count_records(
        seeded_database,
        "assets",
    ) == 9


# ------------------------------------------------------------
# Asset registration tests.
# ------------------------------------------------------------

def test_seed_registers_all_categories(
    seeded_database,
):

    categories = {
        row[0]
        for row in query(
            seeded_database,
            "SELECT code FROM asset_categories",
        )
    }

    assert categories == EXPECTED_CATEGORIES


def test_seed_registers_all_configured_assets(
    seeded_database,
):

    assets = {
        row[0]
        for row in query(
            seeded_database,
            "SELECT symbol FROM assets",
        )
    }

    assert assets == EXPECTED_ASSETS


def test_repeated_seed_does_not_create_duplicates(
    seeded_database,
):

    result = run_script(
        "seed_assets.py",
        seeded_database,
    )

    assert "Categories created:  0" in result.stdout
    assert "Assets created:      0" in result.stdout

    assert count_records(
        seeded_database,
        "asset_categories",
    ) == 10

    assert count_records(
        seeded_database,
        "assets",
    ) == 9


def test_seed_preserves_custom_asset_settings(
    seeded_database,
):

    query(
        seeded_database,
        "UPDATE assets "
        "SET price_precision = 4, is_active = 0 "
        "WHERE symbol = 'XAUUSD'",
    )

    run_script(
        "seed_assets.py",
        seeded_database,
    )

    assert query(
        seeded_database,
        "SELECT price_precision, is_active "
        "FROM assets WHERE symbol = 'XAUUSD'",
    ) == [(4, 0)]


def test_seed_preserves_existing_categories(
    seeded_database,
):

    query(
        seeded_database,
        "UPDATE asset_categories "
        "SET name = 'Customized Metals', is_active = 0 "
        "WHERE code = 'METAL'",
    )

    run_script(
        "seed_assets.py",
        seeded_database,
    )

    assert query(
        seeded_database,
        "SELECT name, is_active "
        "FROM asset_categories WHERE code = 'METAL'",
    ) == [("Customized Metals", 0)]


# ------------------------------------------------------------
# Failure handling and configuration tests.
# ------------------------------------------------------------

def test_seed_rejects_missing_database(tmp_path):

    database_path = tmp_path / "missing_database.db"

    result = run_script(
        "seed_assets.py",
        database_path,
        expect_success=False,
    )

    assert "Database does not exist" in result.stderr

    assert not database_path.exists()


def test_seed_rejects_outdated_migration(
    initialized_database,
):

    query(
        initialized_database,
        "UPDATE alembic_version "
        "SET version_num = 'outdated_revision'",
    )

    result = run_script(
        "seed_assets.py",
        initialized_database,
        expect_success=False,
    )

    assert "migration revision mismatch" in result.stderr

    assert count_records(
        initialized_database,
        "assets",
    ) == 0


def test_seed_rejects_unknown_configured_asset(
    initialized_database,
):

    result = run_script(
        "seed_assets.py",
        initialized_database,
        supported_assets=["XAUUSD", "UNKNOWN_ASSET"],
        expect_success=False,
    )

    assert "Missing asset definitions" in result.stderr

    assert count_records(
        initialized_database,
        "assets",
    ) == 0

    assert count_records(
        initialized_database,
        "asset_categories",
    ) == 0


def test_seed_respects_configured_asset_selection(
    initialized_database,
):

    run_script(
        "seed_assets.py",
        initialized_database,
        supported_assets=["XAUUSD", "BTCUSD"],
    )

    assets = {
        row[0]
        for row in query(
            initialized_database,
            "SELECT symbol FROM assets",
        )
    }

    assert assets == {"XAUUSD", "BTCUSD"}


def test_seed_does_not_create_fake_market_data(
    seeded_database,
):

    assert count_records(
        seeded_database,
        "market_ticks",
    ) == 0

    assert count_records(
        seeded_database,
        "market_candles",
    ) == 0


# ------------------------------------------------------------
# Portability and migration safety tests.
# ------------------------------------------------------------

def test_initialization_from_different_directory(
    tmp_path,
):

    database_path = tmp_path / "portable_database.db"

    external_directory = tmp_path / "external_directory"

    external_directory.mkdir()

    run_script(
        "initialize_database.py",
        database_path,
        cwd=external_directory,
    )

    run_script(
        "seed_assets.py",
        database_path,
        cwd=external_directory,
    )

    assert database_path.is_file()

    assert count_records(
        database_path,
        "assets",
    ) == 9


def test_initialization_rejects_outdated_database(
    initialized_database,
):

    query(
        initialized_database,
        "UPDATE alembic_version "
        "SET version_num = 'outdated_revision'",
    )

    result = run_script(
        "initialize_database.py",
        initialized_database,
        expect_success=False,
    )

    assert "schema upgrade" in result.stderr

    assert query(
        initialized_database,
        "SELECT version_num FROM alembic_version",
    ) == [("outdated_revision",)]


# ------------------------------------------------------------
# Database permission protection tests.
# These Unix permission checks are skipped on Windows.
# ------------------------------------------------------------

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX file permissions required",
)
def test_new_database_permissions(tmp_path):

    database_path = tmp_path / "secure_database.db"

    run_script(
        "initialize_database.py",
        database_path,
    )

    assert database_path.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX directory permissions required",
)
def test_new_database_directory_permissions(tmp_path):

    database_path = (
        tmp_path / "private_data" / "secure_database.db"
    )

    run_script(
        "initialize_database.py",
        database_path,
    )

    assert database_path.parent.stat().st_mode & 0o777 == 0o700
    assert database_path.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX file permissions required",
)
def test_existing_database_permissions_corrected(
    initialized_database,
):

    initialized_database.chmod(0o644)

    run_script(
        "initialize_database.py",
        initialized_database,
    )

    assert initialized_database.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX directory permissions required",
)
def test_existing_custom_directory_permissions_preserved(
    tmp_path,
):

    custom_directory = tmp_path / "custom_data"

    custom_directory.mkdir()
    custom_directory.chmod(0o750)

    database_path = custom_directory / "tradepulse.db"

    run_script(
        "initialize_database.py",
        database_path,
    )

    assert custom_directory.stat().st_mode & 0o777 == 0o750
    assert database_path.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX file permissions required",
)
def test_permission_correction_preserves_records(
    seeded_database,
):

    seeded_database.chmod(0o644)

    run_script(
        "initialize_database.py",
        seeded_database,
    )

    assert seeded_database.stat().st_mode & 0o777 == 0o600

    assert count_records(
        seeded_database,
        "asset_categories",
    ) == 10

    assert count_records(
        seeded_database,
        "assets",
    ) == 9
