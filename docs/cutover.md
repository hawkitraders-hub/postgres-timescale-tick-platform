# From an offline copy to a live cutover

The code here stops writes, copies, validates and switches. That is simplest and
safest when a maintenance window is acceptable, as it is outside market hours.

I have not run the live version below in production. This is how I would approach it:

1. Record the MySQL binary log position, then copy existing rows as `migrate.py` does.
2. Apply changes made since that position with a change-data-capture tool such as
   Debezium or AWS DMS. Inserts, updates and deletes must all be safe to replay.
3. Compare closed periods continuously with `validate.py`, and watch the replication lag.
4. Rehearse the full cutover on a copy, including the rollback, and time it.
5. Stop writes briefly, let the lag reach zero, validate, then switch the application.
6. Keep MySQL read-only until the new system has been proven. Replicate new writes back
   to it if you need to be able to return without losing data.
