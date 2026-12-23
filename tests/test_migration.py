from datetime import datetime, timezone
from decimal import Decimal

import pytest

from db import pg
from migration.migrate import convert, migrate
from migration.seed_mysql import seed
from migration.validate import compare
from run_demo import reset

pytestmark = pytest.mark.usefixtures("needs_mysql")
ROWS = 5_000


@pytest.fixture(autouse=True)
def fresh(needs_mysql):
    reset()
    seed(ROWS)


def count():
    with pg() as conn:
        return conn.execute("SELECT count(*) FROM ticks").fetchone()[0]


def test_local_time_and_float_price_are_converted_exactly():
    row = convert((1, "X", datetime(2026, 1, 5, 9, 15), 0.1 + 0.2, 1, None))
    assert row[2].astimezone(timezone.utc) == datetime(2026, 1, 5, 3, 45, tzinfo=timezone.utc)
    assert row[3] == Decimal("0.30")


def test_every_row_arrives_and_checksums_match():
    assert migrate(batch_size=700) == ROWS == count()
    assert compare()[0] == {}


def test_interrupted_run_resumes_without_loss_or_duplicates():
    assert migrate(batch_size=1_000, stop_after=2) == 2_000
    assert count() == 2_000
    assert migrate(batch_size=1_000) == ROWS == count()
    assert compare()[0] == {}


def test_replaying_from_the_start_adds_nothing():
    migrate()
    with pg() as conn:
        conn.execute("DELETE FROM migration_checkpoint")
    migrate()
    assert count() == ROWS


@pytest.mark.parametrize("damage", [
    "UPDATE ticks SET price = price + 0.01 WHERE seq = 42",
    "UPDATE ticks SET ts = ts + interval '1 millisecond' WHERE seq = 42",
    "UPDATE ticks SET oi = 0 WHERE seq = (SELECT min(seq) FROM ticks WHERE oi IS NULL)",
    "DELETE FROM ticks WHERE seq = 42",
])
def test_validation_catches_a_single_damaged_row(damage):
    migrate()
    with pg() as conn:
        conn.execute(damage)
    assert len(compare()[0]) == 1
