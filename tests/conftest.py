import os

import pymysql
import pytest

from db import mysql


@pytest.fixture(scope="session")
def needs_mysql():
    """Skip migration tests where MySQL is not installed, but never on GitHub."""
    try:
        mysql().close()
    except pymysql.err.OperationalError as error:
        if os.getenv("CI"):
            raise
        pytest.skip(f"MySQL is not available: {error}")
