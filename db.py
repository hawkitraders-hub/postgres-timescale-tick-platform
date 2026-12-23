"""Connection helpers. Settings come from environment variables or a .env file."""
import os
from pathlib import Path

import psycopg
import pymysql

ROOT = Path(__file__).parent


def load_env_file(path):
    """Read KEY=value lines. Variables that are already set take priority."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, equals, value = line.strip().partition("=")
            if equals and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())


load_env_file(ROOT / ".env")
PG_DSN = os.getenv("PG_DSN", "postgresql://demo:demo@127.0.0.1:5433/ticks_demo")


def pg(**kwargs):
    return psycopg.connect(PG_DSN, **kwargs)


def mysql():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3307")),
        user=os.getenv("MYSQL_USER", "demo"),
        password=os.getenv("MYSQL_PASSWORD", "demo"),
        database=os.getenv("MYSQL_DB", "ticks_demo"),
    )


def require_demo(database):
    """The demo drops and recreates tables. Never let it touch a real database."""
    name = database.decode() if isinstance(database, bytes) else database
    if not name.endswith("_demo"):
        raise SystemExit(f"Refusing to run on database '{name}': its name must end in _demo")


def run_pg_file(relative_path):
    """Run a SQL file. Autocommit, because some TimescaleDB calls need it."""
    with pg(autocommit=True) as conn:
        conn.execute((ROOT / relative_path).read_text(encoding="utf-8"))
