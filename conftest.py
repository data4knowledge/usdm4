"""Environment files for the whole test run."""

import pytest
from dotenv import load_dotenv


@pytest.fixture(scope="session", autouse=True)
def tests_setup_and_teardown():
    load_dotenv(".test_env")
    yield
    load_dotenv(".development_env")
