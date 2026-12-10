import pytest
from pydantic import ValidationError

from vela.state import Store, Series


def test_updates_are_atomic_and_scoped():
    store = Store("http://127.0.0.1:8765")
    a = store.create_dashboard("A")
    b = store.create_dashboard("B")
    token = a["url"].rsplit("/", 1)[1]
    chart = store.create_chart(a["dashboard_id"], "Values", labels=["x","y"], series=[Series(name="one",values=[None,2])])
    with pytest.raises(ValueError):
        store.update_chart(b["dashboard_id"], chart["chart_id"], ["x"], [Series(name="bad", values=[1])])
    with pytest.raises(ValueError):
        store.update_chart(a["dashboard_id"], chart["chart_id"], ["x","y"], [Series(name="bad", values=[1])])
    before = store.snapshot(token)
    assert before["revision"] == 1
    store.update_chart(a["dashboard_id"], chart["chart_id"], ["x","y"], [Series(name="one",values=[3,2])])
    store.add_series(a["dashboard_id"],chart["chart_id"],"two",[4,None])
    after = store.snapshot(token)
    assert after["revision"] == 3
    assert after["charts"][0]["series"] == [{"name":"one","values":[3,2]},{"name":"two","values":[4,None]}]
    assert before["charts"][0]["series"][0]["values"] == [None,2]
    assert store.snapshot(b["url"].rsplit("/",1)[1])["charts"] == []
    assert store.snapshot("invalid") is None

@pytest.mark.parametrize("value",[float("nan"),float("inf"),-float("inf")])
def test_nonfinite_values_refused(value):
    with pytest.raises(ValidationError):
        Series(name="bad",values=[value])

def test_duplicate_series_refused():
    store = Store("http://127.0.0.1:8765")
    dashboard = store.create_dashboard("test")
    with pytest.raises(ValueError):
        store.create_chart(dashboard["dashboard_id"],"Chart",labels=["x"],series=[Series(name="same",values=[1]),Series(name="same",values=[2])])


def test_duplicate_add_is_atomic():
    store=Store("http://127.0.0.1:8765")
    d=store.create_dashboard("test")
    c=store.create_chart(d["dashboard_id"],"Line","line", labels=["x"],series=[Series(name="same",values=[1])])
    with pytest.raises(ValueError):
        store.add_series(d["dashboard_id"],c["chart_id"],"same",[2])
    assert store.snapshot(d["url"].rsplit("/",1)[1])["revision"]==1
