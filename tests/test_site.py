import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

if not (ROOT / "site").is_dir():
    raise unittest.SkipTest("the website is not part of release archives")

import build_site
from site_markdown import markdown


class MarkdownTest(unittest.TestCase):
    def test_blocks(self):
        out = markdown("# A\n\nText `x|y` **b**\n\n| a | b |\n|---|---|\n| `1|2` | c\\|d |\n\n- one\n  more\n  - inner\n- two\n\n```java\n// hi <b>\n```\n")
        for part in ("<h2", "<code>x|y</code>", "<strong>b</strong>", "<td><code>1|2</code></td><td>c|d</td>", "<li>one more<ul><li>inner</li></ul></li><li>two</li>", '<i class="c">// hi &lt;b&gt;</i>'):
            self.assertIn(part, out)

    def test_html_in_text_is_escaped(self):
        self.assertIn("&lt;script&gt;", markdown("a <script> b"))


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        cls.bad = build_site.build(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_no_broken_local_links(self):
        self.assertEqual(self.bad, [])

    def test_repository_links_name_real_files(self):
        found = set()
        for page in self.out.rglob("*.html"):
            found |= set(re.findall(r'href="https://github\.com/SalyyS1/minecraftkit/(?:blob|tree)/main/([^"#]+)', page.read_text(encoding="utf-8")))
        self.assertTrue(found)
        self.assertEqual([x for x in sorted(found) if not (ROOT / x).exists()], [])

    def test_every_skill_has_a_showcase_with_a_download(self):
        for sid, *_ in build_site.SKILLS:
            with self.subTest(skill=sid):
                data = json.loads(build_site.showcase_file(sid).read_text(encoding="utf-8"))
                self.assertTrue(data["files"])
                self.assertTrue((self.out / f"{sid}.html").is_file() and (self.out / "vi" / f"{sid}.html").is_file())

    def test_both_languages_are_complete(self):
        def walk(node, path):
            if isinstance(node, dict):
                if "en" in node or "vi" in node:
                    self.assertTrue(node.get("en") and node.get("vi"), path)
                    self.assertEqual(type(node["en"]), type(node["vi"]), path)
                    if isinstance(node["en"], list):
                        self.assertEqual(len(node["en"]), len(node["vi"]), path)
                else:
                    for k, v in node.items():
                        walk(v, f"{path}.{k}")
            elif isinstance(node, list):
                for k, v in enumerate(node):
                    walk(v, f"{path}[{k}]")
        for path in [*(ROOT / "showcase").glob("*/showcase.json"), ROOT / "site" / "pages" / "home.json"]:
            walk(json.loads(path.read_text(encoding="utf-8")), path.parent.name)

    def test_front_page_film_is_complete(self):
        # The page shows these pictures wherever 3D is missing, so a gap would freeze the islands there.
        import film_landing
        script = "".join((ROOT / "site" / name).read_text(encoding="utf-8") for name in ("landing-island.js", "landing.js"))
        self.assertIn(f"GROW = {film_landing.GROW}, SWAY = {film_landing.SWAY}, TRIP = {film_landing.TRIP},", script)
        self.assertIn(f"FLAPS = {film_landing.FLAPS},", script)
        self.assertEqual(film_landing.SCENES, len(re.findall(r"^  \{.* yaw: .*halo: ", script, re.M)))
        home = json.loads((ROOT / "site" / "pages" / "home.json").read_text(encoding="utf-8"))
        self.assertEqual(tuple(home["seasons"]), film_landing.SEASONS)
        wanted = {f"{job[0]}/{job[1]}.avif" for job in film_landing.jobs()}
        film = ROOT / "site" / "media" / "film"
        self.assertEqual(wanted, {p.relative_to(film).as_posix() for p in film.rglob("*.*")})


if __name__ == "__main__":
    unittest.main()
