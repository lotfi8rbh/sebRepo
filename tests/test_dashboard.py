"""Open each of the 4 pages without a browser and check that there is no error."""
import pytest

from config import CLEAN, ROOT

testing = pytest.importorskip("streamlit.testing.v1")


@pytest.mark.skipif(not (CLEAN / "weibull_python.csv").exists(), reason="run src/run_all.py first")
@pytest.mark.parametrize("page, title", [("kpi_page", "KPI overview"), ("warning_page", "Early warnings"),
                                         ("root_cause_page", "Root cause"), ("cost_page", "Cost of non-quality")])
def test_page_opens(page, title):
    # Replace the navigation at the end of the file by one page.
    code = (ROOT / "dashboard" / "app.py").read_text().split("st.navigation(")[0] + f"\n{page}()\n"
    code = code.replace("__file__", repr(str(ROOT / "dashboard" / "app.py")))
    app = testing.AppTest.from_string(code, default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == title
