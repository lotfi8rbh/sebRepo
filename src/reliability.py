"""Step 8 - Weibull model for the time until the first pump failure.

The shape parameter beta in plain words:
  beta < 1  the risk goes DOWN with age: early failures (assembly errors, bad parts)
  beta = 1  the risk is always the same: random failures
  beta > 1  the risk goes UP with age: wear-out
The scale parameter eta is the age (in days) at which 63.2 % of the pumps have failed.

Machines without a pump failure are not thrown away. We know that their pump lived AT LEAST
until today ("censored" data). Without them, the lifetime would look much too short.
"""
import matplotlib
matplotlib.use("Agg")  # write files, do not open a window
import matplotlib.pyplot as plt
import pandas as pd
from lifelines import KaplanMeierFitter, WeibullFitter

from config import CLEAN, DOCS, OBSERVATION_END
from kpis import load_clean
from root_cause import prepare, worst_batch

GROUPS = {"normal": "#257de0", "bad batch": "#f47230"}


def pump_lifetimes(tickets, machines):
    """One row per machine: days until the first pump failure, or until today."""
    m = prepare(tickets, machines, "Pump")
    worst = worst_batch(m)  # found by the root-cause step, not typed in by hand
    in_batch = (m["plant"] == worst["plant"]) & (m["production_month"] == worst["production_month"])

    first_failure = tickets[tickets["component"] == "Pump"].groupby("serial")["open_date"].min()
    end = m["serial"].map(first_failure)
    return pd.DataFrame({
        "serial": m["serial"],
        "group": in_batch.map({True: "bad batch", False: "normal"}),
        "failed": end.notna().astype(int),  # 1 = failure seen, 0 = still running (censored)
        "days": (end.fillna(pd.Timestamp(OBSERVATION_END)) - m["install_date"]).dt.days,
    })


def fit_weibull(lifetimes):
    """Fit one Weibull model. lifelines calls eta 'lambda_' and beta 'rho_'."""
    model = WeibullFitter().fit(lifetimes["days"], lifetimes["failed"])
    low, high = model.summary.loc["rho_", ["coef lower 95%", "coef upper 95%"]]
    return {"beta": model.rho_, "beta_low": low, "beta_high": high, "eta_days": model.lambda_,
            "machines": len(lifetimes), "failures": lifetimes["failed"].sum()}


def plot_survival(lifetimes, file):
    """Observed survival (steps) and Weibull model (smooth line) for both groups."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for group, color in GROUPS.items():
        data = lifetimes[lifetimes["group"] == group]
        observed = KaplanMeierFitter().fit(data["days"], data["failed"])
        model = WeibullFitter().fit(data["days"], data["failed"], timeline=range(1, data["days"].max() + 1))
        curve = observed.survival_function_
        ax.step(curve.index, curve.iloc[:, 0] * 100, where="post", color=color, alpha=0.4, lw=4)
        ax.plot(model.survival_function_ * 100, color=color, lw=2, label=f"{group} (β = {model.rho_:.1f})")
    ax.set(title="Pumps still working, by age (fictional data)", xlabel="Days since installation",
           ylabel="% of pumps without failure", ylim=(0, 102), xlim=(0, None))
    ax.legend(title="Line = Weibull, band = observed", frameon=False, loc="center right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e7e7e7")
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(file, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    tickets, machines = load_clean()
    lifetimes = pump_lifetimes(tickets, machines)
    lifetimes.to_csv(CLEAN / "pump_lifetimes.csv", index=False)  # also the input for r/weibull.R

    # Fit the groups separately: two different pump populations need two models.
    results = pd.DataFrame([{"group": g, **fit_weibull(lifetimes[lifetimes["group"] == g])} for g in GROUPS])
    results.to_csv(CLEAN / "weibull_python.csv", index=False)
    DOCS.mkdir(exist_ok=True)
    plot_survival(lifetimes, DOCS / "weibull_survival.png")
    print(results.round(2).to_string(index=False))
