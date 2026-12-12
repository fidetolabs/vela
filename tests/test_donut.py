from xml.etree import ElementTree as ET

import pytest

from vela.chart_data import DonutData
from vela.chart_plots import plot_spec
from vela.render import dashboard_svg
from vela.state import Series, Store


def test_donut_partial_total_and_export_share_geometry():
    store = Store("http://127.0.0.1")
    dashboard = store.create_dashboard("Backlog")["dashboard_id"]
    chart_id = store.create_chart(dashboard, "Recognition timing", "donut", "USD billion",
                                  ["Next 12 months", "Later"], data=DonutData(total=65.3))["chart_id"]
    store.update_chart(dashboard, chart_id, series=[Series(name="RPO", values=[33.6, None])])
    state = store.dashboard_state(dashboard)
    assert state["charts"][0]["data"] == {"total": 65.3}
    plot = plot_spec(state["charts"][0])
    paths = [m for m in plot["marks"] if m["tag"] == "path"]
    assert len(paths) == 1
    assert "Later: —" in plot["description"]
    arc = ET.fromstring(dashboard_svg(state, chart_id)).find(".//{*}path")
    assert arc.attrib["d"] == paths[0]["attrs"]["d"]
    store.update_chart(dashboard, chart_id, series=[Series(name="RPO", values=[33.6, 31.7])])
    full = plot_spec(store.dashboard_state(dashboard)["charts"][0])
    assert sum(m["tag"] == "path" for m in full["marks"]) == 2


@pytest.mark.parametrize("values", [[-1, 10], [66, None]])
def test_donut_rejects_invalid_values_atomically(values):
    store = Store("http://127.0.0.1")
    d = store.create_dashboard("D")["dashboard_id"]
    c = store.create_chart(d, "Donut", "donut", labels=["A", "B"], data=DonutData(total=65.3))["chart_id"]
    with pytest.raises(ValueError):
        store.update_chart(d, c, series=[Series(name="Parts", values=values)])
    assert store.dashboard_state(d)["revision"] == 1
