from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from importlib.resources import files

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .chart_plots import plot_spec
from .render import dashboard_svg
from .state import Store

DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1")

#: Who may put a Vela chart in a frame. The dashboard page itself is framed by
#: nobody -- a whole dashboard carries its own chrome and is meant to be opened,
#: not borrowed. **One chart is a different thing**: it is drawn to be placed
#: inside another local screen, so the embed route names the origins allowed to
#: hold it, and they are this machine's own by default.
EMBED_FRAME_ANCESTORS = ("'self'", "http://127.0.0.1:*", "http://localhost:*")

#: Where an embed lives, which is also how a response is recognised as one.
EMBED_PREFIX = "/c/"


def content_security_policy(frame_ancestors: str) -> str:
    """Vela's one policy, with the only clause an embed changes."""
    return (
        "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        f"base-uri 'none'; frame-ancestors {frame_ancestors}; object-src 'none'"
    )


def create_app(store: Store, allowed_hosts: Sequence[str] = DEFAULT_ALLOWED_HOSTS,
               embed_frame_ancestors: Sequence[str] = EMBED_FRAME_ANCESTORS) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # Host guard, not an access control: it blocks DNS rebinding, so it must list every
    # address Vela is reachable at. A port-less entry here also matches "host:port".
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))
    embed_policy = content_security_policy(" ".join(embed_frame_ancestors))
    closed_policy = content_security_policy("'none'")

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            embed_policy if EMBED_PREFIX in request.url.path else closed_policy
        )
        return response

    def _events(request: Request, read) -> StreamingResponse:
        """One SSE stream over whatever `read()` answers, revision by revision.

        The same loop serves a dashboard and a single chart; only the read
        differs, so an embedded chart animates exactly as it does at home.
        """

        async def stream():
            revision = -1
            idle = 0
            while not await request.is_disconnected():
                state = read()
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

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no"})

    @app.get("/v/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        if store.snapshot(token) is None:
            raise HTTPException(404)
        return files("vela").joinpath("static/index.html").read_text(encoding="utf-8")

    @app.get("/v/{token}/events")
    async def events(token: str, request: Request):
        if store.snapshot(token) is None:
            raise HTTPException(404)
        return _events(request, lambda: store.snapshot(token))

    # ---------------------------------------------------------------- embeds
    #
    # ONE chart, addressable on its own, with no dashboard chrome and no size
    # of its own: the page fills whatever box the embedder gives it. Vela still
    # draws it -- same geometry, same colours, same animation -- it just does
    # not decide where it hangs.

    @app.get("/v/{token}/c/{chart_id}", response_class=HTMLResponse)
    def embed(token: str, chart_id: str):
        if store.chart_snapshot(token, chart_id) is None:
            raise HTTPException(404)
        return files("vela").joinpath("static/embed.html").read_text(encoding="utf-8")

    @app.get("/v/{token}/c/{chart_id}/events")
    async def chart_events(token: str, chart_id: str, request: Request):
        if store.chart_snapshot(token, chart_id) is None:
            raise HTTPException(404)
        return _events(request, lambda: store.chart_snapshot(token, chart_id))

    @app.get("/v/{token}/c/{chart_id}/alive")
    def alive(token: str, chart_id: str):
        """Is Vela still serving this chart? Readable from another origin.

        **So an embedder can say *Vela is not running* instead of showing a
        dead frame.** A frame cannot be asked across origins whether it loaded,
        and guessing is worse than asking. The answer carries no chart data --
        a revision number and a yes -- so the one thing this opens up is the
        fact that something is listening, which a refused connection already
        tells anybody who tries.
        """
        state = store.chart_snapshot(token, chart_id)
        if state is None:
            raise HTTPException(404)
        return JSONResponse(
            {"vela": True, "chart": chart_id, "revision": state["revision"]},
            headers={"Access-Control-Allow-Origin": "*"},
        )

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
