"""SVG chart marks shared by the browser and standalone image export."""
from __future__ import annotations

from bisect import bisect_right
from math import cos, pi, sin

from .render import (
    ACCENT, AXIS, BORDER, BOTTOM, COLORS, FONT, GRID, LEFT, MUTED,
    PLOT_H, PLOT_W, RIGHT, TEXT, TOP, ZERO, fmt, short,
)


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



# Supplemental modes share their geometry across live and export paths.

INNER_W, INNER_H = PLOT_W - LEFT - RIGHT, PLOT_H - TOP - BOTTOM

def _blank(description: str) -> tuple[list[dict], str]:
    return [text_mark("Waiting for data", PLOT_W / 2, PLOT_H / 2, fill=MUTED, anchor="middle", size=14)], description


def _domain(low: float, high: float) -> tuple[float, float]:
    if low == high:
        pad = abs(low) * 0.05 or 0.5
        return low - pad, high + pad
    return low, high


def _xy(x_domain: tuple[float, float], y_domain: tuple[float, float]):
    x_min, x_max = _domain(*x_domain)
    y_min, y_max = _domain(*y_domain)
    return (
        lambda value: LEFT + (value - x_min) / (x_max - x_min) * INNER_W,
        lambda value: TOP + (y_max - value) / (y_max - y_min) * INNER_H,
    )


def _y_axis(low: float, high: float, y) -> list[dict]:
    out = []
    low, high = _domain(low, high)
    for i in range(5):
        value = low + (high - low) * i / 4
        yy = y(value)
        out.append(mark("line", x1=LEFT, x2=PLOT_W - RIGHT, y1=yy, y2=yy,
                        stroke=GRID, stroke_dasharray="3 3"))
        out.append(text_mark(fmt(value), LEFT - 9, yy + 4, fill=AXIS, anchor="end"))
    if low <= 0 <= high:
        out += [mark("line", x1=LEFT, x2=PLOT_W - RIGHT, y1=y(0), y2=y(0), stroke=ZERO)]
    return out


def _x_axis(low: float, high: float, x) -> list[dict]:
    lo, hi = _domain(low, high)
    return [text_mark(fmt(v), x(v), PLOT_H - BOTTOM + 24, fill=AXIS, anchor="middle")
            for v in (lo + (hi - lo) * i / 4 for i in range(5))]


