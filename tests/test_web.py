from fastapi.testclient import TestClient

from vela.state import Series, Store
from vela.web import create_app

def test_viewer_read_only_and_private():
    store=Store("http://127.0.0.1")
    result=store.create_dashboard("Personal")
    path="/v/"+result["url"].rsplit("/",1)[1]
    with TestClient(create_app(store),base_url="http://127.0.0.1") as client:
        response=client.get(path)
        assert response.status_code==200
        assert "Vela" in response.text
        assert response.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert client.get("/v/wrong").status_code==404
        assert client.get("/v/wrong/events").status_code==404
        assert client.post(path,json={"title":"change"}).status_code==405
        assert client.get(path,headers={"Host":"untrusted.example"}).status_code==400
        assert client.get("/static/app.js").status_code==200


def test_an_extra_allowed_host_is_served_and_others_are_not():
    store=Store("http://100.79.158.104:8765")
    result=store.create_dashboard("Shared")
    path="/v/"+result["url"].rsplit("/",1)[1]
    app=create_app(store,allowed_hosts=["localhost","127.0.0.1","100.79.158.104"])
    with TestClient(app,base_url="http://100.79.158.104:8765") as client:
        assert client.get(path).status_code==200
        assert client.get(path,headers={"Host":"127.0.0.1:8765"}).status_code==200
        assert client.get(path,headers={"Host":"100.79.158.105:8765"}).status_code==400
        assert client.get(path+"/events",headers={"Host":"100.79.158.105:8765"}).status_code==400


def test_image_route_serves_svg_for_a_valid_token_only():
    store=Store("http://127.0.0.1")
    result=store.create_dashboard("Snapshot")
    chart=store.create_chart(result["dashboard_id"],"Values",labels=["a"],series=[Series(name="one",values=[2])])
    path="/v/"+result["url"].rsplit("/",1)[1]
    with TestClient(create_app(store),base_url="http://127.0.0.1") as client:
        response=client.get(path+"/image.svg")
        assert response.status_code==200
        assert response.headers["content-type"].startswith("image/svg+xml")
        assert response.text.startswith("<svg")
        assert client.get(path+"/image.svg",params={"chart":chart["chart_id"]}).status_code==200
        assert client.get(path+"/image.svg",params={"chart":"nope"}).status_code==404
        assert client.get("/v/wrong/image.svg").status_code==404
