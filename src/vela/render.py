"""Draw a dashboard as a standalone SVG, from the same state the browser animates.

No browser and no dependencies: the geometry here mirrors static/app.js, so an exported
image looks like the live page. Keep the two in step when either changes.
"""
from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

COLORS = ("#a2e65d", "#6fb4e8", "#edb36a", "#c7a0ef", "#55d5c2", "#f18d8e",
          "#f0da76", "#81adb4", "#99a0ed", "#d5a991", "#9bd3ef", "#cfda98")
FONT = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif"
BACKGROUND, CARD, BORDER = "#0d1111", "#151d18", "#2b3730"
TEXT, MUTED, ACCENT = "#e8ebea", "#a0ada5", "#a2e65d"
GRID, ZERO, AXIS = "#3a493e", "#a0ada5", "#a7b3aa"

PLOT_W, PLOT_H = 640, 340
LEFT, RIGHT, TOP, BOTTOM = 60, 22, 34, 65
PAD = 24                      # page padding and card inner padding
CARD_W = PLOT_W + 2 * PAD     # 688
HEAD_H = 62                   # chart title + unit
LEGEND_H = 30
CARD_H = HEAD_H + PLOT_H + LEGEND_H


def fmt(value: float) -> str:
    """Mirror the browser's number formatting closely enough to be unsurprising."""
    if value == 0:
        return "0"
    size = abs(value)
    if size >= 1e12 or size < 1e-3:
        return f"{value:.2e}"
    for limit, suffix in ((1e9, "B"), (1e6, "M")):
        if size >= limit:
            return f"{value / limit:,.1f}".removesuffix(".0") + suffix
    text = f"{value:,.3f}" if size < 1 else f"{value:,.1f}"
    return text.removesuffix(".0") if size >= 1 else text.rstrip("0").rstrip(".")


def short(text: str, limit: int = 17) -> str:
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _tag(name: str, text: str | None = None, **attrs) -> str:
    parts = []
    for key, value in attrs.items():
        if value is None:
            continue
        number = isinstance(value, float)
        parts.append(f"{key.replace('_', '-')}={quoteattr(f'{value:.2f}' if number else str(value))}")
    head = " ".join([name, *parts])
    return f"<{head}>{escape(text)}</{name}>" if text is not None else f"<{head}/>"


