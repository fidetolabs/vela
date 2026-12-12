"""Bounded chart inputs. Categorical charts retain Vela's labels/series interface."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

ChartKind = Literal["bar", "line", "donut"]
CATEGORICAL = {"bar", "line", "donut"}
MAX_MAGNITUDE = 1e100


class DonutData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total: FiniteFloat | None = Field(default=None, gt=0, le=MAX_MAGNITUDE)


ChartData = DonutData


def validate_chart(kind: ChartKind, labels: list[str], series: list[dict], data: ChartData | None) -> dict | None:
    if kind not in CATEGORICAL:
        raise ValueError(f"Unsupported chart kind: {kind}")
    if kind in ("bar", "line"):
        if data is not None:
            raise ValueError(f"{kind} uses labels and series, not data")
        return None
    if len(labels) > 12 or len(set(labels)) != len(labels) or any(not label.strip() for label in labels):
        raise ValueError("A donut accepts up to 12 unique, nonempty labels")
    if len(series) > 1:
        raise ValueError("A donut uses one series of nonnegative values")
    values = [v for s in series for v in s["values"] if v is not None]
    if any(v < 0 for v in values):
        raise ValueError("A donut uses nonnegative values")
    if data is not None and data.total is not None:
        total = data.total
        if sum(values) > total + abs(total) * 1e-12:
            raise ValueError("Donut segments exceed the specified total")
    return data.model_dump() if data is not None else None
