from fastapi.testclient import TestClient

from vela.state import Store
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
