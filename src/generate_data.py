"""Step 2 - Generate FICTIONAL data for the four sources.

Nothing here comes from a real company: models, plants, failures and costs are
invented. The seed is fixed, so every run writes exactly the same files.

Run: python src/generate_data.py
"""
import numpy as np
import pandas as pd

from config import OBSERVATION_END, RAW, SOURCES

SEED = 42
N_MACHINES = 5000
END = pd.Timestamp(OBSERVATION_END)

# --- The injected problem: pumps built into Plant B machines in January 2025 ---
BATCH_PLANT = "Plant B"
BATCH_MONTH = "2025-01"
BATCH_SIZE = 150

# component: (Weibull shape, Weibull scale in days, mean repair cost in EUR)
# shape 1 = random failures, shape > 1 = wear-out
COMPONENTS = {
    "Pump": (2.2, 2600, 380),
    "Grinder": (1.0, 5900, 290),
    "Brew unit": (1.0, 4500, 250),
    "Milk system": (1.0, 3600, 180),
    "Boiler": (1.0, 9800, 520),
    "Electronics": (1.0, 7400, 430),
}
BATCH_PUMP_WEIBULL = (3.5, 210)  # bad pumps wear out after about 7 months

SYMPTOMS = {
    "Pump": ["low pressure", "loud noise", "no water flow"],
    "Grinder": ["grinder blocked", "uneven grind"],
    "Brew unit": ["brew unit stuck", "coffee too weak"],
    "Milk system": ["no milk foam", "milk leaking"],
    "Boiler": ["water not hot", "heating timeout"],
    "Electronics": ["display dark", "machine does not start"],
}


def make_machines(rng):
    """One row per machine. The last BATCH_SIZE machines are the bad pump batch."""
    production = pd.Timestamp("2023-01-01") + pd.to_timedelta(
        rng.integers(0, 912, N_MACHINES), unit="D"  # 2023-01-01 to 2025-06-30
    )
    machines = pd.DataFrame({
        "serial": [f"SN{100000 + i}" for i in range(N_MACHINES)],
        "model": rng.choice(["CM-100", "CM-300", "CM-500", "CM-900"], N_MACHINES, p=[0.3, 0.3, 0.25, 0.15]),
        "production_date": production,
        "plant": rng.choice(["Plant A", "Plant B", "Plant C"], N_MACHINES, p=[0.4, 0.35, 0.25]),
        "country": rng.choice(["DE", "FR", "AT", "CH", "NL", "UK"], N_MACHINES, p=[0.4, 0.2, 0.1, 0.1, 0.1, 0.1]),
    })
    batch = machines.index[-BATCH_SIZE:]
    machines.loc[batch, "plant"] = BATCH_PLANT
    machines.loc[batch, "production_date"] = pd.Timestamp(BATCH_MONTH) + pd.to_timedelta(
        rng.integers(0, 31, BATCH_SIZE), unit="D"
    )
    # Machines are installed two weeks to two months after production.
    machines["install_date"] = machines["production_date"] + pd.to_timedelta(
        rng.integers(14, 61, N_MACHINES), unit="D"
    )
    return machines[["serial", "model", "production_date", "plant", "install_date", "country"]]


def is_batch(machines):
    """True for machines from the bad plant and month (also the regular ones built there)."""
    month = machines["production_date"].dt.strftime("%Y-%m")
    return ((machines["plant"] == BATCH_PLANT) & (month == BATCH_MONTH)).to_numpy()


def make_production_tests(rng, machines):
    """End-of-line test. The bad batch has lower pressure but is still inside 8-10 bar."""
    mean_pressure = np.where(is_batch(machines), 8.45, 9.0)
    pressure = rng.normal(mean_pressure, 0.15).round(2)
    temp = rng.normal(92, 0.8, len(machines)).round(1)
    passed = (pressure >= 8) & (pressure <= 10) & (temp >= 90) & (temp <= 94)
    return pd.DataFrame({
        "serial": machines["serial"],
        "test_date": machines["production_date"],
        "test_result": np.where(passed, "PASS", "FAIL"),
        "pressure_bar": pressure,
        "temp_c": temp,
    })


