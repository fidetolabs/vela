import asyncio
import json
import sys

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def test_actual_stdio_tools_and_sse(tmp_path):
    async def run():
        params=StdioServerParameters(command=sys.executable,args=["-m","vela.main","--port","0"])
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                tools=await session.list_tools()
                assert {t.name for t in tools.tools} == {"create_dashboard","create_chart","update_chart","add_series","export_image"}
                async def call(tool,args):
                    r=await session.call_tool(tool,args)
                    assert not r.isError,r.content
                    return r.structuredContent
                d=await call("create_dashboard",{"title":"Live values"})
                c=await call("create_chart",{"dashboard_id":d["dashboard_id"],"title":"Chart","labels":["a","b"],"series":[{"name":"one","values":[1,None]}]})
                async with httpx.AsyncClient(timeout=5) as client:
                    html=await client.get(d["url"])
                    assert html.status_code==200
                    async with client.stream("GET",d["url"]+"/events") as response:
                        assert response.status_code==200
                        lines=response.aiter_lines()
                        async def read_state():
                            async for line in lines:
                                if line.startswith("data: "):
                                    return json.loads(line[6:])
                            raise AssertionError("No state")
                        s=await read_state()
                        assert s["revision"]==1
                        assert s["charts"][0]["series"][0]["values"]==[1,None]
                        await call("update_chart",{"dashboard_id":d["dashboard_id"],"chart_id":c["chart_id"],"labels":["a","b"],"series":[{"name":"one","values":[1,3]}]})
                        s2=await read_state()
                        assert s2["revision"]==2
                        assert s2["charts"][0]["series"][0]["values"]==[1,3]
                        await call("add_series",{"dashboard_id":d["dashboard_id"],"chart_id":c["chart_id"],"name":"two","values":[4,5]})
                        s3=await read_state()
                        assert s3["revision"]==3
                        assert len(s3["charts"][0]["series"])==2
                        image=await client.get(d["url"]+"/image.svg")
                        assert image.status_code==200
                        assert image.text.startswith("<svg")
                    target=tmp_path/"chart.svg"
                    export=await call("export_image",{"dashboard_id":d["dashboard_id"],"path":str(target)})
                    assert export["path"]==str(target)
                    assert export["bytes"]>500 and export["revision"]==3
                    assert target.read_text().startswith("<svg")
                    bad=await session.call_tool("export_image",{"dashboard_id":d["dashboard_id"],"path":str(tmp_path/"chart.png")})
                    assert bad.isError
    asyncio.run(run())
