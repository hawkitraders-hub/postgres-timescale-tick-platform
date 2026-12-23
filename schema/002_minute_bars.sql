-- One-minute bars, maintained incrementally instead of recomputed.
-- If two ticks share a millisecond, open and close may use either one.
CREATE MATERIALIZED VIEW IF NOT EXISTS bars_1m
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 minute', ts) AS bucket,
       instrument_id,
       first(price, ts)            AS open,
       max(price)                  AS high,
       min(price)                  AS low,
       last(price, ts)             AS close,
       count(*)                    AS tick_count
FROM ticks
GROUP BY bucket, instrument_id
WITH NO DATA;
