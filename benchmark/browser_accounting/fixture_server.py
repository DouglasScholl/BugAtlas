"""Fictional SDK-backed MCP server used only by accounting calibration."""

from __future__ import annotations

import os

import anyio
from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.shared.exceptions import McpError
from mcp.types import CallToolResult, ErrorData, TextContent, Tool

server = Server("fictional-accounting-fixture", version="1")


@server.list_tools()  # type: ignore[no-untyped-call, untyped-decorator]
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="browser_navigate",
            description="Fictional navigation",
            inputSchema={"type": "object"},
        ),
        Tool(
            name="browser_click",
            description="Fictional click",
            inputSchema={"type": "object"},
        ),
        Tool(
            name="browser_timeout",
            description="Controlled timeout error",
            inputSchema={"type": "object"},
        ),
        Tool(
            name="browser_crash",
            description="Controlled downstream termination",
            inputSchema={"type": "object"},
        ),
    ]


@server.call_tool()  # type: ignore[untyped-decorator]
async def call_tool(name: str, arguments: dict[str, object]) -> CallToolResult:
    if name.startswith("UNKNOWN_"):
        return CallToolResult(
            content=[TextContent(type="text", text="Fictional unknown-tool rejection")],
            isError=True,
        )
    if arguments.get("delay") == "cancel":
        await anyio.sleep(60)
    if name == "browser_crash":
        os._exit(23)
    if arguments.get("delay") == "slow":
        await anyio.sleep(0.15)
    if isinstance(arguments.get("url"), str):
        output = str(arguments["url"])
    else:
        output = "Fictional success"
    if name == "browser_click":
        return CallToolResult(
            content=[TextContent(type="text", text="Fictional safe rejection")],
            isError=True,
        )
    return CallToolResult(
        content=[TextContent(type="text", text=output)],
        isError=False,
    )


_sdk_call_handler = server.request_handlers[types.CallToolRequest]


async def controlled_call(req: types.CallToolRequest) -> types.ServerResult:
    if req.params.name == "browser_timeout":
        raise McpError(ErrorData(code=-32001, message="Fictional controlled timeout"))
    return await _sdk_call_handler(req)


server.request_handlers[types.CallToolRequest] = controlled_call


async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    anyio.run(main)
