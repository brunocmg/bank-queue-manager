"""PostgreSQL connection pool (Neon or any PostgreSQL 13+)."""
from __future__ import annotations

from pathlib import Path

from psycopg_pool import ConnectionPool

SQL_DIR = Path(__file__).resolve().parents[2] / "db"


def create_pool(database_url: str, max_size: int = 5) -> ConnectionPool:
    """Pool that checks each connection before handing it out.

    Neon suspends an idle database after a few minutes and drops its connections;
    the check replaces a dead connection instead of failing the request.
    """
    return ConnectionPool(
        conninfo=database_url,
        min_size=0,
        max_size=max_size,
        check=ConnectionPool.check_connection,
        max_idle=240,
        open=True,
    )


def apply_schema(pool: ConnectionPool, files: tuple[str, ...] = ("schema.sql", "seed.sql")) -> None:
    """Run db/schema.sql and db/seed.sql. Both are idempotent."""
    with pool.connection() as conn:
        for name in files:
            conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
