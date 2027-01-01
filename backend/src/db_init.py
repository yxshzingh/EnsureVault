"""Create the database. Run with: python -m src.db_init [--seed] [--if-empty] [--reset]"""

import argparse
from pathlib import Path

import mysql.connector

from src.config import settings
from src.demo_data import load_demo_data

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def split_statements(sql: str) -> list[str]:
    """Split a MySQL script, honouring the client-side DELIMITER command."""
    delimiter, buffer, statements = ";", [], []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split()[1]
            continue
        if stripped.startswith("--"):
            continue
        # Only trailing "-- comment" text is dropped when looking for the delimiter.
        code = line.split(" -- ")[0].rstrip() if delimiter == ";" else line.rstrip()
        buffer.append(code)
        if code.endswith(delimiter):
            statement = "\n".join(buffer)[: -len(delimiter)].strip()
            if statement:
                statements.append(statement)
            buffer = []
    if "\n".join(buffer).strip():
        raise ValueError("SQL script ended in the middle of a statement")
    return statements


def initialise(database: str, *, seed: bool, reset: bool = False, if_empty: bool = False) -> bool:
    """Create the tables. Returns False when they were already there and `if_empty` allows that."""
    conn = mysql.connector.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        charset="utf8mb4",
    )
    try:
        cursor = conn.cursor()
        if reset:
            cursor.execute(f"DROP DATABASE IF EXISTS `{database}`")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4")
        cursor.execute(f"USE `{database}`")
        cursor.execute("SHOW TABLES")
        if cursor.fetchall():
            if if_empty:
                return False
            raise SystemExit(
                f"'{database}' already has tables. Use --reset to erase and recreate it."
            )
        for path in sorted(SQL_DIR.glob("*.sql")):
            for statement in split_statements(path.read_text(encoding="utf-8")):
                cursor.execute(statement)
        if seed:
            load_demo_data(cursor)
        conn.commit()
        return True
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the EnsureVault database.")
    parser.add_argument("--seed", action="store_true", help="also load the demo data")
    parser.add_argument("--if-empty", action="store_true", help="do nothing if the tables exist")
    parser.add_argument("--reset", action="store_true", help="ERASE the database first")
    args = parser.parse_args()
    created = initialise(settings.DB_NAME, seed=args.seed, reset=args.reset, if_empty=args.if_empty)
    print(
        f"Database '{settings.DB_NAME}' {'is ready' if created else 'already exists, left as it is'}."
    )


if __name__ == "__main__":
    main()
