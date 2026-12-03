"""Regression checks for the unified Minecraft Kit web shell."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
sys.path.insert(0, str(ROOT / "scripts"))


class UnifiedWebShellTests(unittest.TestCase):
    def test_every_explorer_uses_the_local_shell_and_logo(self) -> None:
        for name, page in {
            "showcase.html": "showcase",
            "docs.html": "docs",
            "wiki.html": "wiki",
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
        self.assertNotRegex(shell + styles, r"https?://|innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(")
        for script_name in ("shell.js", "playground.js", "showcase.js", "docs.js"):
            result = subprocess.run(
                ["node", "--check", str(WEB / script_name)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_docs_page_is_bilingual_and_readable_without_js(self) -> None:
        document = (WEB / "docs.html").read_text(encoding="utf-8")
        script = (WEB / "docs.js").read_text(encoding="utf-8")
        styles = (WEB / "docs.css").read_text(encoding="utf-8")
        self.assertIn('href="docs.css"', document)
        self.assertIn('src="docs.js" defer', document)
        self.assertGreater(document.count('lang="en"'), 50)
        self.assertGreater(document.count('lang="vi"'), 50)
        # Only the JS-enabled root hides the inactive language; without JS both stay visible.
        self.assertIn('html.js[data-ui-lang="en"] body [lang="vi"]', styles)
        self.assertIn("localStorage", script)
        self.assertNotRegex(script + styles, r"https?://|innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(")
        shell = (WEB / "shell.js").read_text(encoding="utf-8")
        self.assertIn('href: "docs.html"', shell)

    def test_docs_page_only_names_real_mcp_tools(self) -> None:
        document = (WEB / "docs.html").read_text(encoding="utf-8")
        server = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "scripts").glob("*.py"))
        declared = set(re.findall(r'"name":\s*"(mc_[a-z0-9_]+)"', server))
        mentioned = set(re.findall(r"\bmc_[a-z0-9_]+", document))
        self.assertTrue(mentioned)
        self.assertEqual(set(), mentioned - declared)


    def test_docs_page_sends_live_bot_users_to_a_clone(self) -> None:
        """The release payload excludes bot/, so any bot/ instruction must explain the clone + --root route."""
        import validate_kit  # scripts/ is put on sys.path at module import

        self.assertIn("bot", validate_kit.EXCLUDED_DIRECTORY_NAMES)
        document = (WEB / "docs.html").read_text(encoding="utf-8")
        self.assertIn("git clone https://github.com/SalyyS1/minecraftkit.git", document)
        self.assertIn('"mcp", "--root", "/path/to/minecraftkit"', document)
        for paragraph in re.findall(r"<p lang=\"(?:en|vi)\">(.*?)</p>", document, re.S):
            if "<code>bot/</code>" in paragraph:
                self.assertRegex(paragraph, r"clone", paragraph)


if __name__ == "__main__":
    unittest.main()
