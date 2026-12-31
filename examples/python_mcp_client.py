"""Call the FlashAlpha MCP server from Python code, with no AI client.

Connects to the remote MCP server over streamable HTTP with the official `mcp`
Python SDK, lists the tools, picks the key-levels tool by name and prints the
AAPL key levels (gamma flip, call wall, put wall). Works on a Free key.

Usage:
    pip install mcp
    export FLASHALPHA_API_KEY=YOUR_API_KEY
    python examples/python_mcp_client.py
"""

import asyncio
import json
import os
import re
import sys

MCP_URL = "https://lab.flashalpha.com/mcp/gex"
LEVELS_TOOL_NAMES = ("get_levels", "GetLevels")
SYMBOL = "AAPL"
AUTH_ERROR = re.compile(
    r"unauthori[sz]ed|invalid[ _-]?api[ _-]?key|api[ _-]?key (?:is )?(?:invalid|not valid)|forbidden|^\s*error\b",
    re.IGNORECASE,
)


def mask(text, api_key):
    """Return text with every copy of the API key replaced by ***."""
    return text.replace(api_key, "***") if api_key else text


def pick_tool(tools, names=LEVELS_TOOL_NAMES):
    """Return the first listed tool whose name is in names (never by position)."""
    by_name = {tool.name: tool for tool in tools}
    for name in names:
        if name in by_name:
            return by_name[name]
    raise LookupError(f"no tool named {' or '.join(names)} on {MCP_URL}")


def symbol_argument(tool):
    """Return the name the tool's input schema gives the symbol: ticker or symbol."""
    schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {}
    properties = schema.get("properties") or {}
    for name in ("ticker", "symbol"):
        if name in properties:
            return name
    return "ticker"


def result_text(result):
    """Join the text parts of a tools/call result."""
    return "\n".join(part.text for part in (result.content or ()) if getattr(part, "type", "") == "text")


def is_error(result, text):
    """True when the server flags the result as an error or the text is an error body."""
    if getattr(result, "isError", False) or getattr(result, "is_error", False):
        return True
    try:
        body = json.loads(text)
    except ValueError:
        return bool(AUTH_ERROR.search(text))
    if not isinstance(body, dict):
        return False
    status = body.get("status")
    http_error = isinstance(status, int) and not isinstance(status, bool) and status >= 400
    return bool(body.get("error")) or status == "ERROR" or http_error


async def run(session, api_key):
    """List the tools, call the key-levels tool for SYMBOL and print its text. Returns the exit code."""
    await session.initialize()
    tools = (await session.list_tools()).tools
    print(f"{len(tools)} tools on {MCP_URL}:")
    for tool in tools:
        print(f"  {tool.name}")
    tool = pick_tool(tools)
    arguments = {"apiKey": api_key, symbol_argument(tool): SYMBOL}
    result = await session.call_tool(tool.name, arguments)
    raw_text = result_text(result)
    text = mask(raw_text, api_key)
    if is_error(result, raw_text):
        print(f"{tool.name} returned an error: {text}", file=sys.stderr)
        return 1
    print(f"\n{tool.name} {SYMBOL}:")
    print(text)
    return 0


def _connect():
    """Return the SDK's streamable HTTP client (new name first, older name second)."""
    try:
        from mcp.client.streamable_http import streamable_http_client
        return streamable_http_client
    except ImportError:
        from mcp.client.streamable_http import streamablehttp_client
        return streamablehttp_client


async def connect_and_run(api_key):
    from mcp import ClientSession

    async with _connect()(MCP_URL) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            return await run(session, api_key)


def _describe(exc):
    """Name the innermost error, unwrapping exception groups from the SDK's task group."""
    while getattr(exc, "exceptions", None):
        exc = exc.exceptions[0]
    return f"{type(exc).__name__}: {exc}"


def main():
    api_key = os.environ.get("FLASHALPHA_API_KEY", "").strip()
    if not api_key:
        print("Set FLASHALPHA_API_KEY (free key at https://flashalpha.com).", file=sys.stderr)
        return 1
    try:
        return asyncio.run(connect_and_run(api_key))
    except Exception as exc:  # report every failure without the key, then exit 1
        print(f"Error: {mask(_describe(exc), api_key)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
