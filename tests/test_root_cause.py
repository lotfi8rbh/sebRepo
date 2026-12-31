from root_cause import prepare, worst_batch, write_summary


def test_worst_batch_is_the_injected_one(tickets, machines):
    prepared = prepare(tickets, machines, "Pump")
    worst = worst_batch(prepared)
    assert (worst["plant"], worst["production_month"]) == ("Plant B", "2025-01")
    assert "Plant B, production month 2025-01" in write_summary(prepared, "Pump")


def test_every_ticket_is_counted_once(tickets, machines):
    prepared = prepare(tickets, machines, "Pump")
    assert prepared["failures"].sum() == (tickets["component"] == "Pump").sum()
