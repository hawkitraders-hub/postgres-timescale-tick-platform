# Tick data: MySQL to PostgreSQL/TimescaleDB

A small, runnable sample of how I move and store market tick data. It uses made-up
data and contains no trading logic.

I run a private trading platform on PostgreSQL and TimescaleDB. Its database reached
about 1.5 TB, and compression has brought it to about 1 TB. The ticks were first
stored in MySQL, and I moved them to PostgreSQL in an offline migration. This
repository is a new, simplified version of that work, not a copy of the platform.

## What it shows

| Folder | What to look at |
|---|---|
| `migration/` | Restartable MySQL to PostgreSQL copy, and a checksum comparison of both sides |
| `schema/` | Hypertable, compression settings, one-minute bars, compression report |
| `ingest/` | Batched live loading with a bounded queue |
| `rls_demo/` | Two customers kept apart by row-level security, on a partitioned JSONB table |
| `tests/` | Tests that run against real MySQL and TimescaleDB, with no mocks |

`rls_demo/` is a demonstration. I have not run row-level security in production.

## Run it

GitHub runs every test against real MySQL and TimescaleDB on each push. See the
Actions tab for the results.

To run it yourself with databases you already have, you need Python 3.11 or later,
PostgreSQL with TimescaleDB 2.13 or later, and MySQL 8:

1. Create an empty PostgreSQL database and an empty MySQL schema, both named `ticks_demo`.
2. Copy `.env.example` to `.env` and enter your connection details.
3. Run:

```
pip install -r requirements.txt
python run_demo.py
python -m pytest
```

Without MySQL, the migration tests are skipped and the rest still run. If you prefer
Docker, `docker compose up -d` starts both databases and no `.env` file is needed.

The row-level security demo creates one PostgreSQL role, `ticks_demo_app`, which cannot log in.

The demo drops and recreates its tables, so it refuses to run on any database whose
name does not end in `_demo`.

## Decisions worth explaining

**Each batch and its checkpoint commit together.** If the copy stops halfway, it
restarts from the last complete batch. Running a batch twice adds nothing, because
the source row id is part of the primary key.

**Rows are read by id, not with OFFSET.** OFFSET reads and discards every earlier
row, so each batch would be slower than the last.

**Types are corrected on the way.** MySQL held local Indian time with no zone and
prices as floating-point numbers. They become `timestamptz` and `numeric`. A missing
open interest stays NULL and does not become 0.

**Matching row counts are not proof.** Both databases hash every row, and the totals
are compared per symbol and day. The tests change one price by 0.01, one time by a
millisecond and one NULL to 0, and check that each is caught.

**Policies do not protect partitions queried directly.** The application role
can use the parent table only. A test confirms it cannot read a partition.

**The tenant is set per transaction.** With a connection pooler, a tenant set for the
whole session could leak to the next customer.

## Limits

- The migration is offline: writes to MySQL must stop first. See
  [docs/cutover.md](docs/cutover.md) for what a live system would need.
- The validation adds up 32-bit hashes. It catches errors, not deliberate tampering.
- Compression results on random demo data say little about real ticks.
