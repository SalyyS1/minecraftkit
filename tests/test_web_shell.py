"""Regression checks for the shared Minecraft Kit web shell and the docs page."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
sys.path.insert(0, str(ROOT / "scripts"))

SHOWCASE_BLOCK = re.compile(r"<!-- showcase:([a-z0-9-]+) -->.*?<!-- /showcase:\1 -->", re.DOTALL)


class UnifiedWebShellTests(unittest.TestCase):
    def test_every_explorer_uses_the_local_shell_and_logo(self) -> None:
        for name, page in {
            "showcase.html": "showcase",
            "ecosystem.html": "ecosystem",
            "index.html": "api",
            "playground.html": "playground",
        }.items():
            document = (WEB / name).read_text(encoding="utf-8")
            self.assertIn('href="shell.css"', document)
            self.assertIn('src="shell.js" defer', document)
            self.assertIn(f'<body data-page="{page}">', document)
        self.assertGreater((WEB / "assets" / "salyyy-minecraft-kit-logo.webp").stat().st_size, 1_000)

    def test_shell_is_local_safe_and_syntax_valid(self) -> None:
        shell = (WEB / "shell.js").read_text(encoding="utf-8")
        styles = (WEB / "shell.css").read_text(encoding="utf-8")
        self.assertIn("localStorage", shell)
        self.assertIn("mk-loader", shell)
        self.assertIn('href: "docs.html"', shell)
        self.assertNotIn("wiki", shell + styles)
        self.assertNotRegex(shell + styles, r"https?://|innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(")
        for script_name in ("shell.js", "playground.js", "showcase.js", "docs.js"):
            result = subprocess.run(
                ["node", "--check", str(WEB / script_name)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)


class DocsPageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document = (WEB / "docs.html").read_text(encoding="utf-8")

    def test_docs_page_is_bilingual_and_readable_without_js(self) -> None:
        script = (WEB / "docs.js").read_text(encoding="utf-8")
        styles = (WEB / "docs.css").read_text(encoding="utf-8")
        self.assertIn('href="docs.css"', self.document)
        self.assertIn('src="docs.js" defer', self.document)
        self.assertIn('<body data-page="docs">', self.document)
        self.assertGreater(self.document.count('lang="en"'), 100)
        self.assertGreater(self.document.count('lang="vi"'), 100)
        # Only the JS-enabled root hides the inactive language; without JS both stay visible.
        self.assertIn('html.js[data-ui-lang="en"] body [lang="vi"]', styles)
        self.assertIn("localStorage", script)
        self.assertNotRegex(script + styles, r"https?://|innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(")
        # The "On this page" list is static HTML, not built by script.
        self.assertRegex(self.document, r'<li data-section="overview"><a href="#overview">')
        # The docs header links to every other page of the site.
        for target in ("showcase.html", "ecosystem.html", "index.html", "playground.html"):
            self.assertIn(f'href="{target}"', self.document)

    def test_docs_page_only_names_real_mcp_tools(self) -> None:
        # Showcase outputs are tool output (they contain keys such as mc_version), so only check the prose.
        prose = SHOWCASE_BLOCK.sub("", self.document)
        server = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "scripts").glob("*.py"))
        declared = set(re.findall(r'"name":\s*"(mc_[a-z0-9_]+)"', server))
        mentioned = set(re.findall(r"\bmc_[a-z0-9_]+", prose))
        self.assertGreater(len(mentioned), 30)
        self.assertEqual(set(), mentioned - declared)

    def test_docs_page_sends_live_bot_users_to_a_clone(self) -> None:
        """The release payload excludes bot/, so any bot/ instruction must explain the clone + --root route."""
        import validate_kit  # scripts/ is put on sys.path at module import

        self.assertIn("bot", validate_kit.EXCLUDED_DIRECTORY_NAMES)
        self.assertIn("git clone https://github.com/SalyyS1/minecraftkit.git", self.document)
        self.assertIn('"mcp", "--root", "/path/to/minecraftkit"', self.document)
        prose = SHOWCASE_BLOCK.sub("", self.document)
        for paragraph in re.findall(r"<p lang=\"(?:en|vi)\">(.*?)</p>", prose, re.S):
            if "<code>bot/</code>" in paragraph:
                self.assertRegex(paragraph, r"clone", paragraph)


class WikiRedirectTests(unittest.TestCase):
    def test_wiki_html_is_a_redirect_stub_to_docs(self) -> None:
        stub = (WEB / "wiki.html").read_text(encoding="utf-8")
        self.assertIn('<meta http-equiv="refresh" content="0; url=docs.html">', stub)
        self.assertIn('<a href="docs.html">docs.html</a>', stub)
        self.assertNotIn("<script", stub)

    def test_old_wiki_sources_are_gone(self) -> None:
        for relative in ("web/wiki-app.js", "web/wiki.css", "web/data/wiki.js", "data/wiki-content.json",
                         "scripts/render_wiki_web.py"):
            self.assertFalse((ROOT / relative).exists(), relative)


if __name__ == "__main__":
    unittest.main()
