"""SVG chart marks shared by the browser and standalone image export."""
from __future__ import annotations

from math import cos, pi, sin

from .render import ACCENT, AXIS, BORDER, COLORS, FONT, MUTED, TEXT, fmt, short


def mark(tag: str, text: str | None = None, *, title: str | None = None,
         animation: str | None = None, key: str | None = None, **attrs) -> dict:
    out = {"tag": tag, "attrs": {k.replace("_", "-"): v for k, v in attrs.items()}}
    if text is not None:
        out["text"] = text
    if title is not None:
        out["title"] = title
    if animation is not None:
        out["animation"] = animation
    if key is not None:
        out["key"] = key
    return out


def text_mark(value: str, x: float, y: float, *, fill: str = TEXT, size: int = 12,
              anchor: str = "start", weight: int = 400) -> dict:
    return mark("text", value, x=x, y=y, fill=fill, font_size=size, text_anchor=anchor,
                font_weight=weight, font_family=FONT)


def _donut_path(cx: float, cy: float, r: float, start: float, sweep: float) -> str:
    """Draw arcs in SVG clockwise, starting at 12 o'clock."""
    def point(angle: float) -> str:
        return f"{cx + r * cos(angle):.4f} {cy + r * sin(angle):.4f}"
    if sweep > pi * 1.99:
        mid = start + sweep / 2
        return f"M {point(start)} A {r} {r} 0 0 1 {point(mid)} A {r} {r} 0 0 1 {point(start + sweep)}"
    return f"M {point(start)} A {r} {r} 0 {int(sweep > pi)} 1 {point(start + sweep)}"


def _donut(chart: dict) -> tuple[list[dict], str]:
    labels = chart["labels"]
    values = chart["series"][0]["values"] if chart["series"] else [None] * len(labels)
    observed = sum(v for v in values if v is not None)
    given = (chart.get("data") or {}).get("total")
    denominator = given if given is not None else observed
    pending = any(v is None for v in values) or not labels
    cx, cy, radius, width = 210, 162, 112, 34
    out = [mark("circle", cx=cx, cy=cy, r=radius, fill="none", stroke=BORDER, stroke_width=width)]
    start = -pi / 2
    if denominator > 0:
        for index, value in enumerate(values):
            if value is None or value <= 0:
                continue
            sweep = min(2 * pi, 2 * pi * (value / denominator))
            # The small visual gap emphasizes the boundary without changing the stated share.
            gap = min(0.025, sweep * 0.1) if sweep < 2 * pi * 0.999 else 0.0
            out.append(mark("path", d=_donut_path(cx, cy, radius, start + gap / 2, sweep - gap),
                            fill="none", stroke=COLORS[index], stroke_width=width,
                            title=f"{labels[index]}: {fmt(value)} {chart['unit']}".rstrip(),
                            animation="draw", key=f"slice:{index}", data_value=value))
            start += sweep
    center = fmt(denominator) if given is not None or any(v is not None for v in values) else "—"
    out.append(text_mark(center, cx, cy + 3, size=19, anchor="middle", weight=600))
    out.append(text_mark("Reported" if given is None and pending else "Total",
                         cx, cy + 23, fill=MUTED, anchor="middle"))
    row_y = cy - (len(labels) - 1) * 8
    description = []
    if not labels:
        out.append(text_mark("Waiting for data", 380, cy, fill=MUTED))
    for i, (label, value) in enumerate(zip(labels, values)):
        out.append(mark("circle", cx=379, cy=row_y - 4, r=4, fill=COLORS[i]))
        out.append(text_mark(short(label, 25), 391, row_y, fill=AXIS))
        label_value = "—" if value is None else fmt(value)
        out.append(text_mark(label_value, 592, row_y, anchor="end", weight=600))
        description.append(f"{label}: {label_value}")
        row_y += 16
    if given is not None and observed < given - abs(given) * 1e-12:
        out.append(text_mark("Remaining share not shown", 391, row_y + 9, fill=MUTED))
    return out, f"Donut chart. {', '.join(description)}. Total: {center}."


def plot_spec(chart: dict) -> dict | None:
    if chart["kind"] == "donut":
        marks, description = _donut(chart)
        return {"marks": marks, "description": description, "legend": False}
    return None