def make_service_tickets(rng, machines):
    """Draw a time to failure per machine and component; after a repair the clock restarts."""
    parts = []
    for component, (shape, scale, cost) in COMPONENTS.items():
        start = machines["install_date"].copy()
        shapes = np.full(len(machines), shape)
        scales = np.full(len(machines), float(scale))
        if component == "Pump":
            shapes[is_batch(machines)] = BATCH_PUMP_WEIBULL[0]
            scales[is_batch(machines)] = BATCH_PUMP_WEIBULL[1]

        while len(start) > 0:
            # At least 1 day. The cap only avoids dates too far away for pandas.
            days = np.ceil(scales * rng.weibull(shapes)).clip(1, 20000)
            failure = start + pd.to_timedelta(days, unit="D")
            seen = (failure <= END).to_numpy()  # later failures have not happened yet
            index = start.index[seen]
            symptoms = rng.choice(SYMPTOMS[component], len(index))
            # Bad pumps (short lifetime) mostly show the same symptom: low pressure.
            bad_pump = scales[seen] == BATCH_PUMP_WEIBULL[1]
            symptoms = np.where(bad_pump & (rng.random(len(index)) < 0.8), "low pressure", symptoms)
            parts.append(pd.DataFrame({
                "serial": machines.loc[index, "serial"],
                "open_date": failure[seen],
                "component": component,
                "symptom_text": symptoms,
                "repair_cost_eur": (cost * rng.normal(1, 0.2, len(index)).clip(0.4)).round(2),
                "install_date": machines.loc[index, "install_date"],
            }))
            # The replacement part is a normal one, so it uses the normal lifetime.
            start = failure[seen]
            shapes = np.full(len(start), shape)
            scales = np.full(len(start), float(scale))

    tickets = pd.concat(parts).sort_values(["open_date", "serial", "component"]).reset_index(drop=True)
    tickets.insert(0, "ticket_id", [f"T{10000 + i}" for i in range(len(tickets))])
    # Warranty covers the first 24 months after installation.
    in_warranty = tickets["open_date"] <= tickets["install_date"] + pd.DateOffset(months=24)
    tickets["warranty_flag"] = in_warranty.astype(int)
    return tickets.drop(columns="install_date")


def make_telemetry(rng, machines, tickets):
    """Daily cups and error codes, July-December 2025, for 200 sample machines.

    Error E12 (low pump pressure) becomes frequent in the 14 days before a pump failure.
    """
    batch = machines[is_batch(machines)].sample(50, random_state=SEED)
    others = machines[~is_batch(machines)].sample(150, random_state=SEED)
    sample = pd.concat([batch, others])
    dates = pd.DataFrame({"date": pd.date_range("2025-07-01", END)})
    tele = sample[["serial", "install_date"]].merge(dates, how="cross")
    tele = tele[tele["date"] >= tele["install_date"]].drop(columns="install_date").reset_index(drop=True)
    tele["cups"] = rng.poisson(120, len(tele))

    # Mark the 14 days before each pump ticket.
    pump = tickets.loc[tickets["component"] == "Pump", ["serial", "open_date"]]
    near = tele.reset_index().merge(pump, on="serial")
    days_left = (near["open_date"] - near["date"]).dt.days
    near_rows = near.loc[days_left.between(1, 14), "index"].unique()

    chance_e12 = np.full(len(tele), 0.005)
    chance_e12[near_rows] = 0.35
    e12 = rng.random(len(tele)) < chance_e12
    e30 = rng.random(len(tele)) < 0.01  # E30 = water tank empty, unrelated noise
    tele["error_codes"] = np.select([e12 & e30, e12, e30], ["E12;E30", "E12", "E30"], default="")
    return tele


