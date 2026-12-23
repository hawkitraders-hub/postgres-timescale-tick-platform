"""Batch a live stream into TimescaleDB: one thread receives, one thread writes.

Received ticks go to a bounded queue, so a slow database slows the producer
instead of using up memory. A batch is written when it is full or getting old.
"""
import queue
import threading
import time

from db import pg

STOP = object()


def writer(ticks, batch_size=500, max_wait=0.5):
    """Drain the queue until STOP. Each tick is (ts, instrument_id, seq, price, volume, oi)."""
    written, batch, deadline = 0, [], None
    with pg() as conn:
        while True:
            timeout = None if deadline is None else max(0, deadline - time.monotonic())
            try:
                item = ticks.get(timeout=timeout)
            except queue.Empty:
                item = None
            if item is not None and item is not STOP:
                batch.append(item)
                deadline = deadline or time.monotonic() + max_wait
            due = deadline is not None and time.monotonic() >= deadline
            if batch and (item is STOP or due or len(batch) >= batch_size):
                with conn.transaction(), conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO ticks (ts, instrument_id, seq, price, volume, oi) "
                        "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING", batch)
                written, batch, deadline = written + len(batch), [], None
            if item is STOP:
                return written


def load(stream, queue_size=5_000):
    """Feed any iterable of ticks through the queue and return how many were written."""
    ticks, result = queue.Queue(maxsize=queue_size), {}

    def run():
        try:
            result["written"] = writer(ticks)
        except Exception as error:
            result["error"] = error

    thread = threading.Thread(target=run)
    thread.start()
    for tick in stream:
        while thread.is_alive():
            try:
                ticks.put(tick, timeout=1)
                break
            except queue.Full:
                continue
        if not thread.is_alive():
            break
    while thread.is_alive():
        try:
            ticks.put(STOP, timeout=1)
            break
        except queue.Full:
            continue
    thread.join()
    if "error" in result:
        raise result["error"]
    return result["written"]
