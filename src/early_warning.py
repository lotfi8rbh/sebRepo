"""Step 6 - Early warning: which component fails more than its own recent normal level?

The rule, for each component and month:
  1. Baseline  = mean failure rate of the PREVIOUS 6 months (the month itself is not included).
  2. Threshold = baseline + 3 standard deviations of those 6 months.
  3. Alarm     = rate above the threshold.

Two guards against false alarms:
  A. Minimum volume: no alarm below MIN_FAILURES tickets in the month. With 3 tickets
     instead of 1 the rate triples, but this is not yet a signal.
  B. Minimum standard deviation: 6 months can look very stable just by luck, and then the
     threshold is too tight. Ticket counts vary at least like a Poisson distribution, where
     standard deviation = square root of the mean. We never use a smaller value than that.
"""
import numpy as np
import pandas as pd

from config import CLEAN
from kpis import failure_rate_by_month, load_clean

BASELINE_MONTHS = 6
N_SIGMA = 3
MIN_FAILURES = 20        # per component and month
MIN_FAILURES_MODEL = 10  # per model, component and month (smaller groups, fewer tickets)


def add_warnings(rates, by, min_failures=MIN_FAILURES, use_min_std=True):
    """Add baseline, threshold and alarm columns to a table from failure_rate_by_month()."""
    rates = rates.sort_values(list(by) + ["month"]).reset_index(drop=True)
    groups = rates.groupby(list(by))["rate_per_1000"]

    # shift(1) moves the window one month back, so a month is never its own baseline.
    rates["baseline"] = groups.transform(lambda r: r.shift(1).rolling(BASELINE_MONTHS).mean())
    rates["std"] = groups.transform(lambda r: r.shift(1).rolling(BASELINE_MONTHS).std())

    if use_min_std:
        # Poisson: std of the count = sqrt(expected count). Convert back to a rate per 1,000.
        expected_failures = rates["baseline"] * rates["installed"] / 1000
        poisson_std = np.sqrt(expected_failures) / rates["installed"] * 1000
        rates["std"] = np.maximum(rates["std"], poisson_std)

    rates["threshold"] = rates["baseline"] + N_SIGMA * rates["std"]
    rates["alarm"] = (rates["rate_per_1000"] > rates["threshold"]) & (rates["failures"] >= min_failures)
    return rates


def telemetry_signal(telemetry, tickets, days_before=14):
    """Does error E12 (low pump pressure) appear before a pump ticket?

    Returns the share of machine-days with E12 in the 14 days before a pump ticket,
    and the share on all other days.
    """
    pump = tickets.loc[tickets["component"] == "Pump", ["serial", "open_date"]]
    telemetry = telemetry.reset_index(drop=True)
    pairs = telemetry[["serial", "telemetry_date"]].reset_index().merge(pump, on="serial")
    days_left = (pairs["open_date"] - pairs["telemetry_date"]).dt.days
    before_failure = telemetry.index.isin(pairs.loc[days_left.between(1, days_before), "index"])
    has_e12 = telemetry["error_codes"].fillna("").str.contains("E12")
    return has_e12[before_failure].mean(), has_e12[~before_failure].mean()


if __name__ == "__main__":
    tickets, machines = load_clean()

    # Level 1: all machines together. This decides IF there is an alarm.
    by = ["component"]
    warnings = add_warnings(failure_rate_by_month(tickets, machines, by), by)
    warnings.to_csv(CLEAN / "early_warning_component.csv", index=False)
    alarms = warnings[warnings["alarm"]]
    print("Alarms by component:")
    print(alarms[["month", "component", "failures", "rate_per_1000", "threshold"]].round(2).to_string(index=False))

    # Level 2: only for components with an alarm, look WHICH models are affected.
    by = ["model", "component"]
    models = failure_rate_by_month(tickets, machines, by)
    models = models[models["component"].isin(alarms["component"])]
    models = add_warnings(models, by, MIN_FAILURES_MODEL)
    models.to_csv(CLEAN / "early_warning_model.csv", index=False)
    print("\nAffected models:")
    print(models.loc[models["alarm"], ["month", "model", "component", "failures", "rate_per_1000", "threshold"]]
          .round(2).to_string(index=False))

    telemetry = pd.read_csv(CLEAN / "fact_telemetry_daily.csv", parse_dates=["telemetry_date"])
    before, other = telemetry_signal(telemetry, tickets)
    print(f"\nError E12 on {before:.1%} of days before a pump ticket, {other:.1%} on other days")
