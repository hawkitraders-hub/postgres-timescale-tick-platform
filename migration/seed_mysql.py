"""Fill MySQL with made-up ticks. Nothing here is real market data."""
import random
import sys
from datetime import datetime, timedelta

from db import ROOT, mysql, require_demo

SYMBOLS = {"DEMO-A": 100.0, "DEMO-B": 2500.0, "DEMO-C": 48000.0}


def seed(rows=60_000, days=5):
    rng = random.Random(7)
    start = datetime(2026, 1, 5, 9, 15)  # a Monday, exchange local time
    session_ms = 375 * 60 * 1000         # 09:15 to 15:30
    prices = dict(SYMBOLS)
    data = []
    for day in range(days):
        n = rows // days
        for offset in sorted(rng.randrange(session_ms) for _ in range(n)):
            symbol = rng.choice(list(prices))
            prices[symbol] = max(1, prices[symbol] + rng.choice([-0.05, 0, 0.05]))
            oi = None if rng.random() < 0.02 else rng.randrange(1_000_000)
            data.append((symbol, start + timedelta(days=day, milliseconds=offset),
                         round(prices[symbol], 2), rng.randrange(1, 500), oi))
    conn = mysql()
    require_demo(conn.db)
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS tick_data")
        cur.execute((ROOT / "migration/mysql_schema.sql").read_text(encoding="utf-8"))
        cur.executemany(
            "INSERT INTO tick_data (symbol, exchange_ts, last_price, volume, oi) "
            "VALUES (%s, %s, %s, %s, %s)", data)
    conn.commit()
    conn.close()
    return len(data)


if __name__ == "__main__":
    print(f"seeded {seed(int(sys.argv[1]) if len(sys.argv) > 1 else 60_000):,} rows")
