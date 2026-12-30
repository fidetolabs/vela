from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from .chart_data import ChartData, ChartKind
from .render import dashboard_svg
from .state import Series, Store


class DashboardResult(BaseModel):
    dashboard_id: str
    url: str
    revision: int


class ChartResult(BaseModel):
    chart_id: str
    revision: int
    #: Vela's own handle for this one chart, embeddable on its own:
    #: ``vela://host:port/v/<token>/c/<chart>``. A screen that wants to show a
    #: finished chart frames this rather than redrawing the numbers.
    embed_url: str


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
    def create_chart(dashboard_id: str, title: str, kind: ChartKind = "bar",
                     unit: str = "", labels: list[str] | None = None,
                     series: list[Series] | None = None, data: ChartData | None = None) -> ChartResult:
        """Create a live chart. Use labels and series for bar, line, stacked_bar, waterfall or donut. Scatter uses data.points; histogram uses data.observations and data.bins; heatmap uses data.x_labels, data.y_labels and data.values; surface uses data.x, data.y and data.z (one row per y) for a function of two numbers drawn as a shaded surface. A donut can set data.total; a waterfall can set data.total_indices."""
        return ChartResult(**store.create_chart(dashboard_id, title, kind, unit, labels, series, data))

    @mcp.tool()
    def update_chart(dashboard_id: str, chart_id: str, labels: list[str] | None = None,
                     series: list[Series] | None = None, data: ChartData | None = None) -> ChartResult:
        """Update chart data atomically; omitted fields keep their old values. Use null for missing points."""
        return ChartResult(**store.update_chart(dashboard_id, chart_id, labels, series, data))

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
