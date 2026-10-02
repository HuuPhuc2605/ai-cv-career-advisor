# Matcher integration environment

This environment uses a dedicated PostgreSQL database because Docker CLI is not available on the host.

- Database: `matcher_gap_test`
- User: `matcher_test`
- Password: `matcher_test`
- PostgreSQL port: `5432`
- Config: `.env.integration`

The schema is loaded from the repository root `data.sql`; `seed.sql` contains only integration-test data.

## Start/prepare

The database server must already be running on `localhost:5432`.

```text
python tests/integration/prepare_database.py
```

## Reset test database

Reset is limited to the dedicated test database and does not touch the development database:

```text
python tests/integration/prepare_database.py --reset
```

## Stop

No container is created by this environment. Stop the local test database according to the local PostgreSQL installation.

The integration data uses `user_test_001`, `cv_test_001`, `task_test_001`, and `career_test_backend`.
