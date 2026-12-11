from __future__ import annotations

from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from .state import Series, Store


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
