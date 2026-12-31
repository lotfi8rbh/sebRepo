import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from config import ROOT
from reliability import fit_weibull, pump_lifetimes


@pytest.fixture(scope="module")
def lifetimes(tickets, machines):
    return pump_lifetimes(tickets, machines)


def test_fit_finds_known_parameters():
    """Simulate lifetimes with beta 2 and eta 500, stop watching at day 600, fit again."""
    days = 500 * np.random.default_rng(0).weibull(2, 5000)
    data = pd.DataFrame({"days": days.clip(max=600), "failed": (days <= 600).astype(int)})
    result = fit_weibull(data)
    assert result["beta"] == pytest.approx(2, rel=0.05)
    assert result["eta_days"] == pytest.approx(500, rel=0.05)


@pytest.mark.parametrize("group", ["normal", "bad batch"])
def test_pumps_wear_out(lifetimes, group):
    """Beta is above 1, and so is the lower end of its 95 % confidence interval."""
    result = fit_weibull(lifetimes[lifetimes["group"] == group])
    assert result["beta"] > 1
    assert result["beta_low"] > 1


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="R is not installed")
def test_r_gives_the_same_result_as_python(lifetimes, tmp_path):
    (tmp_path / "data" / "clean").mkdir(parents=True)
    lifetimes.to_csv(tmp_path / "data" / "clean" / "pump_lifetimes.csv", index=False)
    subprocess.run(["Rscript", ROOT / "r" / "weibull.R"], cwd=tmp_path, check=True)

    r = pd.read_csv(tmp_path / "data" / "clean" / "weibull_r.csv").set_index("group")
    for group in ["normal", "bad batch"]:
        python = fit_weibull(lifetimes[lifetimes["group"] == group])
        assert r.loc[group, "beta"] == pytest.approx(python["beta"], rel=0.01)
        assert r.loc[group, "eta_days"] == pytest.approx(python["eta_days"], rel=0.01)
