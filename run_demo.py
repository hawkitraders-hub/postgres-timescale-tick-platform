"""Run the whole demo: seed MySQL, migrate, validate, compress, report."""
import sys

from db import ROOT, pg, require_demo, run_pg_file
from migration.migrate import migrate
from migration.seed_mysql import seed
from migration.validate import compare

RESET = """
DROP MATERIALIZED VIEW IF EXISTS bars_1m CASCADE;
DROP TABLE IF EXISTS ticks CASCADE;
DROP TABLE IF EXISTS instruments, migration_checkpoint CASCADE;
"""


def reset():
    with pg(autocommit=True) as conn:
        require_demo(conn.info.dbname)
        conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
        for statement in RESET.strip().split("\n"):
            conn.execute(statement)
    run_pg_file("schema/001_ticks.sql")
    run_pg_file("schema/002_minute_bars.sql")


def main(rows):
    reset()
    print(f"1. seeded MySQL with {seed(rows):,} made-up ticks")
    print(f"2. migrated {migrate():,} rows to TimescaleDB")
    differences, groups = compare()
    print(f"3. validated: {groups - len(differences)} of {groups} symbol-days match")
    if differences:
        sys.exit(1)
    with pg(autocommit=True) as conn:
        conn.execute("SELECT compress_chunk(c) FROM show_chunks('ticks') c")
        conn.execute("CALL refresh_continuous_aggregate('bars_1m', NULL, NULL)")
        cur = conn.execute((ROOT / "schema/compression_report.sql").read_text(encoding="utf-8"))
        print("4. compressed:", ", ".join(f"{c.name}={v}" for c, v in zip(cur.description, cur.fetchone())))
        print("5. one-minute bars:", f"{conn.execute('SELECT count(*) FROM bars_1m').fetchone()[0]:,}")
    differences, groups = compare()
    print(f"6. validated again after compression: {groups - len(differences)} of {groups} match")
    sys.exit(1 if differences else 0)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300_000)
