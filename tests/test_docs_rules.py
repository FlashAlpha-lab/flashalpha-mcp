"""Offline checks that the published docs and metadata follow the house rules.

Standard library only. Nothing here opens a network connection or needs an API key.

Run: python -m unittest discover -s tests -v
"""

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.8.2"
EM_DASH = chr(0x2014)
SERVER = "https://lab.flashalpha.com"

# The four files MCP directories and AI answers quote first.
RULE_FILES = ("README.md", "llms.txt", "server.json", "mcp.json")
# Prose files that must carry no em dash either.
PROSE_FILES = RULE_FILES + ("AGENTS.md", "CHANGELOG.md", "docs/sell-window.md", "docs/api.md")

# Built from parts so this file does not itself contain the words it forbids.
FORBIDDEN_WORDS = ("pre" + "computed", "pre-" + "computed", "cach" + "ed")

PERSONAS = ("gex", "directional", "premium", "spreads", "0dte", "swing", "volarb", "quant", "earnings", "flow", "screener")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n")


class EmDashTests(unittest.TestCase):
    def test_rule_files_have_no_em_dash(self):
        for name in RULE_FILES:
            with self.subTest(file=name):
                self.assertNotIn(EM_DASH, read(name))

    def test_prose_files_have_no_em_dash(self):
        for name in PROSE_FILES:
            with self.subTest(file=name):
                self.assertNotIn(EM_DASH, read(name))

    def test_examples_have_no_em_dash(self):
        for path in sorted((ROOT / "examples").iterdir()):
            if path.suffix in (".py", ".json"):
                with self.subTest(file=path.name):
                    self.assertNotIn(EM_DASH, read(f"examples/{path.name}"))

    def test_readme_heading(self):
        first_line = read("README.md").split("\n", 1)[0]
        self.assertEqual(first_line, "# FlashAlpha MCP Server - Real-Time Options Analytics for AI Assistants")

    def test_no_list_item_made_from_a_broken_sentence(self):
        # A replaced dash at the start of a wrapped line would turn the rest of a sentence
        # into a list item. A real list item follows a blank line, another item, an indented
        # continuation line, or a line that introduces it with a colon.
        for name in ("README.md", "llms.txt", "AGENTS.md", "docs/sell-window.md"):
            lines = read(name).split("\n")
            for number, line in enumerate(lines[1:], start=2):
                if not line.startswith("- "):
                    continue
                before = lines[number - 2]
                ok = (
                    not before.strip()
                    or before.startswith(("- ", " ", "#", "|"))
                    or before.rstrip().endswith(":")
                )
                with self.subTest(file=name, line=number):
                    self.assertTrue(ok, f"{name}:{number} starts with '- ' after: {before!r}")


class WordingTests(unittest.TestCase):
    def test_no_forbidden_words(self):
        for name in RULE_FILES + ("AGENTS.md", "docs/sell-window.md"):
            text = read(name).lower()
            for word in FORBIDDEN_WORDS:
                with self.subTest(file=name, word=word):
                    self.assertNotIn(word, text)

    def test_no_dollar_prices(self):
        for name in ("README.md", "llms.txt", "AGENTS.md", "docs/sell-window.md"):
            with self.subTest(file=name):
                self.assertIsNone(re.search(r"\$\s?\d", read(name)))

    def test_no_backtest_figures_left(self):
        # 1.8.2 moved the sell-window backtest figures to the backtest article.
        for name in ("README.md", "llms.txt", "AGENTS.md", "docs/sell-window.md"):
            text = read(name)
            for figure in ("73%", "53%", "3.8 times", "trades to place"):
                with self.subTest(file=name, figure=figure):
                    self.assertNotIn(figure, text)

    def test_sample_calls_use_placeholder_key(self):
        readme = read("README.md")
        self.assertNotIn("fa_your_key_here", readme)
        self.assertIn('"apiKey": "YOUR_API_KEY"', readme)


