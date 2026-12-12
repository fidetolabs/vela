from xml.etree import ElementTree as ET

import pytest
from pydantic import ValidationError

from vela.chart_data import HeatmapData, HistogramData, ScatterData, WaterfallData
from vela.chart_plots import histogram_bins, plot_spec
from vela.render import dashboard_svg
from vela.state import Series, Store


def chart(kind, labels=(), series=(), data=None):
    s = Store("http://127.0.0.1")
    d = s.create_dashboard("Example")["dashboard_id"]
    c = s.create_chart(d, "Chart", kind, labels=list(labels),
                       series=[Series(name=name, values=values) for name, values in series], data=data)["chart_id"]
    return s, d, c


@pytest.mark.parametrize("kind,labels,series,data,tag,n", [
    ("scatter", [], [], ScatterData(points=[{"x": 1, "y": 2}, {"x": 3, "y": 2}]), "circle", 2),
    ("histogram", [], [], HistogramData(observations=[0, 1, 1, 2], bins=2), "rect", 2),
    ("heatmap", [], [], HeatmapData(x_labels=["A", "B"], y_labels=["C"],
                                    values=[[1, None]]), "rect", 20),
    ("stacked_bar", ["A", "B"], [("S1", [1, -2]), ("S2", [3, None])], None, "rect", 3),
    ("waterfall", ["Start", "Change", "End"], [("S", [1, -4, -3])],
     WaterfallData(total_indices=[0, 2]), "rect", 3),
])
def test_live_and_export_share_new_plot_marks(kind, labels, series, data, tag, n):
    s, d, c = chart(kind, labels, series, data)
    state = s.dashboard_state(d)
    plot = plot_spec(state["charts"][0])
    assert len([m for m in plot["marks"] if m["tag"] == tag]) == n
    assert any("animation" in m for m in plot["marks"])
    xml = ET.fromstring(dashboard_svg(state, c))
    assert xml.find(".//{*}desc").text == plot["description"]
    assert "Waiting for data" not in dashboard_svg(state, c)


def test_histogram_edges_and_counts():
    assert histogram_bins([0, 0.9, 1, 2], 2, (0, 2)) == ([0, 1, 2], [2, 2])
    edges, counts = histogram_bins([100, 100, 100], 5)
    assert len(edges) == 6
    assert sum(counts) == 3
    assert all(a < b for a, b in zip(edges, edges[1:]))


@pytest.mark.parametrize("payload", [
    {"observations": [1], "bins": 0},
    {"observations": [1], "bins": 5, "domain": (2, 4)},
    {"observations": [float("inf")]},
])
def test_histogram_rejects_bad_observations(payload):
    with pytest.raises(ValidationError):
        HistogramData(**payload)


def test_heatmap_requires_exact_dimensions_and_unique_labels():
    with pytest.raises(ValidationError):
        HeatmapData(x_labels=["A", "B"], y_labels=["C"], values=[[1]])
    with pytest.raises(ValidationError):
        HeatmapData(x_labels=["A", "A"], y_labels=["C"], values=[[1, 2]])


def test_waterfall_gap_not_zero_and_next_total_resets():
    s, d, _ = chart("waterfall", ["A", "B", "C", "D", "E"], [("S", [5, None, 9, 2, 3])],
                    WaterfallData(total_indices=[0, 3]))
    plot = plot_spec(s.dashboard_state(d)["charts"][0])
    segments = [m for m in plot["marks"] if "key" in m]
    assert [m["key"] for m in segments] == ["step:0", "step:3", "step:4"]
    assert "running total: 5" in segments[-1]["title"]


def test_stacked_diverging_starts_at_zero():
    s, d, _ = chart("stacked_bar", ["A"], [("S", [2]), ("T", [-1]), ("V", [4])])
    plot = plot_spec(s.dashboard_state(d)["charts"][0])
    bars = [m for m in plot["marks"] if m["tag"] == "rect"]
    assert bars[0]["attrs"]["y"] + bars[0]["attrs"]["height"] == pytest.approx(bars[1]["attrs"]["y"])
    assert bars[2]["attrs"]["y"] + bars[2]["attrs"]["height"] == pytest.approx(bars[0]["attrs"]["y"])


def test_atomic_wrong_shape_update_and_chart_kind():
    s, d, c = chart("scatter")
    with pytest.raises(ValueError):
        s.update_chart(d, c, labels=["A"], series=[Series(name="S", values=[1])])
    with pytest.raises(ValueError):
        s.update_chart(d, c, data=HistogramData(observations=[1]))
    with pytest.raises(ValueError):
        s.create_chart(d, "Chart", "unknown")
    with pytest.raises(ValueError):
        s.add_series(d, c, "Invalid", [])
    assert s.dashboard_state(d)["revision"] == 1