def _categories(labels: list[str], x) -> list[dict]:
    every = max(1, -(-len(labels) // 8))
    return [text_mark(short(label, 8 if len(labels) > 4 else 17), x(i), PLOT_H - BOTTOM + 26,
                      fill=AXIS, anchor="middle")
            for i, label in enumerate(labels) if i % every == 0 or i == len(labels) - 1]


def _rect(x: float, width: float, y, start: float, end: float, color: str, title: str, key: str) -> dict:
    return mark("rect", title=title, animation="grow-up" if end >= start else "grow-down", key=key,
                x=x, y=min(y(start), y(end)), width=width, height=max(0.7, abs(y(end) - y(start))),
                rx=1.5, fill=color, data_value=end - start)


def _scatter(chart: dict) -> tuple[list[dict], str]:
    data = chart.get("data") or {}
    points = data.get("points", [])
    if not points:
        return _blank("Scatter chart. Waiting for points.")
    xs, ys = [p["x"] for p in points], [p["y"] for p in points]
    xd, yd = (min(xs), max(xs)), (min(ys), max(ys))
    x, y = _xy(xd, yd)
    out = _y_axis(*yd, y) + _x_axis(*xd, x)
    out.append(mark("line", x1=LEFT, x2=LEFT, y1=TOP, y2=PLOT_H - BOTTOM, stroke=ZERO))
    x_label, y_label = data.get("x_label", "") or "X", data.get("y_label", "") or "Y"
    out.append(text_mark(short(x_label, 38), LEFT + INNER_W / 2, PLOT_H - 13, fill=MUTED, anchor="middle"))
    out.append(text_mark(short(y_label, 38), LEFT, TOP - 12, fill=MUTED))
    for i, p in enumerate(points):
        tooltip = f"{x_label}: {fmt(p['x'])}; {y_label}: {fmt(p['y'])}"
        if p.get("label"):
            tooltip = p["label"] + ": " + tooltip
        out.append(mark("circle", cx=x(p["x"]), cy=y(p["y"]), r=4.5, fill=ACCENT, fill_opacity=0.8,
                        title=tooltip, animation="fade", key=f"point:{i}"))
    return out, (f"Scatter chart with {len(points)} points. "
                 f"{x_label} ranges from {fmt(xd[0])} to {fmt(xd[1])}. "
                 f"{y_label} ranges from {fmt(yd[0])} to {fmt(yd[1])}.")


def histogram_bins(values: list[float], bins: int, domain: tuple[float, float] | None = None) -> tuple[list[float], list[int]]:
    if not values:
        return [], []
    low, high = domain or _domain(min(values), max(values))
    # A span a few ULPs wide may not admit all requested distinct edges.
    edges = sorted(set((low, high, *(low + (high - low) * i / bins for i in range(1, bins)))))
    counts = [0] * (len(edges) - 1)
    for value in values:
        counts[min(len(counts) - 1, bisect_right(edges, value) - 1)] += 1
    return edges, counts


def _histogram(chart: dict) -> tuple[list[dict], str]:
    data = chart.get("data") or {}
    observations = data.get("observations", [])
    if not observations:
        return _blank("Histogram. Waiting for observations.")
    edges, counts = histogram_bins(observations, data["bins"], data["domain"])
    y_max = max(counts)
    xd = (edges[0], edges[-1])
    x, y = _xy(xd, (0, y_max))
    out = _y_axis(0, y_max, y) + _x_axis(*xd, x)
    out.append(text_mark("Count", LEFT, TOP - 12, fill=MUTED))
    if chart["unit"]:
        out.append(text_mark(short(chart["unit"], 35), LEFT + INNER_W / 2, PLOT_H - 13,
                             fill=MUTED, anchor="middle"))
    for i, count in enumerate(counts):
        left, right = edges[i:i + 2]
        end = "]" if i == len(counts) - 1 else ")"
        if count:
            width = max(0.4, x(right) - x(left) - 0.8)
            out.append(_rect(x(left) + 0.4, width, y, 0, count, ACCENT,
                             f"[{fmt(left)}, {fmt(right)}{end}: {count} observations", f"bin:{i}"))
    return out, f"Histogram of {len(observations)} observations across {len(counts)} bins. Bin counts: {', '.join(map(str, counts))}."


def _heat_color(amount: float) -> str:
    low, high = (36, 68, 49), (162, 230, 93)
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in zip(low, high))


def _heatmap(chart: dict) -> tuple[list[dict], str]:
    data = chart.get("data") or {}
    xs, ys, matrix = data.get("x_labels", []), data.get("y_labels", []), data.get("values", [])
    if not xs or not ys:
        return _blank("Heatmap. Waiting for a labeled matrix.")
    numeric = [v for row in matrix for v in row if v is not None]
    low, high = (min(numeric), max(numeric)) if numeric else (0, 0)
    left, right, top, bottom = 94, PLOT_W - 32, 26, 257
    cw, ch = (right - left) / len(xs), (bottom - top) / len(ys)
    out = []
    for row, label in enumerate(ys):
        if row % max(1, -(-len(ys) // 12)) == 0 or row == len(ys) - 1:
            out.append(text_mark(short(label, 13), left - 9, top + ch * (row + 0.5) + 4,
                                 fill=AXIS, anchor="end"))
        for col, value in enumerate(matrix[row]):
            shade = BORDER if value is None else _heat_color(0.5 if low == high else (value - low) / (high - low))
            xx, yy = left + cw * col, top + ch * row
            v = "missing" if value is None else fmt(value)
            out.append(mark("rect", x=xx + 0.5, y=yy + 0.5, width=cw - 1, height=ch - 1, rx=1,
                            fill=shade, title=f"{label} / {xs[col]}: {v}", animation="fade", key=f"cell:{row}:{col}"))
            if value is not None and len(xs) <= 9 and len(ys) <= 8:
                fill = "#0d1111" if low != high and (value - low) / (high - low) > .52 else TEXT
                out.append(text_mark(v, xx + cw / 2, yy + ch / 2 + 4, fill=fill, anchor="middle"))
    for col, label in enumerate(xs):
        if col % max(1, -(-len(xs) // 8)) == 0 or col == len(xs) - 1:
            out.append(text_mark(short(label, 9), left + cw * (col + 0.5), bottom + 18,
                                 fill=AXIS, anchor="middle"))
    if numeric:
        lx = left + INNER_W * 0.19
        for step in range(18):
            out.append(mark("rect", x=lx + step * 14, y=300, width=14, height=10,
                            fill=_heat_color(0.5 if low == high else step / 17)))
        out.append(text_mark(fmt(low), lx - 7, 310, fill=AXIS, anchor="end"))
        out.append(text_mark(fmt(high), lx + 18 * 14 + 7, 310, fill=AXIS))
    else:
        out.append(text_mark("No numeric cells", (left + right) / 2, 310, fill=AXIS, anchor="middle"))
    return out, f"Heatmap with {len(ys)} rows, {len(xs)} columns, and {len(numeric)} numeric cells."


def _stacked(chart: dict) -> tuple[list[dict], str]:
    labels, series = chart["labels"], chart["series"]
    if not labels or not any(v is not None for s in series for v in s["values"]):
        return _blank("Stacked bar chart. Waiting for data.")
    pos, neg = [0.] * len(labels), [0.] * len(labels)
    segments = []
    for i, s in enumerate(series):
        for j, v in enumerate(s["values"]):
            if v is None or v == 0:
                continue
            sums = pos if v > 0 else neg
            start = sums[j]
            sums[j] += v
            segments.append((i, j, v, start, sums[j], s["name"]))
    low, high = min(neg), max(pos)
    _, y = _xy((0, 1), (low, high))
    group = INNER_W / len(labels)
    x = lambda i: LEFT + (i + 0.5) * group
    width = min(64., group * .72)
    out = _y_axis(low, high, y) + _categories(labels, x)
    for i, j, v, start, end, name in segments:
        out.append(_rect(x(j) - width / 2, width, y, start, end, COLORS[i],
                         f"{labels[j]} / {name}: {fmt(v)} {chart['unit']}".rstrip(), f"segment:{i}:{j}"))
    return out, f"Stacked bar chart with {len(labels)} categories and {len(series)} series. Negative and positive values stack separately."


def _waterfall(chart: dict) -> tuple[list[dict], str]:
    labels, series = chart["labels"], chart["series"]
    values = series[0]["values"] if series else []
    if not values or all(v is None for v in values):
        return _blank("Waterfall chart. Waiting for changes.")
    totals = set((chart.get("data") or {}).get("total_indices", []))
    segments: list[tuple[int, float, float, float, bool]] = []
    running = 0.
    known = True
    for i, v in enumerate(values):
        if v is None:
            known = False
            continue
        if i in totals:
            segments.append((i, 0., v, v, True))
            running, known = v, True
        elif known:
            end = running + v
            segments.append((i, running, end, v, False))
            running = end
    if not segments:
        return _blank("Waterfall awaiting a total after a missing change.")
    low = min(0., *(min(start, end) for _, start, end, _, _ in segments))
    high = max(0., *(max(start, end) for _, start, end, _, _ in segments))
    _, y = _xy((0, 1), (low, high))
    group = INNER_W / len(labels)
    x = lambda i: LEFT + (i + 0.5) * group
    width = min(58., group * .69)
    out = _y_axis(low, high, y) + _categories(labels, x)
    prior = None
    for i, start, end, v, is_total in segments:
        if prior is not None and prior[0] == i - 1:
            anchor = end if is_total else start
            if abs(prior[1] - anchor) <= max(abs(prior[1]), abs(anchor)) * 1e-12:
                out.append(mark("line", x1=x(i - 1) + width / 2, x2=x(i) - width / 2,
                                y1=y(anchor), y2=y(anchor), stroke=AXIS, stroke_dasharray="3 3"))
        color = COLORS[1] if is_total else (COLORS[0] if v >= 0 else COLORS[5])
        out.append(_rect(x(i) - width / 2, width, y, start, end, color,
                         f"{labels[i]}: {fmt(v)}; running total: {fmt(end)}", f"step:{i}"))
        if len(labels) <= 9:
            out.append(text_mark(fmt(v), x(i), min(y(start), y(end)) - 7, anchor="middle", weight=600))
        prior = i, end
    return out, "Waterfall chart. " + "; ".join(f"{labels[i]}: {fmt(v)}, running total {fmt(end)}"
                                               for i, _, end, v, _ in segments)

def _surface(chart: dict) -> tuple[list[dict], str]:
    """A function of two numbers, as a surface. SVG, no third dimension needed.

    The projection is fixed and isometric on purpose. A rotatable 3-D view
    needs a camera, a pointer and a renderer, and buys an argument about which
    angle the reader was looking from; one stated angle is a picture everybody
    can compare -- and it exports to an image identically, which a WebGL canvas
    does not.

    Quads are painted **back to front** (the painter's algorithm) so the near
    ridge hides the far valley, and shaded by height, so the shape reads even
    where the wireframe crosses itself.
    """
    data = chart.get("data") or {}
    xs, ys, zs = data.get("x", []), data.get("y", []), data.get("z", [])
    if len(xs) < 2 or len(ys) < 2:
        return _blank("Surface. Waiting for a grid.")
    numeric = [v for row in zs for v in row if v is not None]
    if not numeric:
        return _blank("Surface. The grid has no numeric cell.")
    low, high = min(numeric), max(numeric)
    span = (high - low) or 1.0

    # One stated camera. Width leans right, depth leans back and up.
    cx, cy = PLOT_W / 2 - 10, 214
    wide, deep, tall = 300.0, 142.0, 150.0

    def at(i: int, j: int, value: float) -> tuple[float, float]:
        u = (i / (len(xs) - 1)) - 0.5
        v = (j / (len(ys) - 1)) - 0.5
        h = (value - low) / span
        return (cx + (u - v) * wide / 2 * 1.08,
                cy + (u + v) * deep / 2 - h * tall)

    out: list[dict] = []
    # The floor, so a reader can see where the surface sits even where it dips.
    corners = [at(0, 0, low), at(len(xs) - 1, 0, low),
               at(len(xs) - 1, len(ys) - 1, low), at(0, len(ys) - 1, low)]
    out.append(mark("path", d="M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in corners) + " Z",
                    fill="none", stroke=BORDER, stroke_dasharray="3 4"))

    # Back to front: the far corner of the grid is drawn first.
    quads = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            cell = [zs[j][i], zs[j][i + 1], zs[j + 1][i + 1], zs[j + 1][i]]
            if any(v is None for v in cell):
                continue
            points = [at(i, j, cell[0]), at(i + 1, j, cell[1]),
                      at(i + 1, j + 1, cell[2]), at(i, j + 1, cell[3])]
            mid = sum(cell) / 4
            quads.append((i + j, points, mid, i, j))
    for _, points, mid, i, j in sorted(quads, key=lambda q: q[0]):
        shade = _heat_color((mid - low) / span)
        out.append(mark("path",
                        d="M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in points) + " Z",
                        fill=shade, fill_opacity=0.88, stroke="#0d1111", stroke_width=0.6,
                        title=f"{fmt(xs[i])} / {fmt(ys[j])}: {fmt(mid)}",
                        animation="fade", key=f"quad:{j}:{i}"))

    # The three axes, named by whatever the caller called them.
    # Each axis says its own range. A labelled axis with no numbers on it tells
    # a reader which knob they are looking along and nothing about how far.
    axis = [(at(0, 0, low), at(len(xs) - 1, 0, low), data.get("x_label") or "x", xs),
            (at(0, 0, low), at(0, len(ys) - 1, low), data.get("y_label") or "y", ys)]
    for start, end, label, values in axis:
        out.append(mark("line", x1=start[0], y1=start[1], x2=end[0], y2=end[1], stroke=ZERO))
        out.append(text_mark(short(label, 26), end[0], end[1] + 18, fill=AXIS,
                             anchor="middle"))
        out.append(text_mark(f"{fmt(values[0])} … {fmt(values[-1])}", end[0], end[1] + 33,
                             fill=MUTED, anchor="middle"))
    out.append(text_mark(f"{data.get('z_label') or 'z'}  {fmt(low)} … {fmt(high)}",
                         LEFT - 34, 26, fill=AXIS))
    out.append(text_mark(f"{len(xs)} x {len(ys)} grid", LEFT - 34, 43, fill=MUTED))
    return out, (f"Surface over {len(xs)} by {len(ys)} points. "
                 f"{data.get('z_label') or 'z'} runs from {fmt(low)} to {fmt(high)}.")

def plot_spec(chart: dict) -> dict | None:
    plots = {"donut": _donut, "scatter": _scatter, "histogram": _histogram,
             "heatmap": _heatmap, "stacked_bar": _stacked, "waterfall": _waterfall,
             "surface": _surface}
    draw = plots.get(chart["kind"])
    if draw is None:
        return None
    marks, description = draw(chart)
    return {"marks": marks, "description": description, "legend": chart["kind"] == "stacked_bar"}
