"""Draw a real parameter surface: how a Kalman filter's error moves with Q and R.

Not a demo shape. The z value is the mean absolute difference between the
filter's own output and the series it was given, computed by calling Lemma's
shipped `kalman_filter` once per grid point -- 169 real runs.
"""
import json
import sys
from pathlib import Path

from lemma.kalman import kalman_filter
from vela.chart_data import SurfaceData
from vela.render import dashboard_svg
from vela.state import Store


def series() -> list[float]:
    """Real PE, from the author's own project, or a random walk if it is busy."""
    try:
        from qanat.project import load
        from qanat.store import Store as QStore
        project, root = load(Path("~/fidetolabs/qanat-check").expanduser())
        store = QStore(project.store_url(root))
        frame = store.read("metrics.pe", limit=2000)           # a pandas frame
        apple = frame[frame["subject"] == "0000320193"].sort_values("date")
        values = [float(v) for v in apple["value"].tolist() if v == v]
        if len(values) >= 50:
            return values[:200]
    except Exception as exc:                      # noqa: BLE001 - say why, do not hide it
        print(f"qanat said: {exc}", file=sys.stderr)
    raise SystemExit("no real series available; refusing to draw a made-up one")


def main() -> int:
    data = series()
    spread = sum((v - sum(data) / len(data)) ** 2 for v in data) / len(data)
    steps = 13
    qs = [spread * (0.0005 * (1.6 ** i)) for i in range(steps)]
    rs = [spread * (0.05 * (1.5 ** j)) for j in range(steps)]

    z = []
    for r in rs:
        row = []
        for q in qs:
            answer = kalman_filter(observations=data, process_variance=q,
                                   measurement_variance=r, initial_mean=data[0],
                                   initial_variance=spread)
            filtered = answer["filtered_means"]
            row.append(sum(abs(a - b) for a, b in zip(filtered, data)) / len(data))
        z.append(row)

    store = Store("http://127.0.0.1:8798")
    dashboard = store.create_dashboard("how the knobs move the answer")
    out = store.create_chart(
        dashboard["dashboard_id"],
        "mean distance from the observations", "surface", unit="PE points",
        data=SurfaceData.model_validate({
            "x": qs, "y": rs, "z": z,
            "x_label": "process variance Q",
            "y_label": "measurement variance R",
            "z_label": "mean |filtered - observed|",
        }))
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "surface.svg")
    path.write_text(dashboard_svg(store.dashboard_state(dashboard["dashboard_id"]),
                                  chart_id=out["chart_id"]), encoding="utf-8")
    print(json.dumps({"points": len(data), "runs": steps * steps,
                      "z_low": min(v for row in z for v in row),
                      "z_high": max(v for row in z for v in row),
                      "svg": str(path)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
