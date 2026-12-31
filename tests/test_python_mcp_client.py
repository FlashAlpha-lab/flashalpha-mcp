"""Offline tests for examples/python_mcp_client.py.

Nothing here opens a network connection or needs an API key: the MCP session is
a fake object and every value is Sample data.

Run: python -m unittest discover -s tests -v
"""

import ast
import asyncio
import contextlib
import io
import json
import re
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "examples" / "python_mcp_client.py"
README = ROOT / "README.md"
SECTION = "## Use the server from Python code (no AI client)"

sys.path.insert(0, str(SCRIPT.parent))
import python_mcp_client as client  # noqa: E402

FAKE_KEY = "fa_test_not_a_real_key_0000"
EM_DASH = chr(0x2014)

# Sample data: illustrative AAPL levels, not market data.
SAMPLE_LEVELS = {
    "symbol": "AAPL",
    "underlying_price": 250.0,
    "levels": {
        "gamma_flip": 246.5,
        "gamma_flip_status": "available",
        "call_wall": 260.0,
        "put_wall": 240.0,
    },
}


def tool(name, properties=("apiKey", "ticker")):
    schema = {"type": "object", "properties": {p: {"type": "string"} for p in properties}}
    return SimpleNamespace(name=name, inputSchema=schema)


def text_result(text, is_error=False):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], isError=is_error)


class FakeSession:
    """Stands in for mcp.ClientSession and records every call."""

    def __init__(self, tools, result):
        self.tools = tools
        self.result = result
        self.calls = []
        self.initialized = False

    async def initialize(self):
        self.initialized = True

    async def list_tools(self):
        return SimpleNamespace(tools=self.tools)

    async def call_tool(self, name, arguments):
        self.calls.append((name, dict(arguments)))
        return self.result


def run_fake(session, api_key=FAKE_KEY):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = asyncio.run(client.run(session, api_key))
    return code, out.getvalue(), err.getvalue()


def _section(heading):
    text = README.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def readme_section():
    return _section(SECTION)


def what_is_this_repo():
    return _section("## What is this repo")


