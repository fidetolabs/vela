from __future__ import annotations

import argparse
import socket
import threading
import time
from typing import Literal

import uvicorn
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from .state import Series, Store
from .web import create_app


class DashboardResult(BaseModel):
    dashboard_id: str
    url: str
    revision: int


class ChartResult(BaseModel):
    chart_id: str
    revision: int


def create_mcp(store: Store) -> FastMCP:
    mcp = FastMCP("Vela")

    @mcp.tool()
    def create_dashboard(title: str) -> DashboardResult:
        """Create a private local live dashboard. Return its dashboard ID and read-only browser URL."""
        return DashboardResult(**store.create_dashboard(title))

    @mcp.tool()
    def create_chart(dashboard_id: str, title: str, kind: Literal["bar", "line"] = "bar",
                     unit: str = "", labels: list[str] | None = None,
                     series: list[Series] | None = None) -> ChartResult:
        """Create a bar or line chart. A series has a unique name and one finite value or null per label."""
        return ChartResult(**store.create_chart(dashboard_id, title, kind, unit, labels, series))

    @mcp.tool()
    def update_chart(dashboard_id: str, chart_id: str, labels: list[str], series: list[Series]) -> ChartResult:
        """Replace chart data atomically. Use null for missing values. The open browser animates to the new data."""
        return ChartResult(**store.update_chart(dashboard_id, chart_id, labels, series))

    @mcp.tool()
    def add_series(dashboard_id: str, chart_id: str, name: str, values: list[float | None]) -> ChartResult:
        """Add a uniquely named series using the chart's current labels."""
        return ChartResult(**store.add_series(dashboard_id, chart_id, name, values))

    return mcp


def main():
    parser = argparse.ArgumentParser(description="Start Vela MCP and its local browser server.")
    parser.add_argument("--port", type=int, default=8765, help="Local browser port (0 for an available port)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be in 0–65535")

    # Bind before launching MCP so a port conflict fails clearly. Only loopback.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", args.port))
        sock.listen(128)
        port = sock.getsockname()[1]
        store = Store(f"http://127.0.0.1:{port}")
        server = uvicorn.Server(uvicorn.Config(create_app(store), log_level="warning", access_log=False))
        web_thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        web_thread.start()
        deadline = time.monotonic() + 5
        while not server.started:
            if not web_thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Vela browser server failed to start")
            time.sleep(0.01)
        try:
            create_mcp(store).run(transport="stdio")
        finally:
            server.should_exit = True
            web_thread.join(timeout=2)


if __name__ == "__main__":
    main()
