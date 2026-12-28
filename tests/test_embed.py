"""One chart, embeddable on its own: the page, its frame policy, its liveness.

A dashboard is something you open; **one chart is something another local
screen puts inside itself**, and those are different enough to need their own
route, their own stream and their own frame policy. Vela still draws it -- the
embed reads the same state through the same plot spec -- it just stops deciding
how big it is and who may hold it.
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from vela.state import Series, Store
from vela.web import EMBED_FRAME_ANCESTORS, create_app


@pytest.fixture
def served():
    store = Store("http://127.0.0.1:8799")
    dashboard = store.create_dashboard("the Nile, filtered")
    chart = store.create_chart(
        dashboard["dashboard_id"], "annual flow at Aswan", "line", unit="10^8 m^3",
        labels=["1871", "1872"], series=[Series(name="observed", values=[1120.0, 1160.0])],
    )
    other = store.create_chart(
        dashboard["dashboard_id"], "something else", "bar",
        labels=["a"], series=[Series(name="s", values=[1.0])],
    )
    token = dashboard["url"].rsplit("/", 1)[-1]
    client = TestClient(create_app(store), base_url="http://127.0.0.1:8799")
    return store, client, token, chart, other, dashboard["dashboard_id"]


def test_create_chart_mints_a_handle_for_that_one_chart(served):
    store, _client, token, chart, other, dashboard_id = served
    assert chart["embed_url"] == f"vela://127.0.0.1:8799/v/{token}/c/{chart['chart_id']}"
    # Every tool that touches a chart hands the same handle back, so whichever
    # call an agent reports is the one that can be shown.
    again = store.add_series(dashboard_id, chart["chart_id"], "filtered mean", [1130.0, 1150.0])
    assert again["embed_url"] == chart["embed_url"]
    assert store.update_chart(dashboard_id, chart["chart_id"])["embed_url"] == chart["embed_url"]
    assert other["embed_url"] != chart["embed_url"]


def test_the_embed_page_is_served_for_a_known_chart_only(served):
    _store, client, token, chart, _other, _did = served
    page = client.get(f"/v/{token}/c/{chart['chart_id']}")
    assert page.status_code == 200
    assert 'class="embed"' in page.text
    assert client.get(f"/v/{token}/c/no-such-chart").status_code == 404
    assert client.get(f"/v/not-a-token/c/{chart['chart_id']}").status_code == 404


def test_only_that_chart_travels_down_the_embed_stream(served):
    _store, client, token, chart, other, _did = served
    with client.stream("GET", f"/v/{token}/c/{chart['chart_id']}/events") as answer:
        assert answer.status_code == 200
        for line in answer.iter_lines():
            if line.startswith("data: "):
                state = json.loads(line[6:])
                break
    assert [c["id"] for c in state["charts"]] == [chart["chart_id"]]
    assert other["chart_id"] not in json.dumps(state)
    # Drawn by Vela, not by whoever frames it: the chart's own numbers and
    # Vela's own reading of them come down this wire, and the page in the frame
    # is Vela's page.
    assert state["charts"][0]["series"][0]["values"] == [1120.0, 1160.0]
    assert state["charts"][0]["kind"] == "line"


def test_a_chart_may_be_framed_locally_and_a_dashboard_may_not(served):
    _store, client, token, chart, _other, _did = served
    embed = client.get(f"/v/{token}/c/{chart['chart_id']}")
    whole = client.get(f"/v/{token}")
    assert "frame-ancestors 'none'" in whole.headers["Content-Security-Policy"]
    policy = embed.headers["Content-Security-Policy"]
    assert f"frame-ancestors {' '.join(EMBED_FRAME_ANCESTORS)}" in policy
    # Everything else about the policy is unchanged, including no inline script.
    assert "script-src 'self'" in policy and "object-src 'none'" in policy


def test_an_embedder_can_ask_whether_vela_is_still_serving_this_chart(served):
    _store, client, token, chart, _other, _did = served
    alive = client.get(f"/v/{token}/c/{chart['chart_id']}/alive")
    assert alive.status_code == 404 or alive.json()["vela"] is True
    assert alive.headers["Access-Control-Allow-Origin"] == "*"
    assert alive.json() == {"vela": True, "chart": chart["chart_id"],
                            "revision": alive.json()["revision"]}
    # No chart data crosses the origin: a revision and a yes, nothing drawn.
    assert "series" not in alive.text and "Aswan" not in alive.text
    assert client.get(f"/v/{token}/c/gone/alive").status_code == 404


def test_the_whole_dashboard_is_still_served_and_still_streams(served):
    _store, client, token, chart, other, _did = served
    assert client.get(f"/v/{token}").status_code == 200
    with client.stream("GET", f"/v/{token}/events") as answer:
        for line in answer.iter_lines():
            if line.startswith("data: "):
                state = json.loads(line[6:])
                break
    assert {c["id"] for c in state["charts"]} == {chart["chart_id"], other["chart_id"]}
