import pytest

from db import pg
from run_demo import main


def test_full_demo_runs_and_data_survives_compression(needs_mysql):
    with pytest.raises(SystemExit) as finished:
        main(5_000)
    assert finished.value.code == 0
    with pg() as conn:
        assert conn.execute("SELECT sum(tick_count) FROM bars_1m").fetchone()[0] == 5_000
