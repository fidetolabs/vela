from __future__ import annotations

from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from .render import dashboard_svg
from .state import Series, Store


class DashboardResult(BaseModel):
    dashboard_id: str
    url: str
    revision: int


class ChartResult(BaseModel):
    chart_id: str
    revision: int


class ExportResult(BaseModel):
    path: str
    bytes: int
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

    @mcp.tool()
    def export_image(dashboard_id: str, path: str, chart_id: str | None = None) -> ExportResult:
        """Write the dashboard (or one chart) to an .svg file for sending where a browser cannot be opened."""
        target = Path(path).expanduser()
        if target.suffix.lower() != ".svg":
            raise ValueError("path must end in .svg")
        if not target.parent.is_dir():
            raise ValueError(f"No such directory: {target.parent}")
        state = store.dashboard_state(dashboard_id)
        drawing = dashboard_svg(state, chart_id)
        written = target.write_text(drawing, encoding="utf-8")
        return ExportResult(path=str(target), bytes=written, revision=state["revision"])

    return mcp
