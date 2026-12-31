"""Exercise the new FlashAlpha MCP tool families: strategy signals, earnings
analytics, and multi-leg structure math, over the hosted Streamable-HTTP MCP server.

What it does:
  1. get_strategy(signal="flow_anomaly")    -> uniform strategy-decision envelope
  2. get_earnings_calendar(days=7)          -> upcoming earnings with expected moves
  3. post_structure_pnl(legs=...)           -> P&L curve for a short call spread

Usage:
    export FLASHALPHA_API_KEY=YOUR_API_KEY
    python strategy_earnings_structures.py

The key is read only from FLASHALPHA_API_KEY, never from the command line.
"""

import json
import os
import sys

try:
    import requests
except ImportError:
    print("Error: 'requests' is not installed. Run: pip install requests")
    sys.exit(1)

MCP_URL = "https://lab.flashalpha.com/mcp"
TICKER = os.environ.get("TEST_TICKER", "SPY")


def get_api_key() -> str:
    """Return the API key from the FLASHALPHA_API_KEY environment variable."""
    key = os.environ.get("FLASHALPHA_API_KEY", "")
    if not key:
        print(
            "Error: FLASHALPHA_API_KEY is not set.\n"
            "Usage: export FLASHALPHA_API_KEY=YOUR_API_KEY\n"
            "       python strategy_earnings_structures.py"
        )
        sys.exit(1)
    return key


def call_tool(session: requests.Session, name: str, arguments: dict) -> dict:
    """Send a JSON-RPC 2.0 tools/call request and return the parsed result."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    resp = session.post(MCP_URL, json=payload, timeout=30)
    resp.raise_for_status()
    body = resp.json()
    if "error" in body:
        err = body["error"]
        raise RuntimeError(f"RPC error {err.get('code')}: {err.get('message')}")
    return body.get("result", {})


def text_of(result: dict) -> str:
    parts = [
        item.get("text", "")
        for item in result.get("content", [])
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return "\n".join(parts)


def mask(text: str, api_key: str) -> str:
    """Return text with every copy of the API key replaced by ***."""
    return str(text).replace(api_key, "***") if api_key else str(text)


def preview(result: dict, api_key: str) -> str:
    """Return the tool text, or the first 600 characters of the raw result, with the key masked.

    The raw result is masked before it is cut, so a key cannot be half-printed.
    """
    text = text_of(result)
    if text:
        return mask(text, api_key)
    return mask(json.dumps(result), api_key)[:600]


def main() -> None:
    api_key = get_api_key()
    try:
        run(api_key)
    except Exception as exc:  # report every failure without the key, then exit 1
        print(mask(f"Error: {type(exc).__name__}: {exc}", api_key), file=sys.stderr)
        sys.exit(1)


def run(api_key: str) -> None:
    """Call the three tools and print their text, with the API key masked."""
    base = {"apiKey": api_key}

    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})

    print(f"== Strategy signal: flow_anomaly on {TICKER} ==")
    res = call_tool(session, "get_strategy", {**base, "symbol": TICKER, "signal": "flow_anomaly"})
    print(preview(res, api_key))

    print("\n== Earnings calendar (next 7 days) ==")
    res = call_tool(session, "get_earnings_calendar", {**base, "days": 7})
    print(preview(res, api_key))

    print(f"\n== Structure P&L: short {TICKER} call spread ==")
    res = call_tool(
        session,
        "post_structure_pnl",
        {
            **base,
            "legs": [
                {"action": "sell", "type": "call", "strike": 580, "premium": 5.0, "quantity": 1},
                {"action": "buy", "type": "call", "strike": 590, "premium": 2.0, "quantity": 1},
            ],
            "minUnderlying": 550,
            "maxUnderlying": 610,
            "points": 50,
        },
    )
    print(preview(res, api_key))


if __name__ == "__main__":
    main()
