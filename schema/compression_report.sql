-- Where is the space going? Uncompressed chunks and indexes are the usual answer.
SELECT number_compressed_chunks || ' of ' || total_chunks          AS chunks_compressed,
       pg_size_pretty(before_compression_table_bytes)              AS table_before,
       pg_size_pretty(before_compression_index_bytes)              AS index_before,
       pg_size_pretty(before_compression_total_bytes)              AS total_before,
       pg_size_pretty(after_compression_total_bytes)               AS total_after,
       round(100 * (1 - after_compression_total_bytes::numeric
                        / nullif(before_compression_total_bytes, 0)), 1) AS saved_pct
FROM hypertable_compression_stats('ticks');
