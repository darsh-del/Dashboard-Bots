import os
import tempfile

# set before app modules are imported; fresh DB per test session
os.environ.update(
    JWT_SECRET="s",
    DB_PATH=os.path.join(tempfile.mkdtemp(), "t.db"),
)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    from app import ratelimit
    ratelimit._hits.clear()
    yield
