import pytest

from db import require_demo


def test_refuses_to_touch_a_database_that_is_not_a_demo():
    require_demo("ticks_demo")
    with pytest.raises(SystemExit):
        require_demo("ticks")
