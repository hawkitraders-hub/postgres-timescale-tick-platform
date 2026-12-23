-- Target schema: ticks in a TimescaleDB hypertable, one chunk per day.
CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS instruments (
    instrument_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    symbol        text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS ticks (
    ts            timestamptz   NOT NULL,
    instrument_id integer       NOT NULL REFERENCES instruments,
    seq           bigint        NOT NULL,  -- source row id: keeps same-millisecond ticks apart
    price         numeric(12,2) NOT NULL,
    volume        bigint        NOT NULL,
    oi            bigint,                  -- NULL means "not sent", which is not the same as 0
    PRIMARY KEY (instrument_id, ts, seq)
);

SELECT create_hypertable('ticks', by_range('ts', INTERVAL '1 day'), if_not_exists => TRUE);

-- Rows of one instrument are stored together, newest first, because queries
-- almost always ask for one instrument over a time range.
ALTER TABLE ticks SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'instrument_id',
    timescaledb.compress_orderby   = 'ts DESC, seq DESC'
);
