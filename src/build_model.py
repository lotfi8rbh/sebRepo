"""Step 3 - Load the raw CSVs into DuckDB, run the two SQL files, export clean CSVs.

DuckDB is a local stand-in for SQL Server. The rules are in sql/, not here.
"""
import duckdb
import pandas as pd

from config import CALENDAR_START, CLEAN, OBSERVATION_END, RAW, SOURCES, SQL

EXPORTS = ["dim_machine", "dim_component", "dim_date", "fact_service_ticket",
           "fact_telemetry_daily", "rejected_service_ticket", "v_ticket_detail"]


def read_raw():
    """Read every column as text, so that bad values are kept and can be checked."""
    return {name: pd.read_csv(RAW / file, dtype=str) for name, file in SOURCES.items()}


def make_calendar():
    """One row per day, used for dim_date."""
    days = pd.Series(pd.date_range(CALENDAR_START, OBSERVATION_END))
    return pd.DataFrame({
        "calendar_date": days.dt.date,
        "month_start": days.dt.to_period("M").dt.start_time.dt.date,
        "year_no": days.dt.year,
        "month_no": days.dt.month,
    })


def build_model(raw):
    """Run the SQL files on an in-memory database and return the connection."""
    con = duckdb.connect()
    for name, df in {**raw, "calendar": make_calendar()}.items():
        con.register("df_view", df)
        con.execute(f"CREATE TABLE raw_{name} AS SELECT * FROM df_view")
        con.unregister("df_view")
    for file in ["01_staging.sql", "02_quality_model.sql"]:
        con.execute((SQL / file).read_text())
    return con


def read_table(con, name):
    return con.execute(f"SELECT * FROM {name} ORDER BY 1, 2").df()


def export_model(con):
    CLEAN.mkdir(parents=True, exist_ok=True)
    for name in EXPORTS:
        read_table(con, name).to_csv(CLEAN / f"{name}.csv", index=False)


if __name__ == "__main__":
    connection = build_model(read_raw())
    export_model(connection)
    for table in EXPORTS:
        print(f"{table}: {len(read_table(connection, table))} rows")