def inject_issues(rng, machines, tests, tickets, telemetry):
    """Damage some rows on purpose. Returns the damaged tables and a list of what was done.

    The list is only used by the tests, never by the analysis.
    """
    log = []

    def note(table, rule, keys):
        log.extend({"table": table, "rule": rule, "row_key": key} for key in keys)

    def pick(df, *sizes):
        """Choose separate groups of rows, so that one row never has two issues."""
        rows = rng.choice(df.index, sum(sizes), replace=False)
        return np.split(rows, np.cumsum(sizes)[:-1])

    # Dates become text, as in a real CSV export. This also allows impossible dates.
    for df, columns in [(machines, ["production_date", "install_date"]), (tests, ["test_date"]),
                        (tickets, ["open_date"]), (telemetry, ["date"])]:
        for column in columns:
            df[column] = df[column].dt.strftime("%Y-%m-%d")

    # machines
    dup, bad_install = pick(machines, 10, 8)
    before = pd.to_datetime(machines.loc[bad_install, "production_date"]) - pd.Timedelta(days=30)
    machines.loc[bad_install, "install_date"] = before.dt.strftime("%Y-%m-%d")
    note("machines", "duplicate_row", machines.loc[dup, "serial"])
    note("machines", "install_before_production", machines.loc[bad_install, "serial"])
    machines = pd.concat([machines, machines.loc[dup]])

    # production tests
    dup, no_pressure, bad_pressure = pick(tests, 15, 12, 6)
    tests.loc[no_pressure, "pressure_bar"] = np.nan
    tests.loc[bad_pressure, "pressure_bar"] = 99.0
    note("production_tests", "duplicate_row", tests.loc[dup, "serial"])
    note("production_tests", "missing_pressure", tests.loc[no_pressure, "serial"])
    note("production_tests", "implausible_pressure", tests.loc[bad_pressure, "serial"])
    tests = pd.concat([tests, tests.loc[dup]])

    # service tickets
    dup, no_serial, unknown, early, future, impossible = pick(tickets, 25, 40, 10, 10, 6, 5)
    tickets.loc[no_serial, "serial"] = None
    tickets.loc[unknown, "serial"] = [f"XX{i:06d}" for i in range(len(unknown))]
    tickets.loc[early, "open_date"] = "2022-06-15"  # before any machine was built
    tickets.loc[future, "open_date"] = "2099-01-01"
    tickets.loc[impossible, "open_date"] = "2025-02-30"
    for rule, rows in [("duplicate_row", dup), ("missing_serial", no_serial), ("unknown_serial", unknown),
                       ("ticket_before_install", early), ("date_in_future", future),
                       ("impossible_date", impossible)]:
        note("service_tickets", rule, tickets.loc[rows, "ticket_id"])
    tickets = pd.concat([tickets, tickets.loc[dup]])

    # telemetry
    dup, negative = pick(telemetry, 20, 5)
    telemetry.loc[negative, "cups"] = -1
    keys = telemetry["serial"] + "|" + telemetry["date"]
    note("telemetry", "duplicate_row", keys[dup])
    note("telemetry", "negative_cups", keys[negative])
    telemetry = pd.concat([telemetry, telemetry.loc[dup]])

    raw = {"machines": machines, "production_tests": tests, "service_tickets": tickets, "telemetry": telemetry}
    return raw, pd.DataFrame(log)


def generate(seed=SEED):
    """Create all four tables in memory."""
    rng = np.random.default_rng(seed)
    machines = make_machines(rng)
    tests = make_production_tests(rng, machines)
    tickets = make_service_tickets(rng, machines)
    telemetry = make_telemetry(rng, machines, tickets)
    return inject_issues(rng, machines, tests, tickets, telemetry)


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    raw, injected = generate()
    for name, df in raw.items():
        df.to_csv(RAW / SOURCES[name], index=False)
        print(f"{SOURCES[name]}: {len(df)} rows")
    injected.to_csv(RAW / "fictional_injected_issues.csv", index=False)
    print(f"fictional_injected_issues.csv: {len(injected)} rows (answer key for the tests)")