class MetadataTests(unittest.TestCase):
    def test_server_json(self):
        server = json.loads(read("server.json"))
        self.assertEqual(server["name"], "com.flashalpha/mcp")
        self.assertEqual(server["version"], VERSION)
        self.assertNotIn(EM_DASH, server["description"])
        self.assertLessEqual(len(server["description"]), 100)
        urls = [remote["url"] for remote in server["remotes"]]
        self.assertEqual(urls[:2], [SERVER + "/mcp", SERVER + "/mcp-oauth"])
        # The host is escaped at run time, so the pattern stays a plain FlashAlpha URL in this file.
        pattern = "^" + re.escape(SERVER) + r"/mcp(-oauth)?(/[a-z0-9]+)?$"
        for url in urls:
            self.assertRegex(url, pattern)

    def test_mcp_json(self):
        config = json.loads(read("mcp.json"))
        self.assertEqual(config["mcpServers"]["flashalpha"]["url"], "https://lab.flashalpha.com/mcp-oauth")

    def test_changelog_has_this_version(self):
        self.assertIn(f"## {VERSION} - ", read("CHANGELOG.md"))


class ExampleKeyTests(unittest.TestCase):
    """The older requests-based examples print server text only through mask()."""

    # Names that hold text from the server or an exception, which could echo the key.
    SERVER_TEXT = {"exc", "err", "text", "res"}

    def check_prints_are_masked(self, name, maskers=("mask",)):
        tree = ast.parse(read(f"examples/{name}"))
        functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        for masker in maskers:
            self.assertIn(masker, functions)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print"):
                continue
            for arg in node.args:
                names = {n.id for n in ast.walk(arg) if isinstance(n, ast.Name)}
                if names & self.SERVER_TEXT:
                    with self.subTest(file=name, line=node.lineno):
                        self.assertIsInstance(arg, ast.Call)
                        self.assertIn(getattr(arg.func, "id", None), maskers)

    def test_test_mcp_tools_masks_key(self):
        self.check_prints_are_masked("test_mcp_tools.py")
        # The success preview is cut from the masked text, so a key cannot be half-printed.
        self.assertIn("preview = mask(text, api_key)[:120]", read("examples/test_mcp_tools.py"))

    def test_strategy_example_masks_key(self):
        self.check_prints_are_masked("strategy_earnings_structures.py", maskers=("mask", "preview"))
        source = read("examples/strategy_earnings_structures.py")
        # The raw result is masked before it is cut to 600 characters, so a key cannot be half-printed.
        self.assertIn("return mask(json.dumps(result), api_key)[:600]", source)
        self.assertNotIn("json.dumps(res)[:600]", source)
        self.assertNotIn("json.dumps(result)[:600]", source)

    def test_examples_read_key_only_from_env(self):
        # A key on the command line shows in process listings and shell history.
        for name in ("test_mcp_tools.py", "strategy_earnings_structures.py", "python_mcp_client.py"):
            source = read(f"examples/{name}")
            with self.subTest(file=name):
                self.assertNotIn("sys.argv", source)
                self.assertNotIn(f"{name} YOUR_API_KEY", source)
                self.assertIn('os.environ.get("FLASHALPHA_API_KEY"', source)


class UnchangedTests(unittest.TestCase):
    def test_persona_urls_kept(self):
        readme = read("README.md")
        for persona in PERSONAS:
            with self.subTest(persona=persona):
                self.assertIn(f"`https://lab.flashalpha.com/mcp/{persona}`", readme)
                self.assertIn(f"`https://lab.flashalpha.com/mcp-oauth/{persona}`", readme)

    def test_tool_catalog_count_kept(self):
        readme = read("README.md")
        self.assertIn("## Tool Catalog (78 tools)", readme)
        for name in ("get_gex", "get_levels", "get_strategy", "get_historical_coverage", "post_screener"):
            with self.subTest(tool=name):
                self.assertIn(f"`{name}`", readme)


if __name__ == "__main__":
    unittest.main()
