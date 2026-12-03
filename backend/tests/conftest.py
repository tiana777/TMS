"""Pytest configuration: isolate tests from the live PostgreSQL database using SQLite."""

import os
import tempfile

_test_db_file = os.path.join(tempfile.gettempdir(), "tms_express_pytest.db")
if os.path.exists(_test_db_file):
    try:
        os.remove(_test_db_file)
    except OSError:
        pass

os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_file}"
