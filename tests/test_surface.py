"""The surface: a function of two numbers, drawn as a shape.

A heatmap and a surface answer different questions about the same matrix. The
heatmap is better for reading ONE cell -- point at a row and a column. The
surface is for the SHAPE: a valley with a flat floor and a cliff on one side is
a sentence about how an answer responds to two knobs, and a grid of coloured
squares does not say it.
"""
from __future__ import annotations

import pytest

from vela.chart_data import SurfaceData, validate_chart
from vela.chart_plots import plot_spec
from vela.state import Store


def grid(rows: int = 4, cols: int = 5) -> dict:
    return {
        "x": [float(i) for i in range(cols)],
        "y": [float(j) for j in range(rows)],
        "z": [[float(i * j) for i in range(cols)] for j in range(rows)],
        "x_label": "process variance",
        "y_label": "measurement variance",
        "z_label": "error",
    }


def test_a_surface_needs_a_grid_that_matches_its_axes():
    SurfaceData.model_validate(grid())

    short_row = grid()
    short_row["z"][0] = short_row["z"][0][:-1]
    with pytest.raises(ValueError, match="one z cell per x"):
        SurfaceData.model_validate(short_row)

    missing_row = grid()
    missing_row["z"] = missing_row["z"][:-1]
    with pytest.raises(ValueError, match="one z row per y"):
        SurfaceData.model_validate(missing_row)


def test_an_axis_that_does_not_increase_is_refused():
    """The picture leans on order: unsorted axes fold the surface over itself."""
    jumbled = grid()
    jumbled["x"] = [0.0, 2.0, 1.0, 3.0, 4.0]
    with pytest.raises(ValueError, match="must increase"):
        SurfaceData.model_validate(jumbled)


def test_one_point_on_an_axis_is_not_a_surface():
    flat = grid(rows=1, cols=5)
    with pytest.raises(ValueError, match="at least two"):
        SurfaceData.model_validate(flat)


def test_a_surface_takes_typed_data_and_not_labels():
    with pytest.raises(ValueError, match="typed data"):
        validate_chart("surface", ["a"], [{"name": "s", "values": [1.0]}], None)


def test_a_hole_in_the_surface_is_a_hole_and_not_a_floor():
    """A missing cell drops its quad. A null drawn at zero is a claim nobody made."""
    holed = grid()
    holed["z"][1][1] = None
    chart = {"kind": "surface", "labels": [], "series": [], "data": holed}
    whole = {"kind": "surface", "labels": [], "series": [], "data": grid()}
    quads = lambda spec: len([m for m in spec["marks"] if (m.get("key") or "").startswith("quad:")])
    assert quads(plot_spec(chart)) == quads(plot_spec(whole)) - 4


def test_the_near_ridge_is_painted_after_the_far_one():
    """Painter's algorithm: without it the far valley draws over the near peak."""
    spec = plot_spec({"kind": "surface", "labels": [], "series": [], "data": grid()})
    order = [m["key"] for m in spec["marks"] if (m.get("key") or "").startswith("quad:")]
    depth = [sum(int(n) for n in key.split(":")[1:]) for key in order]
    assert depth == sorted(depth)


def test_the_description_says_what_the_surface_is_of():
    spec = plot_spec({"kind": "surface", "labels": [], "series": [], "data": grid()})
    assert "error runs from" in spec["description"]
    assert "5 by 4 points" in spec["description"]


def test_a_surface_can_be_created_and_updated_through_the_store():
    store = Store("http://127.0.0.1:0")
    dashboard = store.create_dashboard("sim")["dashboard_id"]
    chart = store.create_chart(dashboard, "error", "surface",
                               data=SurfaceData.model_validate(grid()))
    state = store.dashboard_state(dashboard)
    assert state["charts"][0]["kind"] == "surface"

    moved = grid()
    moved["z"][0][0] = 9.0
    after = store.update_chart(dashboard, chart["chart_id"],
                               data=SurfaceData.model_validate(moved))
    assert store.dashboard_state(dashboard)["charts"][0]["data"]["z"][0][0] == 9.0
    assert after["revision"] > chart["revision"]
