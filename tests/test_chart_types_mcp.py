import asyncio
import json
import os
import sys

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_expanded_chart_types_over_mcp_and_sse():
    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "vela.main", "--port", "0"],
            env={"PYTHONPATH": os.environ["PYTHONPATH"]} if "PYTHONPATH" in os.environ else None,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                async def call(name, arguments):
                    result = await session.call_tool(name, arguments)
                    assert not result.isError, result.content
                    return result.structuredContent

                d = await call("create_dashboard", {"title": "Test all types"})
                examples = [
                    ("scatter", {"data": {"points": [{"x": 1, "y": 2}, {"x": 2, "y": 1}]}}),
                    ("histogram", {"data": {"observations": [0, 1, 2, 3], "bins": 2}}),
                    ("heatmap", {"data": {"x_labels": ["A"], "y_labels": ["B"], "values": [[1]]}}),
                    ("stacked_bar", {"labels": ["A"], "series": [{"name": "S1", "values": [1]}, {"name": "S2", "values": [-2]}]}),
                    ("waterfall", {"labels": ["A", "B"], "series": [{"name": "S", "values": [1, -2]}],
                                   "data": {"total_indices": [0]}}),
                    ("donut", {"labels": ["A", "B"], "series": [{"name": "S", "values": [1, 2]}],
                               "data": {"total": 3}}),
                ]
                async with httpx.AsyncClient(timeout=5) as client:
                    async with client.stream("GET", d["url"] + "/events") as response:
                        assert response.status_code == 200
                        lines = response.aiter_lines()

                        async def read_state():
                            async for line in lines:
                                if line.startswith("data: "):
                                    return json.loads(line[6:])
                            raise AssertionError("Missing SSE state")

                        assert (await read_state())["revision"] == 0
                        for kind, values in examples:
                            chart = await call("create_chart", {"dashboard_id": d["dashboard_id"], "title": kind, "kind": kind})
                            assert (await read_state())["revision"] == chart["revision"]
                            updated = await call("update_chart", {"dashboard_id": d["dashboard_id"], "chart_id": chart["chart_id"], **values})
                            state = await read_state()
                            assert state["revision"] == updated["revision"]
                            assert state["charts"][-1]["kind"] == kind
                            assert any("animation" in m for m in state["charts"][-1]["plot"]["marks"]), kind
                        image = await client.get(d["url"] + "/image.svg")
                        assert image.status_code == 200
                        for kind, _ in examples:
                            assert kind in image.text
    asyncio.run(run())
