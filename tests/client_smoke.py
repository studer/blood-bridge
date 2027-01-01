"""Optional MCP Python SDK smoke test. Pass --live to request public sites."""
import argparse
import asyncio
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def smoke(live):
    server = StdioServerParameters(command=str(ROOT / "bridge"),
                                   args=["serve" if live else "offline", str(ROOT)])
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        info = await client.initialize()
        listing = await client.list_tools()
        print(info.server_info.name, info.protocol_version, len(listing.tools), "tools")
        assert {f"{site}_{action}" for site in ("awesomeblood", "bloodbuilds", "bloodbath", "toppreise")
                for action in ("search", "get")} <= {tool.name for tool in listing.tools}
        for site, query in (("books", "light" if live else "lantern"),
                            ("quotes", "Einstein" if live else "Eva"),
                            ("python", "asyncio" if live else "example"),
                            ("toppreise", "CHF" if live else "Example Air"),
                            ("awesomeblood", "G-man3207/Hemoglobin" if live else "Studio/lantern"),
                            ("bloodbuilds", "browser" if live else "editor"),
                            ("bloodbath", "Blood Browser" if live else "miniature")):
            found = await client.call_tool(site + "_search", {"query": query})
            assert not found.is_error, found.content
            rows = found.structured_content["items"]
            assert rows, site
            row = next((r for r in rows if "/downloads/release/" in r["url"]), rows[0])
            detail = await client.call_tool(site + "_get", {"id": row["id"]})
            assert not detail.is_error, detail.content
            doc = detail.structured_content
            assert doc["url"] == row["url"] and doc["body"].strip()
            if site == "awesomeblood":
                assert doc["url"].startswith("https://awesome-blood.com/written-in-blood/")
                assert "Stars: " in doc["body"] and "License: " in doc["body"]
            if site == "bloodbuilds":
                assert doc["url"].startswith("https://bloodbuilds.com/tools/")
            if site == "bloodbath":
                assert doc["url"] == "https://bloodbath.sh/llms-full.txt"
                assert "- Description:" in doc["body"]
            if site == "toppreise":
                assert "CHF" in row["summary"] and "CHF" in doc["body"]
                assert doc["url"].startswith("https://www.toppreise.ch/price-comparison/")
            print(site, len(rows), doc["title"], doc["url"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    asyncio.run(smoke(parser.parse_args().live))
