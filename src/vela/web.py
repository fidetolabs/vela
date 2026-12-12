from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from importlib.resources import files

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .chart_plots import plot_spec
from .render import dashboard_svg
from .state import Store

DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1")


def create_app(store: Store, allowed_hosts: Sequence[str] = DEFAULT_ALLOWED_HOSTS) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # Host guard, not an access control: it blocks DNS rebinding, so it must list every
    # address Vela is reachable at. A port-less entry here also matches "host:port".
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
        return response

    @app.get("/v/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        if store.snapshot(token) is None:
            raise HTTPException(404)
        return files("vela").joinpath("static/index.html").read_text(encoding="utf-8")

    @app.get("/v/{token}/events")
    async def events(token: str, request: Request):
        if store.snapshot(token) is None:
            raise HTTPException(404)

        async def stream():
            revision = -1
            idle = 0
            while not await request.is_disconnected():
                state = store.snapshot(token)
                if state is None:
                    return
                if state["revision"] != revision:
                    revision = state["revision"]
                    for chart in state["charts"]:
                        spec = plot_spec(chart)
                        if spec is not None:
                            chart["plot"] = spec
                    yield f"id: {revision}\ndata: {json.dumps(state, allow_nan=False)}\n\n"
                    idle = 0
                elif idle >= 150:
                    yield ": heartbeat\n\n"
                    idle = 0
                idle += 1
                await asyncio.sleep(0.1)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.get("/v/{token}/image.svg")
    def image(token: str, chart: str | None = None):
        state = store.snapshot(token)
        if state is None:
            raise HTTPException(404)
        try:
            drawing = dashboard_svg(state, chart)
        except ValueError:
            raise HTTPException(404) from None
        return Response(drawing, media_type="image/svg+xml")

    @app.get("/static/{asset}")
    def static(asset: str):
        types = {"app.js": "application/javascript", "style.css": "text/css"}
        if asset not in types:
            raise HTTPException(404)
        return Response(files("vela").joinpath("static", asset).read_text(encoding="utf-8"), media_type=types[asset])

    return app
