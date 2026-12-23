"""Prove the copy is complete: compare both databases per symbol and trading day.

Each row becomes the same text in MySQL and PostgreSQL, and is hashed there. The
hashes are summed, so row order does not matter and no rows cross the network.
"""
import sys

from db import mysql, pg

MYSQL_SQL = """
SELECT symbol, DATE_FORMAT(exchange_ts, '%Y-%m-%d'), COUNT(*),
       CAST(SUM(CONV(LEFT(MD5(CONCAT_WS('|', id, symbol,
           TIMESTAMPDIFF(MICROSECOND, '1970-01-01 05:30:00', exchange_ts) DIV 1000,
           CAST(ROUND(last_price * 100) AS SIGNED), volume, COALESCE(oi, 'null')
       )), 8), 16, 10)) AS UNSIGNED)
FROM tick_data GROUP BY 1, 2
"""

PG_SQL = """
SELECT i.symbol, to_char(t.ts AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD'), count(*),
       sum(('x' || left(md5(concat_ws('|', t.seq, i.symbol,
           (extract(epoch FROM t.ts) * 1000)::bigint,
           (t.price * 100)::bigint, t.volume, coalesce(t.oi::text, 'null')
       )), 8))::bit(32)::bigint)::bigint
FROM ticks t JOIN instruments i USING (instrument_id) GROUP BY 1, 2
"""


def compare():
    """Return {(symbol, day): (mysql, postgres)} for every group that differs."""
    source = mysql()
    with source.cursor() as cur:
        cur.execute(MYSQL_SQL)
        old = {(s, d): (n, int(h)) for s, d, n, h in cur.fetchall()}
    source.close()
    with pg() as conn:
        new = {(s, d): (n, h) for s, d, n, h in conn.execute(PG_SQL)}
    keys = old.keys() | new.keys()
    return {k: (old.get(k), new.get(k)) for k in sorted(keys) if old.get(k) != new.get(k)}, len(keys)


if __name__ == "__main__":
    differences, groups = compare()
    for key, (before, after) in differences.items():
        print("MISMATCH", key, "mysql:", before, "postgres:", after)
    print(f"{groups - len(differences)} of {groups} symbol-days match")
    sys.exit(1 if differences else 0)
