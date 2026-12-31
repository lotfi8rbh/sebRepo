"""Step 4 - Data quality rules on the RAW files, with a report as CSV.

Three kinds of rules: completeness (is it there?), uniqueness (is it there only once?),
plausibility (can it be true?). The report has one line per problem.
The cleaning itself is done in sql/01_staging.sql.
"""
import pandas as pd

from build_model import read_raw
from config import CLEAN, OBSERVATION_END

# What we do with each problem (written into the report).
ACTIONS = {
    "duplicate_row": "keep one row",
    "install_before_production": "exclude machine, ask installation team",
    "missing_pressure": "keep machine, pressure unknown",
    "implausible_pressure": "keep machine, pressure set to unknown",
    "missing_serial": "reject ticket, ask service team",
    "unknown_serial": "reject ticket, check serial for typing error",
    "impossible_date": "reject ticket, ask service team",
    "date_in_future": "reject ticket, ask service team",
    "ticket_before_install": "reject ticket, check date and serial",
    "negative_cups": "set cups to unknown",
}


def check_all(raw):
    """Apply every rule and return the report: table, rule, row_key, action."""
    report = []

    def add(table, rule, bad_keys):
        report.extend({"table": table, "rule": rule, "row_key": key, "action": ACTIONS[rule]}
                      for key in bad_keys)

    # --- machines ---
    machines = raw["machines"]
    add("machines", "duplicate_row", machines.loc[machines.duplicated("serial"), "serial"])
    machines = machines.drop_duplicates("serial")
    production = pd.to_datetime(machines["production_date"], errors="coerce")  # bad date -> NaT
    install = pd.to_datetime(machines["install_date"], errors="coerce")
    bad_install = install < production
    add("machines", "install_before_production", machines.loc[bad_install, "serial"])

    # --- production tests ---
    tests = raw["production_tests"]
    add("production_tests", "duplicate_row", tests.loc[tests.duplicated("serial"), "serial"])
    tests = tests.drop_duplicates("serial")
    pressure = pd.to_numeric(tests["pressure_bar"], errors="coerce")
    add("production_tests", "missing_pressure", tests.loc[pressure.isna(), "serial"])
    add("production_tests", "implausible_pressure", tests.loc[(pressure < 0) | (pressure > 20), "serial"])

    # --- service tickets ---
    tickets = raw["service_tickets"]
    add("service_tickets", "duplicate_row", tickets.loc[tickets.duplicated("ticket_id"), "ticket_id"])
    tickets = tickets.drop_duplicates("ticket_id")
    no_serial = tickets["serial"].isna()
    known = tickets["serial"].isin(machines["serial"])
    add("service_tickets", "missing_serial", tickets.loc[no_serial, "ticket_id"])
    add("service_tickets", "unknown_serial", tickets.loc[~no_serial & ~known, "ticket_id"])

    opened = pd.to_datetime(tickets["open_date"], errors="coerce")
    add("service_tickets", "impossible_date", tickets.loc[opened.isna(), "ticket_id"])
    add("service_tickets", "date_in_future", tickets.loc[opened > pd.Timestamp(OBSERVATION_END), "ticket_id"])
    # Compare with the install date, but only where the install date itself is valid.
    valid_install = pd.Series(install[~bad_install].to_numpy(), index=machines.loc[~bad_install, "serial"])
    installed_on = tickets["serial"].map(valid_install)
    add("service_tickets", "ticket_before_install", tickets.loc[opened < installed_on, "ticket_id"])

    # --- telemetry ---
    telemetry = raw["telemetry"]
    key = telemetry["serial"] + "|" + telemetry["date"]
    duplicated = key.duplicated()
    add("telemetry", "duplicate_row", key[duplicated])
    cups = pd.to_numeric(telemetry["cups"], errors="coerce")
    add("telemetry", "negative_cups", key[(cups < 0) & ~duplicated])

    return pd.DataFrame(report)


if __name__ == "__main__":
    CLEAN.mkdir(parents=True, exist_ok=True)
    result = check_all(read_raw())
    result.to_csv(CLEAN / "data_quality_report.csv", index=False)
    print(result.groupby(["table", "rule"]).size().to_string())
