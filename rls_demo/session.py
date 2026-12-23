"""Run a block of work as one tenant."""
from contextlib import contextmanager


@contextmanager
def as_tenant(conn, tenant_id):
    """The role and tenant last for this transaction only.

    That matters with a pooler such as PgBouncer in transaction mode: the next
    customer to receive this connection must not inherit the previous tenant.
    """
    with conn.transaction():
        conn.execute("SET LOCAL ROLE ticks_demo_app")
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant_id or ""),))
        yield conn
