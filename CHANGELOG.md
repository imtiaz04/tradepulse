# Changelog

All significant TradePulse development milestones are documented
in this file.

## [0.2.0] - Release preparation

### Added

- Portable SQLite database URL resolution.
- SQLAlchemy engine and session management.
- Declarative database model foundation.
- Alembic migration infrastructure.
- Dynamic asset categories and instrument registration.
- Market tick and market candle models.
- Four application tables with 52 columns.
- 56 database check constraints and nine indexes.
- Exact scaled-integer financial storage utilities.
- UTC microsecond timestamp utilities.
- Automatic transaction management.
- Database initialization and asset registration scripts.
- Ten initial asset categories and nine default instruments.
- Database operational health endpoint.
- Database migration, initialization and failure tests.
- POSIX database initialization permission protection.
- Database architecture documentation.

### Changed

- Trading readiness now includes database operational health.
- Updated installation and database initialization instructions.
- Added Alembic to locked project dependencies.
- Updated application version to 0.2.0.

### Verification

- Final complete regression: 598 tests passed.
- Regression execution time: 102.71 seconds.
- Test environment: Ubuntu, Python 3.12.3.
- No failed tests or reported warnings.
- Database integrity verified.
- Zero schema drift detected during initialization.
- Zero foreign key violations detected.
- Preliminary credential scan reported zero findings.

### Safety

- Automatic trade execution remains disabled.
- Real-money trading readiness remains disabled.
- No fabricated market prices are inserted.
- Live market data integration remains pending.

## [0.1.0] - Phase 1

### Added

- Initial FastAPI backend infrastructure.
- Environment configuration and validation.
- Centralized UTC logging.
- Rotating application logs.
- Application log credential masking.
- Health and readiness endpoints.
- Locked Python dependencies.
- Public repository structure.
- Initial installation documentation.
- 47 passing automated tests.

### Safety

- Paper trading development mode.
- Automatic trade execution disabled.
- Real-money trading disabled.
- Local credentials and runtime files excluded from Git.
