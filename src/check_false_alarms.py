"""Extra to step 6 - How reliable is the early-warning rule?

One data set can look good by luck. Here we generate 40 different fictional histories
(3 years each) and count false alarms and detected pump batches, with and without the
two guards. Not part of the pipeline; run it when the rule changes.

Run: python src/check_false_alarms.py   (about 20 seconds)
"""
import numpy as np
import pandas as pd

from early_warning import MIN_FAILURES, add_warnings
from generate_data import make_machines, make_service_tickets
from kpis import failure_rate_by_month

RUNS = 40
# Batch machines were installed from mid-January 2025, so an earlier pump alarm is false.
BATCH_START = pd.Timestamp("2025-02-01")

results = []
for seed in range(1000, 1000 + RUNS):
    rng = np.random.default_rng(seed)
    machines = make_machines(rng)
    tickets = make_service_tickets(rng, machines)
    tickets["month_start"] = tickets["open_date"].dt.to_period("M").dt.start_time
    rates = failure_rate_by_month(tickets, machines, ["component"])

    for rule, min_failures, use_min_std in [("plain mean + 3 std", 0, False),
                                            ("with both guards", MIN_FAILURES, True)]:
        warnings = add_warnings(rates, ["component"], min_failures, use_min_std)
        alarms = warnings[warnings["alarm"]]
        is_real = (alarms["component"] == "Pump") & (alarms["month"] >= BATCH_START)
        results.append({"rule": rule, "false_alarms": (~is_real).sum(), "batch_detected": is_real.any()})

summary = pd.DataFrame(results).groupby("rule").mean()
print(f"Average over {RUNS} simulated histories of 3 years:")
print(summary.round(2).to_string())
