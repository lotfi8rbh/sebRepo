"""Shared test data. Reads data/raw, so run `python src/generate_data.py` first."""
import pandas as pd
import pytest

from build_model import build_model, read_raw, read_table
from config import RAW


@pytest.fixture(scope="session")
def raw():
    return read_raw()


@pytest.fixture(scope="session")
def injected():
    """The answer key: which problems the generator put into the data."""
    return pd.read_csv(RAW / "fictional_injected_issues.csv", dtype=str)


@pytest.fixture(scope="session")
def con(raw):
    return build_model(raw)


@pytest.fixture(scope="session")
def tickets(con):
    return read_table(con, "v_ticket_detail")


@pytest.fixture(scope="session")
def machines(con):
    return read_table(con, "dim_machine")
