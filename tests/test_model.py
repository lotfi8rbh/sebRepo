def count(con, sql):
    return con.execute(sql).fetchone()[0]


def test_no_orphan_serials_in_fact_table(con):
    assert count(con, """
        SELECT COUNT(*) FROM fact_service_ticket f
        LEFT JOIN dim_machine m ON m.serial = f.serial
        WHERE m.serial IS NULL""") == 0


def test_no_ticket_is_lost(con, raw):
    """Every distinct raw ticket is either in the fact table or in the reject table."""
    good = count(con, "SELECT COUNT(*) FROM fact_service_ticket")
    rejected = count(con, "SELECT COUNT(*) FROM rejected_service_ticket")
    assert good + rejected == raw["service_tickets"]["ticket_id"].nunique()


def test_joins_do_not_multiply_tickets(con):
    assert count(con, "SELECT COUNT(*) FROM v_ticket_detail") == count(
        con, "SELECT COUNT(*) FROM fact_service_ticket")


def test_tickets_are_never_before_installation(tickets):
    assert (tickets["open_date"] >= tickets["install_date"]).all()
