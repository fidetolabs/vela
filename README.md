# Vela

An MCP server for interactive agent dashboards.

Vela lets an AI agent create and update live charts in a browser. The agent calls MCP tools; the browser receives chart state over Server-Sent Events (SSE) and animates changes. Vela works with any data source that the agent can use.

## Getting started

Requires Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/fidetolabs/vela.git
cd vela
uv sync
```

Configure an MCP client:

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

Ask the agent to create a dashboard, then open the URL it returns in a browser. Ask the agent to update the chart as data arrives. The browser stays open and receives each update without reloading.

## Tools

| Tool | Description |
| --- | --- |
| `create_dashboard` | Create a dashboard and return its read-only browser URL. |
| `create_chart` | Add a bar or line chart. |
| `update_chart` | Replace chart labels and series with new values. |
| `add_series` | Add a series to a chart. |

For an end-to-end example through MCP, run `uv run python examples/live_chart.py`.

## Design

The stdio MCP process hosts a local FastAPI server on `127.0.0.1`. Its browser interface only reads dashboard state. The chart data stays in memory and every dashboard has its own unguessable viewing URL. Keep that URL private; anyone with it and access to the machine can read the dashboard.

Vela is local-only. Use a different port per running MCP client or pass `--port 0` for an available port. The dashboard expires when the MCP process exits. It is not a multi-user hosting service. There are no external scripts, browser write endpoints, or tools for arbitrary code execution.

## License

[MIT](LICENSE).
