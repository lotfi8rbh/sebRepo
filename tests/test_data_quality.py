from data_quality import check_all

COLUMNS = ["table", "rule", "row_key"]


def test_report_is_exactly_the_injected_issues(raw, injected):
    """Nothing is missed (injected - found) and there is no false finding (found - injected)."""
    found = set(check_all(raw)[COLUMNS].itertuples(index=False, name=None))
    expected = set(injected[COLUMNS].itertuples(index=False, name=None))
    assert expected - found == set()
    assert found - expected == set()


def test_sql_rejects_the_same_tickets_as_the_report(raw, con):
    """The rules exist in Python (report) and SQL (cleaning). They must agree."""
    report = check_all(raw)
    ticket_problems = report[(report["table"] == "service_tickets") & (report["rule"] != "duplicate_row")]
    rejected = con.execute("""SELECT ticket_id FROM rejected_service_ticket
                              WHERE reject_reason <> 'machine_has_invalid_install_date'""").df()
    assert set(rejected["ticket_id"]) == set(ticket_problems["row_key"])
