"""Connect to the postgres maintenance DB and CREATE DATABASE ApplyFirst if missing."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from dotenv import load_dotenv

_SCRIPT = Path(__file__).resolve()
_REPO_ROOT = _SCRIPT.parents[2]
_BACKEND_ROOT = _SCRIPT.parents[1]


def main() -> int:
    load_dotenv(_REPO_ROOT / ".env")
    load_dotenv(_BACKEND_ROOT / ".env")
    db_url = os.environ.get("DATABASE_URL", "")
    if not db_url or "+asyncpg" not in db_url:
        print("Set DATABASE_URL with postgresql+asyncpg://...", file=sys.stderr)
        return 1
    sync_url = db_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    sync_admin = sync_url.rsplit("/", 1)[0] + "/postgres"
    db_name = sync_url.rsplit("/", 1)[-1]

    conn = psycopg.connect(sync_admin, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if cur.fetchone():
                print(f"Database {db_name!r} already exists.")
            else:
                cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
                print(f"Created database {db_name!r}.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
