"""Koneksi PostgreSQL dan tabel metadata."""
import psycopg
from . import config


def connect(autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(config.database_url(), autocommit=autocommit)


def run_sql_file(conn, path) -> None:
    conn.execute(open(path, encoding="utf-8").read())


def init_database() -> None:
    with connect() as conn:
        for name in ("ddl_meta.sql", "ddl_etl.sql", "ddl_elt.sql", "views_dashboard.sql"):
            run_sql_file(conn, config.ROOT / "sql" / name)
