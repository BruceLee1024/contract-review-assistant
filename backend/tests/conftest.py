import os
import shutil
import tempfile
from pathlib import Path

import pytest


TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="contract-review-pytest-"))
os.environ["CONTRACT_REVIEW_ENV"] = "test"
os.environ["CONTRACT_REVIEW_DATA_DIR"] = str(TEST_DATA_DIR)


@pytest.fixture(autouse=True)
def reset_test_store():
    from app.store import store

    store.reset()
    yield
    store.reset()


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)
