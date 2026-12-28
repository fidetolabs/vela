# Vela

An MCP server for interactive agent dashboards.

Vela lets an AI agent create and update live charts in a browser. The agent calls MCP tools; the browser receives chart state over Server-Sent Events (SSE) and animates changes. Vela works with any data source that the agent can use.

## Requirements

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- An MCP client that speaks stdio (Claude Code, Claude Desktop, or any other)

## Install

```sh
git clone https://github.com/fidetolabs/vela.git
cd vela
uv sync
```

## Configure an MCP client

Add Vela to your client's MCP config, using the absolute path of the clone:

```json
{
  "mcpServers": {
    "vela": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/vela", "run", "vela", "--port", "8765"]
    }
  }
}
```

With Claude Code you can do the same in one command:

```sh
claude mcp add vela -- uv --directory /absolute/path/to/vela run vela --port 8765
```

Run one MCP client per port. Pass `--port 0` to let the OS pick an available port; the URL the agent returns always carries the real port.

## Quickstart

Ask your agent something like:

> Create a Vela dashboard called "Build times", add a line chart of the last five builds in seconds, and update it as each new build finishes.

The agent calls `create_dashboard`, which returns a read-only URL such as `http://127.0.0.1:8765/v/<token>`. Open that URL. Every later `update_chart` or `add_series` call animates in the open page — no reload.

To see the whole loop without an agent, run the end-to-end example, which drives the real stdio MCP server:

```sh
uv run python examples/live_chart.py
```

## Viewing from another device

Vela serves `127.0.0.1` only, so the dashboard is invisible to your phone or a second
laptop. To open it elsewhere, serve one private address — a Tailscale or VPN one — and the
URL the agent returns carries it:

```sh
uv run vela --host 100.x.y.z --port 8765
```

The host guard accepts loopback plus that address and nothing else, and `0.0.0.0` is
refused: it would expose the dashboard on every network the machine joins. The dashboard
URL remains the only secret protecting the data, so share it like a password.

## Putting one chart in another screen

A dashboard is something you open. **One chart is something another local screen puts inside
itself** — a run view, a status board — and that is a different shape, so it has its own address:

```
GET /v/<token>/c/<chart_id>         the chart, on its own, with no dashboard chrome
GET /v/<token>/c/<chart_id>/events  that chart's own SSE stream
GET /v/<token>/c/<chart_id>/alive   is Vela still serving it? readable cross-origin
```

Every tool that touches a chart hands back `embed_url`, Vela's own handle for it:

```
vela://127.0.0.1:8765/v/<token>/c/<chart_id>
```

An embedder swaps `vela://` for `http://` and frames it. Three things are deliberate:

- **Vela still draws it.** Same geometry, same colours, same animation, same code as the dashboard.
  What the embed gives up is the *size*: the page fills whatever box it is given, because how big a
  chart is belongs to the screen holding it and nothing else does.
- **A chart may be framed, a dashboard may not.** `frame-ancestors` is `'none'` on the dashboard
  page and this machine's own origins on an embed (`create_app(..., embed_frame_ancestors=[…])`
  widens it if you must). Everything else about the policy — no inline script, no plugins — is
  unchanged.
- **`/alive` exists so an embedder can say *Vela is not running*** instead of showing a dead frame.
  A frame cannot be asked across origins whether it loaded. The answer carries a revision number and
  a yes, no chart data, which is why it is the one route with
  `Access-Control-Allow-Origin`.

The dashboard URL is still the only secret protecting the data, and a chart's handle contains it.

## Images for chat

Not every agent can open a browser, and a chat client cannot show a live page. Any
dashboard also renders as a standalone SVG, drawn from the same state by the same geometry
as the live page — no browser engine, no extra dependency:

```
GET /v/<token>/image.svg            whole dashboard
GET /v/<token>/image.svg?chart=<id> one chart
```

The `export_image` tool writes the same drawing to a file the agent can attach:

