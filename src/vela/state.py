from __future__ import annotations

import copy
import secrets
from threading import RLock

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .chart_data import ChartData, ChartKind, load_chart_data, validate_chart

MAX_DASHBOARDS = 32
MAX_CHARTS = 12
MAX_POINTS = 500
MAX_SERIES = 12
MAX_TEXT = 120

class Series(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=MAX_TEXT)
    values: list[FiniteFloat | None] = Field(max_length=MAX_POINTS)


class Store:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self._dashboards: dict[str, dict] = {}
        self._tokens: dict[str, str] = {}
        self._lock = RLock()

    @staticmethod
    def _text(value: str, field: str, allow_empty: bool = False) -> str:
        if not isinstance(value, str) or len(value) > MAX_TEXT or (not allow_empty and not value.strip()):
            raise ValueError(f"{field} must be a string of {'0' if allow_empty else '1'}–{MAX_TEXT} characters")
        return value

    @classmethod
    def _data(cls, labels: list[str], series: list[Series]) -> tuple[list[str], list[dict]]:
        if len(labels) > MAX_POINTS or len(series) > MAX_SERIES:
            raise ValueError(f"At most {MAX_POINTS} labels and {MAX_SERIES} series per chart")
        for label in labels:
            cls._text(label, "label", allow_empty=True)
        if len({s.name for s in series}) != len(series):
            raise ValueError("Series names must be unique")
        for s in series:
            if len(s.values) != len(labels):
                raise ValueError("Each series must have one value (or null) per label")
            # Bound scale to avoid overflowing browser coordinate arithmetic.
            if any(v is not None and abs(v) > 1e100 for v in s.values):
                raise ValueError("Chart values must have magnitude at most 1e100")
        return list(labels), [s.model_dump() for s in series]

    def _dashboard(self, dashboard_id: str) -> dict:
        dashboard = self._dashboards.get(dashboard_id)
        if dashboard is None:
            raise ValueError("Unknown dashboard")
        return dashboard

    @staticmethod
    def _chart(dashboard: dict, chart_id: str) -> dict:
        for chart in dashboard["charts"]:
            if chart["id"] == chart_id:
                return chart
        raise ValueError("Unknown chart in this dashboard")

    def create_dashboard(self, title: str) -> dict:
        title = self._text(title, "title")
        with self._lock:
            if len(self._dashboards) >= MAX_DASHBOARDS:
                raise ValueError("Dashboard limit reached; restart the Vela process")
            dashboard_id = secrets.token_urlsafe(18)
            token = secrets.token_urlsafe(32)
            self._dashboards[dashboard_id] = {"title": title, "revision": 0, "charts": []}
            self._tokens[token] = dashboard_id
            return {"dashboard_id": dashboard_id, "url": f"{self.base_url}/v/{token}", "revision": 0}

    def create_chart(self, dashboard_id: str, title: str, kind: ChartKind = "bar",
                     unit: str = "", labels: list[str] | None = None,
                     series: list[Series] | None = None, data: ChartData | None = None) -> dict:
        title = self._text(title, "title")
        unit = self._text(unit, "unit", allow_empty=True)
        labels, series_data = self._data(labels or [], series or [])
        chart_data = validate_chart(kind, labels, series_data, data)
        with self._lock:
            dashboard = self._dashboard(dashboard_id)
            if len(dashboard["charts"]) >= MAX_CHARTS:
                raise ValueError("Chart limit reached")
            chart_id = secrets.token_urlsafe(18)
            dashboard["charts"].append({"id": chart_id, "title": title, "kind": kind,
                                         "unit": unit, "labels": labels, "series": series_data, "data": chart_data})
            dashboard["revision"] += 1
            return {"chart_id": chart_id, "revision": dashboard["revision"]}

    def update_chart(self, dashboard_id: str, chart_id: str, labels: list[str] | None = None,
                     series: list[Series] | None = None, data: ChartData | None = None) -> dict:
        with self._lock:
            dashboard = self._dashboard(dashboard_id)
            chart = self._chart(dashboard, chart_id)
            if labels is None:
                labels = chart["labels"]
            if series is None:
                series = [Series.model_validate(s) for s in chart["series"]]
            if data is None and chart["data"] is not None:
                data = load_chart_data(chart["kind"], chart["data"])
            labels, series_data = self._data(labels, series)
            chart_data = validate_chart(chart["kind"], labels, series_data, data)
            chart.update(labels=labels, series=series_data, data=chart_data)
            dashboard["revision"] += 1
            return {"chart_id": chart_id, "revision": dashboard["revision"]}

    def add_series(self, dashboard_id: str, chart_id: str, name: str,
                   values: list[float | None]) -> dict:
        with self._lock:
            dashboard = self._dashboard(dashboard_id)
            chart = self._chart(dashboard, chart_id)
            if chart["kind"] not in ("bar", "line", "stacked_bar"):
                raise ValueError("add_series only supports bar, line and stacked bar charts")
            series = [Series.model_validate(s) for s in chart["series"]] + [Series(name=name, values=values)]
            _, data = self._data(chart["labels"], series)
            validate_chart(chart["kind"], chart["labels"], data, None)
            chart["series"] = data
            dashboard["revision"] += 1
            return {"chart_id": chart_id, "revision": dashboard["revision"]}

    def dashboard_state(self, dashboard_id: str) -> dict:
        """The agent side reads by id; viewers read by token through snapshot()."""
        with self._lock:
            return copy.deepcopy(self._dashboard(dashboard_id))

    def snapshot(self, token: str) -> dict | None:
        with self._lock:
            dashboard_id = self._tokens.get(token)
            return copy.deepcopy(self._dashboards[dashboard_id]) if dashboard_id is not None else None