class ScriptSourceTests(unittest.TestCase):
    def test_script_parses_and_defines_entry_points(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        functions = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertTrue({"main", "run", "pick_tool", "symbol_argument", "mask"} <= functions)

    def test_script_evaluates_no_text(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        banned = {"ex" + "ec", "ev" + "al", "comp" + "ile", "__import__"}
        called = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertFalse(called & banned)

    def test_key_only_goes_to_flashalpha(self):
        self.assertEqual(client.MCP_URL, "https://lab.flashalpha.com/mcp/gex")
        urls = re.findall(r"https?://[^\s\"')]+", SCRIPT.read_text(encoding="utf-8"))
        for url in urls:
            self.assertRegex(url, r"^https://(lab\.)?flashalpha\.com(/|$)")

    def test_no_em_dash_in_script(self):
        self.assertNotIn(EM_DASH, SCRIPT.read_text(encoding="utf-8"))


class ReadmeTests(unittest.TestCase):
    def test_readme_block_equals_script(self):
        blocks = re.findall(r"```python\n(.*?)```", readme_section(), flags=re.DOTALL)
        self.assertEqual(len(blocks), 1)
        script = SCRIPT.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(blocks[0], script)

    def test_section_has_install_run_and_sample_output(self):
        section = readme_section()
        self.assertIn("pip install mcp", section)
        self.assertIn("python examples/python_mcp_client.py", section)
        self.assertIn("Sample data", section)
        self.assertIn("gamma_flip_status", section)
        self.assertIn("/mcp-oauth", section)
        self.assertNotIn(EM_DASH, section)
        self.assertNotIn(EM_DASH, what_is_this_repo())

    def test_sample_output_holds_no_key(self):
        self.assertNotRegex(readme_section(), r"fa_[A-Za-z0-9]{16,}")


class ToolSelectionTests(unittest.TestCase):
    def test_picks_levels_tool_by_name_not_position(self):
        tools = [tool("get_gex"), tool("get_dex"), tool("get_levels"), tool("get_vex")]
        self.assertEqual(client.pick_tool(tools).name, "get_levels")
        self.assertEqual(client.pick_tool(list(reversed(tools))).name, "get_levels")

    def test_accepts_pascal_case_name(self):
        self.assertEqual(client.pick_tool([tool("GetGex"), tool("GetLevels")]).name, "GetLevels")

    def test_missing_levels_tool_raises(self):
        with self.assertRaises(LookupError):
            client.pick_tool([tool("get_gex"), tool("get_historical_levels")])

    def test_symbol_argument_follows_schema(self):
        self.assertEqual(client.symbol_argument(tool("get_levels", ("apiKey", "ticker"))), "ticker")
        self.assertEqual(client.symbol_argument(tool("get_levels", ("apiKey", "symbol"))), "symbol")
        self.assertEqual(client.symbol_argument(SimpleNamespace(name="get_levels", inputSchema=None)), "ticker")
        self.assertEqual(client.symbol_argument(SimpleNamespace(name="get_levels", inputSchema={"properties": None})), "ticker")


class ResultTests(unittest.TestCase):
    def test_result_text_keeps_only_text_parts(self):
        result = SimpleNamespace(
            content=[SimpleNamespace(type="image", data="x"), SimpleNamespace(type="text", text="{}")],
            isError=False,
        )
        self.assertEqual(client.result_text(result), "{}")
        self.assertEqual(client.result_text(SimpleNamespace(content=None, isError=False)), "")

    def test_null_error_field_is_not_an_error(self):
        body = json.dumps(dict(SAMPLE_LEVELS, error=None))
        self.assertFalse(client.is_error(text_result(body), body))

    def test_success_body_is_not_an_error(self):
        body = json.dumps(SAMPLE_LEVELS)
        self.assertFalse(client.is_error(text_result(body), body))

    def test_plain_error_texts_are_errors(self):
        for text in ("invalid_api_key", "API key is invalid", "Error: upstream returned 401", "Forbidden"):
            with self.subTest(text=text):
                self.assertTrue(client.is_error(text_result(text), text))


class RunTests(unittest.TestCase):
    def test_calls_levels_with_key_and_ticker_and_prints_text(self):
        session = FakeSession(
            [tool("get_gex"), tool("get_levels"), tool("get_dex")],
            text_result(json.dumps(SAMPLE_LEVELS)),
        )
        code, out, err = run_fake(session)
        self.assertEqual(code, 0)
        self.assertTrue(session.initialized)
        self.assertEqual(session.calls, [("get_levels", {"apiKey": FAKE_KEY, "ticker": "AAPL"})])
        for name in ("get_gex", "get_levels", "get_dex"):
            self.assertIn(name, out)
        self.assertIn("gamma_flip_status", out)
        self.assertNotIn(FAKE_KEY, out + err)

    def test_uses_symbol_when_schema_says_symbol(self):
        session = FakeSession([tool("get_levels", ("apiKey", "symbol"))], text_result(json.dumps(SAMPLE_LEVELS)))
        self.assertEqual(run_fake(session)[0], 0)
        self.assertEqual(session.calls[0][1], {"apiKey": FAKE_KEY, "symbol": "AAPL"})

    def test_key_echoed_by_server_is_masked(self):
        echoed = dict(SAMPLE_LEVELS, note=f"key {FAKE_KEY}")
        code, out, err = run_fake(FakeSession([tool("get_levels")], text_result(json.dumps(echoed))))
        self.assertEqual(code, 0)
        self.assertNotIn(FAKE_KEY, out + err)
        self.assertIn("***", out)

    def test_error_result_exits_1_with_masked_text(self):
        result = text_result(f"Invalid API key {FAKE_KEY}", is_error=True)
        code, out, err = run_fake(FakeSession([tool("get_levels")], result))
        self.assertEqual(code, 1)
        self.assertIn("Invalid API key", err)
        self.assertNotIn(FAKE_KEY, out + err)

    def test_json_error_body_exits_1(self):
        body = json.dumps({"error": "unauthorized", "message": "Invalid API key"})
        self.assertEqual(run_fake(FakeSession([tool("get_levels")], text_result(body)))[0], 1)

    def test_error_is_found_before_masking(self):
        # A placeholder key such as "error" must not hide the error field once masked.
        body = json.dumps({"error": "unauthorized", "message": "Invalid API key"})
        code, out, err = run_fake(FakeSession([tool("get_levels")], text_result(body)), api_key="error")
        self.assertEqual(code, 1)
        self.assertNotIn('"error"', out + err)

    def test_documented_401_body_exits_1(self):
        # The 401 body shape from api.md: title, status and detail, no error field.
        body = json.dumps({"title": "Unauthorized", "status": 401, "detail": "Invalid API key."})
        code, out, err = run_fake(FakeSession([tool("get_levels")], text_result(body)))
        self.assertEqual(code, 1)
        self.assertIn("Unauthorized", err)
        self.assertEqual(out.count("Unauthorized"), 0)

    def test_status_error_body_exits_1(self):
        body = json.dumps({"status": "ERROR", "message": "Quota exceeded"})
        self.assertEqual(run_fake(FakeSession([tool("get_levels")], text_result(body)))[0], 1)

    def test_snake_case_sdk_fields(self):
        # Newer SDK releases name the fields input_schema and is_error.
        snake_tool = SimpleNamespace(
            name="get_levels", input_schema={"type": "object", "properties": {"apiKey": {}, "symbol": {}}}
        )
        self.assertEqual(client.symbol_argument(snake_tool), "symbol")
        flagged = SimpleNamespace(content=[SimpleNamespace(type="text", text="{}")], is_error=True)
        self.assertEqual(run_fake(FakeSession([snake_tool], flagged))[0], 1)

    def test_plain_auth_text_exits_1(self):
        self.assertEqual(run_fake(FakeSession([tool("get_levels")], text_result("Unauthorized")))[0], 1)

    def test_missing_tool_never_calls_by_position(self):
        session = FakeSession([tool("get_gex"), tool("get_dex")], text_result("{}"))
        with self.assertRaises(LookupError):
            run_fake(session)
        self.assertEqual(session.calls, [])


def fake_mcp_modules(client_name, opened, session, stream_count):
    """Build a stand-in `mcp` package exposing only `client_name` as the streamable HTTP client."""

    @contextlib.asynccontextmanager
    async def streamable(url, *args, **kwargs):
        opened.append((url, args, kwargs))
        yield ("read-stream", "write-stream", lambda: "session-id")[:stream_count]

    class FakeClientSession:
        def __init__(self, read, write):
            session.streams = (read, write)

        async def __aenter__(self):
            return session

        async def __aexit__(self, *exc):
            return False

    mcp = ModuleType("mcp")
    mcp.ClientSession = FakeClientSession
    mcp_client = ModuleType("mcp.client")
    streamable_http = ModuleType("mcp.client.streamable_http")
    setattr(streamable_http, client_name, streamable)
    mcp.client = mcp_client
    mcp_client.streamable_http = streamable_http
    return {"mcp": mcp, "mcp.client": mcp_client, "mcp.client.streamable_http": streamable_http}


class ConnectTests(unittest.TestCase):
    def check_connect(self, client_name, stream_count):
        opened = []
        session = FakeSession([tool("get_levels")], text_result(json.dumps(SAMPLE_LEVELS)))
        out = io.StringIO()
        with mock.patch.dict(sys.modules, fake_mcp_modules(client_name, opened, session, stream_count)):
            with contextlib.redirect_stdout(out):
                code = asyncio.run(client.connect_and_run(FAKE_KEY))
        self.assertEqual(code, 0)
        self.assertEqual(session.streams, ("read-stream", "write-stream"))
        self.assertEqual(len(opened), 1)
        url, args, kwargs = opened[0]
        self.assertEqual(url, "https://lab.flashalpha.com/mcp/gex")
        self.assertNotIn(FAKE_KEY, repr((url, args, kwargs)))
        self.assertEqual(session.calls, [("get_levels", {"apiKey": FAKE_KEY, "ticker": "AAPL"})])
        self.assertNotIn(FAKE_KEY, out.getvalue())

    def test_new_sdk_client_name(self):
        self.check_connect("streamable_http_client", 2)

    def test_older_sdk_client_name(self):
        self.check_connect("streamablehttp_client", 3)


class MainTests(unittest.TestCase):
    def setUp(self):
        self._env = client.os.environ.get("FLASHALPHA_API_KEY")
        self._connect_and_run = client.connect_and_run

    def tearDown(self):
        client.connect_and_run = self._connect_and_run
        if self._env is None:
            client.os.environ.pop("FLASHALPHA_API_KEY", None)
        else:
            client.os.environ["FLASHALPHA_API_KEY"] = self._env

    def run_main(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = client.main()
        return code, out.getvalue(), err.getvalue()

    def test_no_key_exits_1(self):
        client.os.environ.pop("FLASHALPHA_API_KEY", None)
        code, out, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("FLASHALPHA_API_KEY", err)

    def test_transport_error_is_masked_and_unwrapped(self):
        client.os.environ["FLASHALPHA_API_KEY"] = FAKE_KEY

        class TaskGroupError(Exception):
            """Stands in for an exception group (Python 3.10 has no built-in ExceptionGroup)."""

            def __init__(self, exceptions):
                super().__init__("task group")
                self.exceptions = exceptions

        async def failing(api_key):
            raise TaskGroupError([ConnectionError(f"refused for {api_key}")])

        client.connect_and_run = failing
        code, out, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("ConnectionError", err)
        self.assertNotIn(FAKE_KEY, out + err)

    def test_success_returns_0(self):
        client.os.environ["FLASHALPHA_API_KEY"] = FAKE_KEY

        async def fake(api_key):
            return await client.run(FakeSession([tool("get_levels")], text_result(json.dumps(SAMPLE_LEVELS))), api_key)

        client.connect_and_run = fake
        code, out, err = self.run_main()
        self.assertEqual(code, 0)
        self.assertNotIn(FAKE_KEY, out + err)


if __name__ == "__main__":
    unittest.main()
