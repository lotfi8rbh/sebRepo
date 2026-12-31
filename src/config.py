"""Paths and constants shared by all scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
SQL = ROOT / "sql"
DOCS = ROOT / "docs"

# The four source files. "fictional_" is in every name on purpose.
SOURCES = {
    "machines": "fictional_machines.csv",
    "production_tests": "fictional_production_tests.csv",
    "service_tickets": "fictional_service_tickets.csv",
    "telemetry": "fictional_machine_telemetry_daily.csv",
}

# First and last day covered by the data. "Today" is fixed so results never change.
CALENDAR_START = "2023-01-01"
OBSERVATION_END = "2025-12-31"
