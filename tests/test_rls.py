from uuid import UUID

import psycopg
import pytest

from db import pg, require_demo, run_pg_file
from rls_demo.session import as_tenant

ACME, GLOBEX = UUID(int=1), UUID(int=2)


@pytest.fixture
def conn():
    with pg() as check:
        require_demo(check.info.dbname)
    run_pg_file("rls_demo/setup.sql")
    with pg(autocommit=True) as connection:
        for tenant, orders in ((ACME, 3), (GLOBEX, 5)):
            with as_tenant(connection, tenant):
                for n in range(orders):
                    connection.execute(
                        "INSERT INTO tenancy.orders (tenant_id, order_id, status) VALUES (%s, %s, 'open')",
                        (tenant, n))
        yield connection


def visible(conn):
    return conn.execute("SELECT count(*) FROM tenancy.orders").fetchone()[0]


def test_each_tenant_sees_only_its_own_rows(conn):
    with as_tenant(conn, ACME):
        assert visible(conn) == 3
    with as_tenant(conn, GLOBEX):
        assert visible(conn) == 5


def test_no_tenant_means_no_rows(conn):
    with as_tenant(conn, None):
        assert visible(conn) == 0


def test_cannot_insert_for_another_tenant(conn):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_tenant(conn, ACME):
        conn.execute("INSERT INTO tenancy.orders (tenant_id, order_id, status) VALUES (%s, 99, 'open')", (GLOBEX,))


def test_cannot_update_or_delete_another_tenants_rows(conn):
    with as_tenant(conn, ACME):
        assert conn.execute("UPDATE tenancy.orders SET status = 'x' WHERE tenant_id = %s", (GLOBEX,)).rowcount == 0
        assert conn.execute("DELETE FROM tenancy.orders WHERE tenant_id = %s", (GLOBEX,)).rowcount == 0


def test_partitions_cannot_be_read_directly(conn):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_tenant(conn, ACME):
        conn.execute("SELECT * FROM tenancy.orders_p0")


def test_reused_connection_does_not_remember_the_tenant(conn):
    with as_tenant(conn, ACME):
        pass
    assert conn.execute("SELECT nullif(current_setting('app.tenant_id', true), '')").fetchone()[0] is None
    assert conn.execute("SELECT current_user = session_user").fetchone()[0]
