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

## Tools

| Tool | Arguments | Description |
| --- | --- | --- |
| `create_dashboard` | `title` | Create a dashboard; returns `dashboard_id`, `url`, `revision`. |
| `create_chart` | `dashboard_id`, `title`, `kind` (`bar` \| `line`, default `bar`), `unit`, `labels`, `series` | Add a chart; returns `chart_id`, `revision`. |
| `update_chart` | `dashboard_id`, `chart_id`, `labels`, `series` | Replace chart labels and series atomically. |
| `add_series` | `dashboard_id`, `chart_id`, `name`, `values` | Add a series using the chart's current labels. |

A series is `{"name": "one", "values": [1, 2, null]}`: a unique name and one finite value or `null` per label. Gaps must be `null`, not `0`. Every successful call bumps the dashboard `revision`, which the browser uses to apply updates in order.

## Development

```sh
uv sync
uv run pytest -q      # unit, web, and real stdio-MCP tests
uv build              # wheel and sdist
```

The suite starts the actual MCP server over stdio and reads its SSE stream, so a passing run means the tools and the live browser channel both work. CI runs it on Python 3.10–3.13.

## Design

The stdio MCP process hosts a local FastAPI server on `127.0.0.1`. Its browser interface only reads dashboard state. The chart data stays in memory and every dashboard has its own unguessable viewing URL. Keep that URL private; anyone with it and access to the machine can read the dashboard.

Vela is local-only. Use a different port per running MCP client or pass `--port 0` for an available port. The dashboard expires when the MCP process exits. It is not a multi-user hosting service. There are no external scripts, browser write endpoints, or tools for arbitrary code execution.

## License

[MIT](LICENSE).
