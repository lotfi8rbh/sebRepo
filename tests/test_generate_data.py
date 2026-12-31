import pandas as pd

from generate_data import generate


def test_row_counts(raw):
    assert raw["machines"]["serial"].nunique() == 5000
    assert raw["production_tests"]["serial"].nunique() == 5000
    assert 2700 <= len(raw["service_tickets"]) <= 3300  # about 3,000
    assert raw["telemetry"]["serial"].nunique() == 200


def test_same_seed_gives_same_data():
    first, _ = generate(seed=1)
    second, _ = generate(seed=1)
    for name in first:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_injected_pump_problem_exists(raw):
    machines = raw["machines"].drop_duplicates("serial")
    in_batch = (machines["plant"] == "Plant B") & machines["production_date"].str.startswith("2025-01")
    pump_serials = raw["service_tickets"].query("component == 'Pump'")["serial"]
    share_failed = machines["serial"].isin(pump_serials)
    assert share_failed[in_batch].mean() > 0.5
    assert share_failed[~in_batch].mean() < 0.1
