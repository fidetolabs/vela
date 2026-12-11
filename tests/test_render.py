import xml.etree.ElementTree as ET

import pytest

from vela.render import dashboard_svg, fmt
from vela.state import Series, Store


def build():
    store=Store("http://127.0.0.1:8765")
    dashboard=store.create_dashboard("Portfolio <live>")
    bar=store.create_chart(dashboard["dashboard_id"],"Accounts",labels=["a","b","c"],
                           series=[Series(name="value",values=[3,None,-2]),Series(name="cost",values=[1,2,3])])
    line=store.create_chart(dashboard["dashboard_id"],"History",kind="line",unit="KRW",
                            labels=["mon","tue"],series=[Series(name="total",values=[5,7])])
    return store,dashboard["dashboard_id"],bar["chart_id"],line["chart_id"]


def test_whole_dashboard_is_valid_svg_with_both_charts():
    store,dashboard_id,_,_=build()
    drawing=dashboard_svg(store.dashboard_state(dashboard_id))
    root=ET.fromstring(drawing)   # parses, so attributes and text are escaped
    assert root.tag=="{http://www.w3.org/2000/svg}svg"
    assert "Portfolio <live>" in drawing or "Portfolio &lt;live&gt;" in drawing
    texts=[node.text for node in root.iter() if node.text]
    assert "Accounts" in texts and "History" in texts
    assert "Revision 2" in texts
    assert len([n for n in root.iter() if n.tag.endswith("rect")])>3
    assert [n for n in root.iter() if n.tag.endswith("path")], "line chart draws a path"


def test_one_chart_can_be_rendered_alone():
    store,dashboard_id,bar_id,line_id=build()
    state=store.dashboard_state(dashboard_id)
    only_line=dashboard_svg(state,line_id)
    texts=[node.text for node in ET.fromstring(only_line).iter() if node.text]
    assert "History" in texts and "Accounts" not in texts
    with pytest.raises(ValueError):
        dashboard_svg(state,"nope")


def test_empty_and_dataless_charts_still_render():
    store=Store("http://127.0.0.1:8765")
    dashboard=store.create_dashboard("Empty")
    assert "No charts yet" in dashboard_svg(store.dashboard_state(dashboard["dashboard_id"]))
    store.create_chart(dashboard["dashboard_id"],"Nothing")
    assert "Waiting for data" in dashboard_svg(store.dashboard_state(dashboard["dashboard_id"]))


def test_numbers_read_like_the_browser():
    assert fmt(0)=="0"
    assert fmt(50350609)=="50.4M"
    assert fmt(2.5e9)=="2.5B"
    assert fmt(223.5)=="223.5"
    assert fmt(12)=="12"
    assert fmt(0.25)=="0.25"
    assert fmt(1e13).startswith("1.00e")
