import pandas as pd

from early_warning import add_warnings, telemetry_signal
from kpis import failure_rate_by_month


def make_rates(failures):
    """Small rate table: one component, 1,000 machines, so rate = number of failures."""
    return pd.DataFrame({
        "month": pd.date_range("2025-01-01", periods=len(failures), freq="MS"),
        "component": "Pump", "failures": failures, "installed": 1000,
        "rate_per_1000": [float(f) for f in failures],
    })


def test_only_the_injected_pump_problem_is_flagged(tickets, machines):
    warnings = add_warnings(failure_rate_by_month(tickets, machines, ["component"]), ["component"])
    alarms = warnings[warnings["alarm"]]
    assert set(alarms["component"]) == {"Pump"}
    # The batch was installed from January 2025 on, so an earlier alarm would be a false one.
    assert alarms["month"].min() >= pd.Timestamp("2025-02-01")


def test_jump_is_flagged_and_the_month_is_not_in_its_own_baseline():
    result = add_warnings(make_rates([30, 32, 28, 31, 29, 30, 90]), ["component"])
    assert result["alarm"].tolist() == [False] * 6 + [True]
    assert result["baseline"].iloc[-1] == 30


def test_small_numbers_do_not_raise_an_alarm():
    assert not add_warnings(make_rates([1, 1, 1, 1, 1, 1, 9]), ["component"])["alarm"].any()


def test_very_stable_baseline_does_not_raise_an_alarm():
    """33 after six months of exactly 30 is normal variation, although the std is 0."""
    rates = make_rates([30, 30, 30, 30, 30, 30, 33])
    assert not add_warnings(rates, ["component"])["alarm"].any()
    assert add_warnings(rates, ["component"], use_min_std=False)["alarm"].iloc[-1]


def test_error_code_e12_appears_before_pump_failures(con, tickets):
    telemetry = con.execute("SELECT * FROM fact_telemetry_daily").df()
    before, other = telemetry_signal(telemetry, tickets)
    assert before > 10 * other