```json
{"dashboard_id": "…", "path": "/tmp/portfolio.svg", "chart_id": null}
```

The image is a snapshot of the current revision, so it shows the numbers but not the
motion. Convert it to PNG on the agent side if your chat client only previews raster
images.

## Tools

| Tool | Arguments | Description |
| --- | --- | --- |
| `create_dashboard` | `title` | Create a dashboard; returns `dashboard_id`, `url`, `revision`. |
| `create_chart` | `dashboard_id`, `title`, `kind`, `unit`, `labels`, `series`, `data` | Add a chart; returns `chart_id`, `revision`, `embed_url`. Defaults to bar. |
| `update_chart` | `dashboard_id`, `chart_id`, `labels`, `series`, `data` | Update chart data atomically; optional fields keep their values when omitted. Returns `embed_url` too. |
| `add_series` | `dashboard_id`, `chart_id`, `name`, `values` | Add a series to a bar, line or stacked bar chart using its current labels. Returns `embed_url` too. |
| `export_image` | `dashboard_id`, `path`, `chart_id` (optional) | Write the dashboard, or one chart, to an `.svg` file. |

## Chart types

A series is `{"name":"one","values":[1,2,null]}`. Categorical charts expect the
same number of values and labels. Use `null` for missing values rather than zero.
Scatter, histogram and heatmap take typed `data` instead of `labels` and `series`.
Create an empty chart first or pass data at creation. On update, omitted fields
keep their current values.

| `kind` | Data | Use |
| --- | --- | --- |
| `bar`, `line` | `labels` and one or more `series` | Compare categories or show ordered values. |
| `donut` | Up to 12 `labels`, one nonnegative `series`, optional `data: {"total":65.3}` | Show composition. With a known total, unreported shares stay unfilled. Otherwise the ring represents the reported values. |
| `scatter` | `data: {"points":[{"x":1.2,"y":4.6,"label":"A"}],"x_label":"Hours","y_label":"Score"}` | Compare two numeric variables, up to 500 points. Axis and point labels are optional. |
| `histogram` | `data: {"observations":[1,2,2,3],"bins":8,"domain":[0,4]}` | Count up to 5,000 observations in 1–60 equal-width bins. Omit the domain to fit the data; set it to keep bins stable across updates. |
| `heatmap` | `data: {"x_labels":["Mon","Tue"],"y_labels":["A","B"],"values":[[1,2],[null,4]]}` | Compare magnitudes in a labeled matrix of up to 24×24. Missing cells have a neutral color. |
| `stacked_bar` | `labels` and one or more `series` | Compare parts across up to 60 categories. Positive and negative values stack separately. |
| `waterfall` | `labels`, one `series` of changes, optional `data: {"total_indices":[0,3]}` | Show contributions to a running total. Zero-based total indices represent absolute values. A missing change stops the running total until the next absolute total. |

The same geometry draws new chart types in the browser and in SVG exports.
The browser animates arcs, bars, marks and cells on update; SVG exports are static.

## Development

```sh
uv sync
uv run pytest -q      # unit, web, and real stdio-MCP tests
uv build              # wheel and sdist
```

The suite starts the actual MCP server over stdio and reads its SSE stream, so a passing run means the tools and the live browser channel both work. CI runs it on Python 3.10–3.13.

## Design

The stdio MCP process hosts a local FastAPI server on `127.0.0.1`. Its browser interface only reads dashboard state. The chart data stays in memory and every dashboard has its own unguessable viewing URL. Keep that URL private; anyone with it and access to the machine can read the dashboard.

Vela is local by default and never reaches outwards. Use a different port per running MCP client or pass `--port 0` for an available port; use `--host` to serve one extra private address. The dashboard expires when the MCP process exits. It is not a multi-user hosting service. There are no external scripts, browser write endpoints, or tools for arbitrary code execution.

## License

[MIT](LICENSE).
