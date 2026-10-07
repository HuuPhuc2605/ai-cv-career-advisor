import argparse
import os
from pathlib import Path

import psycopg
from psycopg import sql


TEST_DATABASE = "matcher_gap_test"
TEST_USER = "matcher_test"
TEST_PASSWORD = "matcher_test"
TEST_HOST = "localhost"
TEST_PORT = 5432

SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = SERVICE_ROOT.parents[1]
SCHEMA_FILE = REPOSITORY_ROOT / "data.sql"
SEED_FILE = Path(__file__).with_name("seed.sql")


def admin_connection() -> psycopg.Connection:
    password = os.environ.get("PGADMIN_PASSWORD")
    if not password:
        raise RuntimeError("Set PGADMIN_PASSWORD for the local PostgreSQL admin account")
    return psycopg.connect(
        host=TEST_HOST,
        port=TEST_PORT,
        dbname="postgres",
        user="postgres",
        password=password,
        autocommit=True,
    )


def database_exists(connection: psycopg.Connection) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_database WHERE datname = %s)", (TEST_DATABASE,))
        return bool(cursor.fetchone()[0])


def prepare(reset: bool) -> None:
    schema = SCHEMA_FILE.read_text(encoding="utf-8")
    seed = SEED_FILE.read_text(encoding="utf-8")
    with admin_connection() as connection:
        if reset and database_exists(connection):
            with connection.cursor() as cursor:
                cursor.execute(f'DROP DATABASE "{TEST_DATABASE}" WITH (FORCE)')
        if not database_exists(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(TEST_USER),
                        sql.Literal(TEST_PASSWORD),
                    )
                )
                cursor.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {}").format(
                        sql.Identifier(TEST_DATABASE),
                        sql.Identifier(TEST_USER),
                    )
                )

    with psycopg.connect(
        host=TEST_HOST,
        port=TEST_PORT,
        dbname=TEST_DATABASE,
        user=TEST_USER,
        password=TEST_PASSWORD,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(schema)
            cursor.execute(seed)
        connection.commit()

    print(f"Prepared dedicated test database: {TEST_DATABASE}")
    print(f"DATABASE_URL=postgresql+psycopg://{TEST_USER}:{TEST_PASSWORD}@{TEST_HOST}:{TEST_PORT}/{TEST_DATABASE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    prepare(parser.parse_args().reset)
