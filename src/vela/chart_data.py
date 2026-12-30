"""Bounded inputs for Vela's categorical and numeric charts."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

ChartKind = Literal["bar", "line", "donut", "scatter", "histogram", "heatmap", "stacked_bar",
                    "waterfall", "surface"]
MAX_MAGNITUDE = 1e100
MAX_SCATTER_POINTS = 500
MAX_OBSERVATIONS = 5000
MAX_GRID = 24
MAX_CATEGORIES = 60
Number = Annotated[FiniteFloat, Field(ge=-MAX_MAGNITUDE, le=MAX_MAGNITUDE)]
Text = Annotated[str, Field(max_length=120)]
Label = Annotated[str, Field(min_length=1, max_length=120)]
MatrixRow = Annotated[list[Number | None], Field(max_length=MAX_GRID)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DonutData(Input):
    total: FiniteFloat | None = Field(default=None, gt=0, le=MAX_MAGNITUDE)


class ScatterPoint(Input):
    x: Number
    y: Number
    label: Text = ""


class ScatterData(Input):
    points: list[ScatterPoint] = Field(max_length=MAX_SCATTER_POINTS)
    x_label: Text = ""
    y_label: Text = ""


class HistogramData(Input):
    observations: list[Number] = Field(max_length=MAX_OBSERVATIONS)
    bins: int = Field(default=10, ge=1, le=60, strict=True)
    domain: tuple[Number, Number] | None = None

    @model_validator(mode="after")
    def validate_domain(self):
        if self.domain is not None:
            low, high = self.domain
            if low >= high or any(not low <= v <= high for v in self.observations):
                raise ValueError("Histogram domain must increase and include every observation")
        return self


class HeatmapData(Input):
    x_labels: list[Label] = Field(max_length=MAX_GRID)
    y_labels: list[Label] = Field(max_length=MAX_GRID)
    values: list[MatrixRow] = Field(max_length=MAX_GRID)

    @model_validator(mode="after")
    def validate_matrix(self):
        if len(self.values) != len(self.y_labels) or any(len(row) != len(self.x_labels) for row in self.values):
            raise ValueError("Heatmap requires one row per y label and one cell per x label")
        _unique_labels(self.x_labels, "Heatmap columns", MAX_GRID)
        _unique_labels(self.y_labels, "Heatmap rows", MAX_GRID)
        return self


class SurfaceData(Input):
    """A function of two numbers, drawn as a surface.

    A heatmap already shows a grid of values, and for reading ONE cell it is
    better -- a reader can point at a row and a column. A surface answers the
    other question: what is the SHAPE. A valley with a flat floor and a cliff
    on one side is a sentence about how an answer responds to two knobs, and no
    grid of squares says it.

    `z[j][i]` is the value at `x[i]`, `y[j]`, same row-major order as the
    heatmap so one caller can draw both from the same matrix. A missing cell is
    `null`, never zero: a hole in the surface is honest, a floor at zero is a
    claim nobody made.
    """

    x: list[Number] = Field(max_length=MAX_GRID)
    y: list[Number] = Field(max_length=MAX_GRID)
    z: list[MatrixRow] = Field(max_length=MAX_GRID)
    x_label: Text = ""
    y_label: Text = ""
    z_label: Text = ""

    @model_validator(mode="after")
    def validate_grid(self):
        if len(self.x) < 2 or len(self.y) < 2:
            raise ValueError("A surface needs at least two values on each axis")
        if len(self.z) != len(self.y) or any(len(row) != len(self.x) for row in self.z):
            raise ValueError("A surface needs one z row per y and one z cell per x")
        if sorted(self.x) != self.x or sorted(self.y) != self.y:
            raise ValueError("A surface's x and y must increase")
        return self


class WaterfallData(Input):
    total_indices: list[Annotated[int, Field(ge=0, strict=True)]] = Field(default_factory=list, max_length=MAX_CATEGORIES)


ChartData = (DonutData | ScatterData | HistogramData | HeatmapData | WaterfallData
             | SurfaceData)
DATA_TYPE = {
    "donut": DonutData, "scatter": ScatterData, "histogram": HistogramData,
    "heatmap": HeatmapData, "waterfall": WaterfallData, "surface": SurfaceData,
}
CATEGORICAL = {"bar", "line", "donut", "stacked_bar", "waterfall"}
ALLOWED_KINDS = CATEGORICAL | DATA_TYPE.keys()


def _unique_labels(labels: list[str], what: str, limit: int) -> None:
    if len(labels) > limit or len(set(labels)) != len(labels) or any(not label.strip() for label in labels):
        raise ValueError(f"{what} accept up to {limit} unique, nonempty labels")


def load_chart_data(kind: ChartKind, data: dict) -> ChartData:
    return DATA_TYPE[kind].model_validate(data)


def validate_chart(kind: ChartKind, labels: list[str], series: list[dict], data: ChartData | None) -> dict | None:
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"Unsupported chart kind: {kind}")
    if data is not None and not isinstance(data, DATA_TYPE.get(kind, ())):
        raise ValueError(f"Invalid data for {kind}")
    if kind not in CATEGORICAL and (labels or series):
        raise ValueError(f"{kind} uses typed data instead of labels and series")
    if kind in ("stacked_bar", "waterfall"):
        _unique_labels(labels, kind, MAX_CATEGORIES)
    if kind in ("donut", "waterfall") and len(series) > 1:
        raise ValueError(f"{kind} uses one series")
    values = [v for s in series for v in s["values"] if v is not None]
    if kind == "donut":
        _unique_labels(labels, "Donut segments", 12)
        if any(v < 0 for v in values):
            raise ValueError("A donut uses nonnegative values")
        if isinstance(data, DonutData) and data.total is not None:
            if sum(values) > data.total + abs(data.total) * 1e-12:
                raise ValueError("Donut segments exceed the specified total")
    if kind == "waterfall" and isinstance(data, WaterfallData):
        indices = data.total_indices
        if len(set(indices)) != len(indices) or any(i >= len(labels) for i in indices):
            raise ValueError("Waterfall total indices must be unique, zero-based label indices")
    return data.model_dump() if data is not None else None
