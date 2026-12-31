"""Step 9 - Dashboard with 4 pages (Streamlit + Plotly).

It only shows results: all numbers come from data/clean, written by src/run_all.py.

Run: streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from config import CLEAN, DOCS, OBSERVATION_END  # noqa: E402
from early_warning import telemetry_signal  # noqa: E402
from kpis import cost_of_non_quality, failure_rate_by_month, load_clean, mtbf_days, top_failure_patterns  # noqa: E402
from root_cause import prepare, rate_by, worst_batch, PRESSURE_LABELS  # noqa: E402

BLUE, ORANGE, RED = "#257de0", "#f47230", "#dc3c3d"
TEXT, GRID = "#666666", "#e7e7e7"

st.set_page_config(page_title="Coffee Machine Field Quality Monitor", page_icon="☕", layout="wide")

if not (CLEAN / "weibull_python.csv").exists():
    st.error("No results found. Please run `python src/run_all.py` first.")
    st.stop()


@st.cache_data
def load_all():
    tickets, machines = load_clean()
    telemetry = pd.read_csv(CLEAN / "fact_telemetry_daily.csv", parse_dates=["telemetry_date"])
    return tickets, machines, telemetry


tickets, machines, telemetry = load_all()
last_12_months = tickets[tickets["open_date"] > pd.Timestamp(OBSERVATION_END) - pd.DateOffset(months=12)]


def show(fig, height=330, y_title=None, x_title=None):
    """Same quiet style for every chart."""
    fig.update_layout(height=height, margin=dict(l=10, r=20, t=20, b=10), plot_bgcolor="white",
                      font=dict(color=TEXT), legend=dict(orientation="h", y=1.12, x=0), bargap=0.35)
    fig.update_xaxes(title=x_title, showgrid=False, linecolor="#c2c2c2")
    fig.update_yaxes(title=y_title, gridcolor=GRID, zeroline=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def bar_chart(labels, values, x_title, number_format=",.0f", colors=BLUE, height=250):
    """Horizontal bars, first row on top, with the value at the end of the bar."""
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=colors, width=0.5,
                           text=[f"{v:{number_format}}" for v in values], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}: %{text}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(range=[0, max(values) * 1.12])
    show(fig, height, x_title=x_title)


def header(title, subtitle):
    st.title(title)
    st.caption(f"{subtitle} · Data until {OBSERVATION_END} · **All data is fictional**")


def kpi_page():
    header("KPI overview", "Coffee Machine Field Quality Monitor")
    model = st.selectbox("Model", ["All models"] + sorted(machines["model"].unique()), width=250)
    t, t12, m = tickets, last_12_months, machines
    if model != "All models":
        t, t12, m = t[t["model"] == model], t12[t12["model"] == model], m[m["model"] == model]

    columns = st.columns(4)
    columns[0].metric("Installed machines", f"{len(m):,}")
    columns[1].metric("Failures, last 12 months", f"{len(t12):,}")
    columns[2].metric("MTBF", f"{mtbf_days(t, m):,.0f} days")
    columns[3].metric("Non-quality cost, 12 months", f"{cost_of_non_quality(t12):,.0f} EUR")

    st.subheader("Failure rate per 1,000 installed machines, by month")
    rates = failure_rate_by_month(t, m)
    # With very few machines at the start, the rate jumps without meaning.
    rates = rates[rates["installed"] >= 100]
    fig = go.Figure(go.Scatter(x=rates["month"], y=rates["rate_per_1000"], mode="lines",
                               line=dict(color=BLUE, width=2), customdata=rates[["failures", "installed"]],
                               hovertemplate="%{x|%b %Y}: %{y:.1f}<br>%{customdata[0]} failures, "
                                             "%{customdata[1]} machines<extra></extra>"))
    fig.update_yaxes(rangemode="tozero")
    fig.update_layout(hovermode="x")
    show(fig, y_title="Failures per 1,000 machines")
    st.caption("Months with fewer than 100 installed machines are not shown.")

    st.subheader("Top 3 failure patterns, last 12 months")
    top = top_failure_patterns(t)
    bar_chart(top["component"] + ": " + top["symptom_text"], top["failures"], "Number of failures", height=210)
    with st.expander("Show data"):
        st.dataframe(top.round(0), hide_index=True)
        st.dataframe(rates.round(2), hide_index=True)


def warning_page():
    header("Early warnings", "Which component fails more than its own normal level?")
    warnings = pd.read_csv(CLEAN / "early_warning_component.csv", parse_dates=["month"])
    models = pd.read_csv(CLEAN / "early_warning_model.csv", parse_dates=["month"])
    alarms = warnings[warnings["alarm"]]

    for _, a in alarms.iterrows():
        st.error(f"**{a['component']}, {a['month']:%B %Y}:** {a['rate_per_1000']:.1f} failures per 1,000 machines. "
                 f"The threshold was {a['threshold']:.1f}.", icon="🚨")
    if alarms.empty:
        st.success("No alarms.", icon="✅")

    names = sorted(warnings["component"].unique())
    start = names.index(alarms["component"].iloc[0]) if len(alarms) else 0
    component = st.selectbox("Component", names, index=start, width=250)
    data = warnings[(warnings["component"] == component) & (warnings["month"] >= "2024-01-01")]
    hits = data[data["alarm"]]

    st.subheader(f"{component}: failure rate and alarm threshold")
    fig = go.Figure()
    fig.add_scatter(x=data["month"], y=data["threshold"], name="Threshold (mean + 3 std of previous 6 months)",
                    mode="lines", line=dict(color=TEXT, width=1.5, dash="6px,4px"),
                    hovertemplate="Threshold: %{y:.1f}<extra></extra>")
    fig.add_scatter(x=data["month"], y=data["rate_per_1000"], name="Failure rate", mode="lines",
                    line=dict(color=BLUE, width=2), customdata=data["failures"],
                    hovertemplate="Rate: %{y:.1f} (%{customdata} failures)<extra></extra>")
    fig.add_scatter(x=hits["month"], y=hits["rate_per_1000"], name="Alarm", mode="markers+text",
                    text=["Alarm"] * len(hits), textposition="top left", hoverinfo="skip",
                    marker=dict(color=RED, size=12, line=dict(color="white", width=2)))
    fig.update_yaxes(rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    show(fig, y_title="Failures per 1,000 machines")
    st.caption("The alarm shows the start of a problem. Later months are not flagged again, because the high "
               "months become part of the baseline. No alarm is given below 20 failures per month.")

    left, right = st.columns(2)
    with left:
        st.subheader("Affected models")
        hit = models[models["alarm"]][["month", "model", "failures", "rate_per_1000", "threshold"]]
        hit["month"] = hit["month"].dt.strftime("%Y-%m")
        st.dataframe(hit.round(1), hide_index=True)
    with right:
        st.subheader("Signal in the machine data")
        before, other = telemetry_signal(telemetry, tickets)
        st.metric("Days with error E12 in the 14 days before a pump ticket", f"{before:.0%}")
        st.caption(f"On all other days it is {other:.1%}. Sample of {telemetry['serial'].nunique()} machines, "
                   "July-December 2025.")
    with st.expander("Show data"):
        st.dataframe(data.round(2), hide_index=True)


def root_cause_page():
    header("Root cause", "8D step D4: what do the machines with pump failures have in common?")
    m = prepare(tickets, machines, "Pump")
    worst = worst_batch(m)
    st.warning(f"**{worst['plant']}, production month {worst['production_month']}:** {worst['rate']:.0f} pump failures "
               f"per 1,000 machine-months ({worst['machines']} machines, {worst['failures']:.0f} failures).", icon="🔎")

    st.subheader("Pump failures per 1,000 machine-months, by plant and production month")
    table = rate_by(m, ["plant", "production_month"])
    grid = table.pivot(index="plant", columns="production_month", values="rate")
    fig = go.Figure(go.Heatmap(z=grid, x=grid.columns, y=grid.index, xgap=2, ygap=2,
                               colorscale=[[0, "#cce3fd"], [0.5, "#338ced"], [1, "#0e3d7e"]],
                               hovertemplate="%{y}, %{x}: %{z:.1f}<extra></extra>"))
    fig.update_xaxes(type="category")
    show(fig, 240)

    left, right = st.columns(2)
    with left:
        st.subheader("By test pressure")
        bands = rate_by(m, "pressure_band").set_index("pressure_band").loc[PRESSURE_LABELS]
        bar_chart([f"{label} bar" for label in bands.index], bands["rate"],
                  "Pump failures per 1,000 machine-months", ".1f", height=330)
        st.caption("Almost all machines of the bad batch have low pressure, but passed the test (limits 8-10 bar). "
                   "Outside the batch, low pressure does not show more failures: it marks the batch, "
                   "it is not a proven cause.")
    with right:
        st.subheader("Weibull model: pump lifetime")
        st.image(DOCS / "weibull_survival.png")
        st.caption("β > 1 means wear-out: the risk goes up with age. The bad batch wears out much earlier.")
    with st.expander("Show data"):
        st.dataframe(table.sort_values("rate", ascending=False).round(1), hide_index=True)
        st.dataframe(pd.read_csv(CLEAN / "weibull_python.csv").round(2), hide_index=True)


def cost_page():
    header("Cost of non-quality", "Repair cost of tickets under warranty")
    worst = worst_batch(prepare(tickets, machines, "Pump"))
    batch_pump = ((tickets["component"] == "Pump") & (tickets["plant"] == worst["plant"])
                  & (tickets["production_date"].dt.strftime("%Y-%m") == worst["production_month"]))
    total = cost_of_non_quality(tickets)
    batch_cost = cost_of_non_quality(tickets[batch_pump])
    rejected = pd.read_csv(CLEAN / "rejected_service_ticket.csv")

    columns = st.columns(3)
    columns[0].metric("Total since 2023", f"{total:,.0f} EUR")
    columns[1].metric("Pumps of the bad batch", f"{batch_cost:,.0f} EUR", help="All pump tickets of this batch")
    columns[2].metric("Not included: rejected tickets", f"{cost_of_non_quality(rejected):,.0f} EUR",
                      help="Warranty cost of tickets with a missing serial or a wrong date")

    st.subheader("Cost per month in EUR")
    fig = go.Figure()
    for name, part, color in [("Pumps of the bad batch", tickets[batch_pump], ORANGE),
                              ("All other failures", tickets[~batch_pump], BLUE)]:
        cost = cost_of_non_quality(part, "month_start")
        fig.add_bar(x=cost["month_start"], y=cost["repair_cost_eur"], name=name,
                    marker=dict(color=color, line=dict(color="white", width=1)),
                    hovertemplate="%{y:,.0f} EUR<extra>" + name + "</extra>")
    fig.update_layout(barmode="stack", hovermode="x unified")
    show(fig, y_title="EUR")

    st.subheader("Total cost by component in EUR")
    by_component = cost_of_non_quality(tickets, "component").sort_values("repair_cost_eur", ascending=False)
    bar_chart(by_component["component"], by_component["repair_cost_eur"], "EUR", height=320)
    st.caption("Only warranty repairs. Scrap, rework and recall costs are not in the data, "
               "so the real cost of non-quality would be higher.")
    with st.expander("Show data"):
        st.dataframe(by_component.round(0), hide_index=True)


st.navigation([
    st.Page(kpi_page, title="KPI overview", icon="📊", url_path="kpi", default=True),
    st.Page(warning_page, title="Early warnings", icon="🚨", url_path="warnings"),
    st.Page(root_cause_page, title="Root cause", icon="🔎", url_path="root-cause"),
    st.Page(cost_page, title="Cost of non-quality", icon="💶", url_path="cost"),
]).run()