def _plot(chart: dict) -> list[str]:
    """The bars or lines, in a 640x340 coordinate box."""
    values = [v for series in chart["series"] for v in series["values"] if v is not None]
    if not values or not chart["labels"]:
        return [_tag("text", "Waiting for data", x=PLOT_W / 2, y=PLOT_H / 2, fill=MUTED,
                     font_size=14, text_anchor="middle", font_family=FONT)]

    low, high = min(0, *values), max(0, *values)
    if low == high:
        low, high = low - 1, high + 1
    inner_w, inner_h = PLOT_W - LEFT - RIGHT, PLOT_H - TOP - BOTTOM

    def y_of(value: float) -> float:
        return TOP + (high - value) / (high - low) * inner_h

    out: list[str] = []
    for step in range(5):
        value = low + (high - low) * step / 4
        y = y_of(value)
        out.append(_tag("line", x1=LEFT, x2=PLOT_W - RIGHT, y1=y, y2=y, stroke=GRID,
                        stroke_width=1, stroke_dasharray="3 3"))
        out.append(_tag("text", fmt(value), x=LEFT - 9, y=y + 4, fill=AXIS, font_size=12,
                        text_anchor="end", font_family=FONT))
    zero = y_of(0)
    out.append(_tag("line", x1=LEFT, x2=PLOT_W - RIGHT, y1=zero, y2=zero, stroke=ZERO, stroke_width=1))

    groups = len(chart["labels"])
    group_w = inner_w / groups

    def x_of(index: int) -> float:
        return LEFT + group_w * (index + 0.5)

    every = max(1, -(-groups // 8))
    width_limit = 8 if groups > 4 else 17
    for index, label in enumerate(chart["labels"]):
        if index % every == 0 or index == groups - 1:
            out.append(_tag("text", short(label, width_limit), x=x_of(index), y=PLOT_H - BOTTOM + 24,
                            fill=AXIS, font_size=12, text_anchor="middle", font_family=FONT))

    count = len(chart["series"])
    for position, series in enumerate(chart["series"]):
        color = COLORS[position % len(COLORS)]
        if chart["kind"] == "bar":
            width = max(0.7, min(64.0, group_w * 0.72 / max(1, count)))
            for index, value in enumerate(series["values"]):
                if value is None:
                    continue
                x = x_of(index) + (position - (count - 1) / 2) * width - width * 0.45
                y = min(zero, y_of(value))
                height = max(0.7, abs(y_of(value) - zero))
                out.append(_tag("rect", x=x, y=y, width=width * 0.88, height=height, rx=2, fill=color))
                if groups * count <= 12:
                    label_y = y - 8 if value >= 0 else y + height + 16
                    out.append(_tag("text", fmt(value), x=x + width * 0.44, y=label_y, fill=TEXT,
                                    font_size=13, font_weight=600, text_anchor="middle", font_family=FONT))
        else:
            path, joined = "", False
            for index, value in enumerate(series["values"]):
                if value is None:
                    joined = False
                    continue
                path += f"{' L' if joined else ' M'}{x_of(index):.2f} {y_of(value):.2f}"
                joined = True
            if path:
                out.append(_tag("path", d=path.strip(), fill="none", stroke=color, stroke_width=2.8,
                                stroke_linecap="round", stroke_linejoin="round"))
            if groups <= 40:
                for index, value in enumerate(series["values"]):
                    if value is not None:
                        out.append(_tag("circle", cx=x_of(index), cy=y_of(value), r=3.5, fill=color))
    return out


def _card(chart: dict, y_offset: float) -> list[str]:
    out = [f'<g transform="translate({PAD:.2f} {y_offset:.2f})">',
           _tag("rect", x=0, y=0, width=CARD_W, height=CARD_H, rx=12, fill=CARD,
                stroke=BORDER, stroke_width=1),
           _tag("text", chart["title"], x=PAD, y=30, fill=TEXT, font_size=17,
                font_weight=600, font_family=FONT)]
    if chart["unit"]:
        out.append(_tag("text", chart["unit"], x=PAD, y=50, fill=MUTED, font_size=12, font_family=FONT))
    out.append(f'<g transform="translate({PAD:.2f} {HEAD_H:.2f})">')
    # Import here because the shared plot module also uses this file's SVG style.
    from .chart_plots import plot_spec

    spec = plot_spec(chart)
    if spec is None:
        out.extend(_plot(chart))
    else:
        out.append(_tag("desc", spec["description"]))
        for mark in spec["marks"]:
            xml = _tag(mark["tag"], mark.get("text"), **mark["attrs"])
            if "title" in mark and xml.endswith("/>"):
                xml = xml[:-2] + ">" + _tag("title", mark["title"]) + f"</{mark['tag']}>"
            out.append(xml)
    out.append("</g>")

    legend_y = HEAD_H + PLOT_H + 8
    x = PAD
    for position, series in enumerate(chart["series"] if spec is None or spec["legend"] else []):
        name = short(series["name"], 24)
        out.append(_tag("rect", x=x, y=legend_y, width=9, height=9, rx=2,
                        fill=COLORS[position % len(COLORS)]))
        out.append(_tag("text", name, x=x + 14, y=legend_y + 9, fill="#d3dfd6", font_size=12,
                        font_family=FONT))
        x += 14 + len(name) * 6.6 + 18
    out.append("</g>")
    return out


def dashboard_svg(state: dict, chart_id: str | None = None) -> str:
    """Render a whole dashboard, or one of its charts, as a standalone SVG document."""
    charts = state["charts"]
    if chart_id is not None:
        charts = [chart for chart in charts if chart["id"] == chart_id]
        if not charts:
            raise ValueError("Unknown chart in this dashboard")

    header = 92
    height = header + max(1, len(charts)) * (CARD_H + 18) + PAD - 18
    width = CARD_W + 2 * PAD
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:.0f}" '
           f'viewBox="0 0 {width} {height:.0f}" role="img" '
           f'aria-label={quoteattr(state["title"] + " dashboard")}>',
           _tag("rect", x=0, y=0, width=width, height=height, fill=BACKGROUND),
           _tag("text", "VELA", x=PAD, y=36, fill=ACCENT, font_size=11, letter_spacing="1.1",
                font_family="ui-monospace,SFMono-Regular,monospace"),
           _tag("text", short(state["title"], 54), x=PAD, y=68, fill=TEXT, font_size=26,
                font_weight=700, font_family=FONT),
           _tag("text", f"Revision {state['revision']}", x=width - PAD, y=36, fill=MUTED,
                font_size=12, text_anchor="end",
                font_family="ui-monospace,SFMono-Regular,monospace")]
    if not charts:
        out.append(_tag("text", "No charts yet", x=width / 2, y=header + 40, fill=MUTED,
                        font_size=14, text_anchor="middle", font_family=FONT))
    for index, chart in enumerate(charts):
        out.extend(_card(chart, header + index * (CARD_H + 18)))
    out.append("</svg>")
    return "\n".join(out)
