"""Step 5 - Quality KPIs. Each function takes plain tables and returns a table or a number.

Definitions
- Failure           = one valid service ticket.
- Failure rate      = failures in a month / machines installed at the end of that month * 1000.
- MTBF              = total operating days of all machines / number of failures.
- Cost of non-quality = sum of repair_cost_eur for tickets under warranty (paid by us).
"""
import pandas as pd

from config import CLEAN, OBSERVATION_END


def load_clean():
    """Read the ticket and machine tables written by build_model.py."""
    tickets = pd.read_csv(CLEAN / "v_ticket_detail.csv",
                          parse_dates=["open_date", "month_start", "production_date", "install_date"])
    machines = pd.read_csv(CLEAN / "dim_machine.csv", parse_dates=["production_date", "install_date"])
    return tickets, machines


def installed_base(machines, months):
    """Number of machines installed at the end of each month."""
    return pd.Series([(machines["install_date"] <= month + pd.offsets.MonthEnd(0)).sum() for month in months],
                     index=months)


def failure_rate_by_month(tickets, machines, by=()):
    """Failure rate per 1,000 installed machines, per month and optional group.

    `by` can contain "model" and/or "component". For a model, only machines of that
    model are counted. For a component, all machines are counted (each has every component).
    """
    by = list(by)
    months = pd.date_range(machines["install_date"].min().replace(day=1), OBSERVATION_END, freq="MS")

    # 1. Count the tickets. One column per group, one row per month; no ticket = 0.
    if by:
        counts = tickets.groupby(["month_start"] + by).size().unstack(by, fill_value=0)
    else:
        counts = tickets.groupby("month_start").size().to_frame("all")
    counts = counts.reindex(months, fill_value=0)

    # 2. Turn it into a long table and add the number of installed machines.
    rows = []
    for column in counts.columns:
        names = column if isinstance(column, tuple) else (column,)
        group = dict(zip(by, names))
        fleet = machines[machines["model"] == group["model"]] if "model" in group else machines
        rows.append(pd.DataFrame({
            "month": months, **group,
            "failures": counts[column].to_numpy(),
            "installed": installed_base(fleet, months).to_numpy(),
        }))
    result = pd.concat(rows, ignore_index=True)

    # 3. Months without any installed machine have no rate.
    result["rate_per_1000"] = result["failures"] / result["installed"].where(result["installed"] > 0) * 1000
    return result


def mtbf_days(tickets, machines, end=OBSERVATION_END):
    """Mean time between failures: total operating days / number of failures."""
    operating_days = (pd.Timestamp(end) - machines["install_date"]).dt.days.clip(lower=0).sum()
    return operating_days / len(tickets) if len(tickets) else float("inf")


def cost_of_non_quality(tickets, by=None):
    """Warranty repair cost in EUR: one total, or a table when `by` is given."""
    warranty = tickets[tickets["warranty_flag"] == 1]
    if by is None:
        return warranty["repair_cost_eur"].sum()
    return warranty.groupby(by, as_index=False)["repair_cost_eur"].sum()


def top_failure_patterns(tickets, n=3, months=12, end=OBSERVATION_END):
    """Most frequent component + symptom combinations in the last `months` months."""
    start = pd.Timestamp(end) - pd.DateOffset(months=months)
    recent = tickets[tickets["open_date"] > start]
    patterns = recent.groupby(["component", "symptom_text"], as_index=False).agg(
        failures=("ticket_id", "count"), repair_cost_eur=("repair_cost_eur", "sum"))
    return patterns.sort_values("failures", ascending=False).head(n).reset_index(drop=True)


if __name__ == "__main__":
    tickets, machines = load_clean()
    failure_rate_by_month(tickets, machines).to_csv(CLEAN / "kpi_failure_rate_total.csv", index=False)
    failure_rate_by_month(tickets, machines, ["component"]).to_csv(
        CLEAN / "kpi_failure_rate_component.csv", index=False)
    failure_rate_by_month(tickets, machines, ["model"]).to_csv(CLEAN / "kpi_failure_rate_model.csv", index=False)
    print(f"MTBF: {mtbf_days(tickets, machines):.0f} days")
    print(f"Cost of non-quality: {cost_of_non_quality(tickets):,.0f} EUR")
    print(top_failure_patterns(tickets).to_string(index=False))
