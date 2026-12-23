"""Offline MySQL to TimescaleDB migration that can be stopped and restarted.

Each batch and its checkpoint commit in one PostgreSQL transaction, so a crash
leaves either the whole batch or none of it. Replaying a batch is harmless
because the primary key includes the source row id.

Stop writes to MySQL first. This script does not capture changes made while it runs.
"""
from datetime import timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from db import mysql, pg

IST = timezone(timedelta(hours=5, minutes=30))  # India has no daylight saving
JOB = "tick_data"

SETUP = """
CREATE TABLE IF NOT EXISTS migration_checkpoint (
    job        text PRIMARY KEY,
    last_id    bigint NOT NULL,
    rows_done  bigint NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TEMP TABLE staging (
    seq bigint, symbol text, ts timestamptz, price numeric(12,2), volume bigint, oi bigint
) ON COMMIT DELETE ROWS;
"""


def convert(row):
    row_id, symbol, local_ts, price, volume, oi = row
    # str() first: Decimal(0.1) would carry the floating-point error across.
    exact = Decimal(str(price)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return row_id, symbol, local_ts.replace(tzinfo=IST), exact, volume, oi


def migrate(batch_size=10_000, stop_after=None):
    """Copy everything after the last checkpoint. stop_after is for testing restarts."""
    source, target = mysql(), pg()
    try:
        target.execute(SETUP)
        found = target.execute(
            "SELECT last_id, rows_done FROM migration_checkpoint WHERE job = %s", (JOB,)).fetchone()
        target.commit()
        last_id, done = found or (0, 0)
        batches = 0
        while stop_after is None or batches < stop_after:
            with source.cursor() as cur:
                # Seek by id. OFFSET would re-read every skipped row on each batch.
                cur.execute(
                    "SELECT id, symbol, exchange_ts, last_price, volume, oi "
                    "FROM tick_data WHERE id > %s ORDER BY id LIMIT %s", (last_id, batch_size))
                rows = cur.fetchall()
            if not rows:
                break
            with target.transaction():
                with target.cursor().copy(
                        "COPY staging (seq, symbol, ts, price, volume, oi) FROM STDIN") as copy:
                    for row in rows:
                        copy.write_row(convert(row))
                target.execute(
                    "INSERT INTO instruments (symbol) SELECT DISTINCT symbol FROM staging "
                    "ON CONFLICT DO NOTHING")
                target.execute(
                    "INSERT INTO ticks (ts, instrument_id, seq, price, volume, oi) "
                    "SELECT s.ts, i.instrument_id, s.seq, s.price, s.volume, s.oi "
                    "FROM staging s JOIN instruments i USING (symbol) ON CONFLICT DO NOTHING")
                last_id, done = rows[-1][0], done + len(rows)
                target.execute(
                    "INSERT INTO migration_checkpoint (job, last_id, rows_done) VALUES (%s, %s, %s) "
                    "ON CONFLICT (job) DO UPDATE SET last_id = excluded.last_id, "
                    "rows_done = excluded.rows_done, updated_at = now()", (JOB, last_id, done))
            batches += 1
        return done
    finally:
        source.close()
        target.close()


if __name__ == "__main__":
    print(f"migrated {migrate():,} rows in total")
