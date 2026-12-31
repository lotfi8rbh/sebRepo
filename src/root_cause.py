"""Step 7 - Root-cause view for the flagged component (8D, step D4).

Question: what do the failing machines have in common? We compare the failure rate by
plant, production month and test pressure. Old machines had more time to fail, so we
divide by operating time: failures per 1,000 machine-months, not per machine.
"""
import pandas as pd

from config import CLEAN, OBSERVATION_END
from kpis import load_clean

PRESSURE_BINS = [0, 8.4, 8.7, 9.0, 9.3, 20]
PRESSURE_LABELS = ["below 8.4", "8.4-8.7", "8.7-9.0", "9.0-9.3", "above 9.3"]
MIN_MACHINES = 30  # smaller groups are too uncertain to rank


def prepare(tickets, machines, component):
    """One row per machine: its groups, operating months and number of failures."""
    m = machines.copy()
    m["production_month"] = m["production_date"].dt.strftime("%Y-%m")
    m["pressure_band"] = pd.cut(m["pressure_bar"], PRESSURE_BINS, labels=PRESSURE_LABELS, right=False).astype(object)
    m["machine_months"] = (pd.Timestamp(OBSERVATION_END) - m["install_date"]).dt.days / 30.4
    counts = tickets[tickets["component"] == component].groupby("serial").size()
    m["failures"] = m["serial"].map(counts).fillna(0)
    return m


def rate_by(m, group):
    """Failures per 1,000 machine-months for each value of `group` (a name or a list)."""
    table = m.groupby(group, as_index=False).agg(
        machines=("serial", "count"), failures=("failures", "sum"), machine_months=("machine_months", "sum"))
    table["rate"] = table["failures"] / table["machine_months"] * 1000
    return table


def worst_batch(m):
    """Plant + production month with the highest failure rate."""
    table = rate_by(m, ["plant", "production_month"])
    return table[table["machines"] >= MIN_MACHINES].sort_values("rate", ascending=False).iloc[0]


def write_summary(m, component):
    """Short markdown text. All numbers come from the data."""
    worst = worst_batch(m)
    in_batch = (m["plant"] == worst["plant"]) & (m["production_month"] == worst["production_month"])
    batch, rest = m[in_batch], m[~in_batch]
    rest_rate = rest["failures"].sum() / rest["machine_months"].sum() * 1000

    # Is low pressure bad everywhere, or only inside the batch?
    low_rest = rest[rest["pressure_bar"] < 8.7]
    low_rest_rate = low_rest["failures"].sum() / low_rest["machine_months"].sum() * 1000

    def table(group):
        lines = [f"| {group.replace('_', ' ')} | machines | failures | per 1,000 machine-months |", "|---|---|---|---|"]
        rows = rate_by(m, group)
        if group == "production_month":
            rows = rows.sort_values("rate", ascending=False).head(5)
        lines += [f"| {r[group]} | {r['machines']} | {r['failures']:.0f} | {r['rate']:.1f} |" for _, r in rows.iterrows()]
        return "\n".join(lines)

    return f"""# Root-cause view (8D step D4): {component}

*All data is fictional.*

**Main finding:** machines from **{worst['plant']}, production month {worst['production_month']}**
have {worst['rate']:.0f} {component.lower()} failures per 1,000 machine-months.
All other machines have {rest_rate:.1f}, so the batch is **{worst['rate'] / rest_rate:.0f} times worse**.
The batch is {len(batch)} machines ({len(batch) / len(m):.1%} of all) and causes
{batch['failures'].sum() / m['failures'].sum():.0%} of all {component.lower()} failures.

**Test pressure:** the batch has a mean of {batch['pressure_bar'].mean():.2f} bar, other machines
{rest['pressure_bar'].mean():.2f} bar. {(batch['test_result'] == 'PASS').mean():.0%} of the batch still passed
the end-of-line test (limits 8-10 bar).
Outside the batch, machines below 8.7 bar have a rate of {low_rest_rate:.1f}
({len(low_rest)} machines, {low_rest['failures'].sum():.0f} failures), compared with {rest_rate:.1f} for all other machines.
So low pressure is a **marker of the bad batch**, but this data does not prove that it is the cause.

**Next steps**
- D3 containment: check stock and installed machines of this batch.
- D4 confirmation: open failed pumps and check the supplier lot. Data shows *where* the problem is, not the physical cause.
- D5/D6: after the corrective action, follow the failure rate of new production months.
- D7: test a tighter pressure limit or a trend alarm on the end-of-line test.

## By plant
{table('plant')}

## By production month (5 worst)
{table('production_month')}

## By test pressure (bar)
{table('pressure_band')}
"""


if __name__ == "__main__":
    tickets, machines = load_clean()
    warnings = pd.read_csv(CLEAN / "early_warning_component.csv")
    flagged = warnings.loc[warnings["alarm"], "component"].unique()
    if len(flagged) == 0:
        print("No component is flagged, nothing to analyse.")
    for component in flagged:
        text = write_summary(prepare(tickets, machines, component), component)
        file = CLEAN / f"root_cause_{component.lower().replace(' ', '_')}.md"
        file.write_text(text)
        print(text)
