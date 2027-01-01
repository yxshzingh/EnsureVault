import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any

from mysql.connector import pooling
from mysql.connector.errors import PoolError
from mysql.connector.pooling import PooledMySQLConnection

from src.config import settings

connection_pool: pooling.MySQLConnectionPool | None = None


def init_pool() -> None:
    """Initialize the MySQL connection pool. Called on app startup."""
    global connection_pool
    connection_pool = pooling.MySQLConnectionPool(
        pool_name="ensurevault_pool",
        pool_size=settings.DB_POOL_SIZE,
        pool_reset_session=True,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset="utf8mb4",
    )


def close_pool() -> None:
    """Close all connections in the pool. Called on app shutdown."""
    global connection_pool
    connection_pool = None


def _take_connection(timeout: float = 5.0) -> PooledMySQLConnection:
    """Wait briefly for a free connection instead of failing when all are busy."""
    if connection_pool is None:
        raise RuntimeError("Database pool is not initialized. Call init_pool() first.")
    deadline = time.monotonic() + timeout
    while True:
        try:
            return connection_pool.get_connection()
        except PoolError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def get_db() -> Generator[PooledMySQLConnection, None, None]:
    """FastAPI dependency: one pooled connection for the length of a request."""
    conn = _take_connection()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(db: PooledMySQLConnection) -> Iterator[Any]:
    """Yield a dictionary cursor. Commits on success and rolls back on any error."""
    cursor = db.cursor(dictionary=True, buffered=True)
    try:
        yield cursor
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        cursor.close()


def fetch_all(
    db: PooledMySQLConnection, sql: str, params: tuple | list = ()
) -> list[dict[str, Any]]:
    with transaction(db) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def fetch_one(
    db: PooledMySQLConnection, sql: str, params: tuple | list = ()
) -> dict[str, Any] | None:
    with transaction(db) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()
