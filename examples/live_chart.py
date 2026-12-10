"""Send actual MCP calls and update the browser after each measurement."""
import asyncio
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root = Path(__file__).resolve().parents[1]
    params = StdioServerParameters(command="uv", args=["--directory", str(root), "run", "vela", "--port", "0"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("create_dashboard", {"title": "Live sensor measurements"})
            dashboard = result.structuredContent
            print(f"Open {dashboard['url']} in a browser.", flush=True)
            result = await session.call_tool("create_chart", {
                "dashboard_id": dashboard["dashboard_id"], "title": "Measurements", "kind": "bar",
                "unit": "°C", "labels": ["A", "B", "C"], "series": [{"name": "Reading", "values": [None,None,None]}],
            })
            chart_id = result.structuredContent["chart_id"]
            for values in [[17,None,None],[17,23,None],[17,23,20]]:
                await asyncio.sleep(3)
                result = await session.call_tool("update_chart", {
                    "dashboard_id": dashboard["dashboard_id"], "chart_id": chart_id,
                    "labels": ["A","B","C"], "series": [{"name": "Reading", "values": values}],
                })
                print(result.structuredContent, flush=True)
            print("The dashboard stays live for 30 seconds.")
            await asyncio.sleep(30)

if __name__ == "__main__":
    asyncio.run(main())
