"""KPIs on a tiny data set where every result can be checked by hand."""
import pandas as pd
import pytest

from kpis import cost_of_non_quality, failure_rate_by_month, mtbf_days, top_failure_patterns

MACHINES = pd.DataFrame({
    "serial": ["A", "B", "C", "D"],
    "model": ["X", "X", "Y", "Y"],
    "install_date": pd.to_datetime(["2025-10-01", "2025-10-01", "2025-10-01", "2025-11-01"]),
})
TICKETS = pd.DataFrame({
    "ticket_id": ["T1", "T2", "T3"],
    "serial": ["A", "A", "D"],
    "open_date": pd.to_datetime(["2025-10-10", "2025-11-10", "2025-11-20"]),
    "month_start": pd.to_datetime(["2025-10-01", "2025-11-01", "2025-11-01"]),
    "model": ["X", "X", "Y"],
    "component": ["Pump", "Pump", "Boiler"],
    "symptom_text": ["low pressure", "low pressure", "water not hot"],
    "repair_cost_eur": [100.0, 200.0, 400.0],
    "warranty_flag": [1, 0, 1],
})


def test_failure_rate_total():
    rates = failure_rate_by_month(TICKETS, MACHINES).set_index("month")["rate_per_1000"]
    assert rates["2025-10-01"] == pytest.approx(1 / 3 * 1000)  # 1 failure, 3 machines
    assert rates["2025-11-01"] == pytest.approx(2 / 4 * 1000)  # 2 failures, 4 machines
    assert rates["2025-12-01"] == 0


def test_failure_rate_by_model_uses_only_machines_of_that_model():
    rates = failure_rate_by_month(TICKETS, MACHINES, ["model"])
    november_y = rates[(rates["model"] == "Y") & (rates["month"] == "2025-11-01")].iloc[0]
    assert november_y["installed"] == 2
    assert november_y["rate_per_1000"] == pytest.approx(500)


def test_failure_rate_by_component_uses_all_machines():
    rates = failure_rate_by_month(TICKETS, MACHINES, ["component"])
    november_pump = rates[(rates["component"] == "Pump") & (rates["month"] == "2025-11-01")].iloc[0]
    assert november_pump["rate_per_1000"] == pytest.approx(250)


def test_mtbf():
    # A, B, C: 91 days each until 2025-12-31. D: 60 days. 3 failures.
    assert mtbf_days(TICKETS, MACHINES) == pytest.approx((3 * 91 + 60) / 3)


def test_cost_of_non_quality_counts_only_warranty():
    assert cost_of_non_quality(TICKETS) == 500
    by_component = cost_of_non_quality(TICKETS, "component").set_index("component")["repair_cost_eur"]
    assert by_component["Pump"] == 100


def test_top_pattern():
    top = top_failure_patterns(TICKETS, n=1).iloc[0]
    assert (top["component"], top["symptom_text"], top["failures"]) == ("Pump", "low pressure", 2)
