from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from db import pg
from ingest.live_loader import load
from run_demo import reset


@pytest.fixture
def instrument():
    reset()
    with pg() as conn:
        return conn.execute("INSERT INTO instruments (symbol) VALUES ('DEMO') RETURNING instrument_id").fetchone()[0]


def stream(instrument, n):
    start = datetime(2026, 1, 5, 4, tzinfo=timezone.utc)
    return ((start + timedelta(milliseconds=i), instrument, i, 100, 1, None) for i in range(n))


def test_all_ticks_are_written_and_replays_are_ignored(instrument):
    assert load(stream(instrument, 1_234)) == 1_234
    load(stream(instrument, 1_234))
    with pg() as conn:
        assert conn.execute("SELECT count(*) FROM ticks").fetchone()[0] == 1_234


def test_database_errors_reach_the_caller(instrument):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        load(stream(instrument + 1, 20_000), queue_size=10)
