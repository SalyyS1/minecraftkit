#!/usr/bin/env python3
"""Make the pictures of the front page's island for devices without a graphics card.

Run it again after changing the scenes in site/landing.js or the map in site/pages/home.json:
    python3 scripts/build_site.py OUT && python3 scripts/film_landing.py OUT
Needs Playwright with Chromium. --part 1/4 makes a quarter of them, so four can run side by side.
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENES, STEP, SIZE = 6, 20, (1100, 750)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("site", type=Path, help="folder made by build_site.py")
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "media" / "film")
    parser.add_argument("--part", default="1/1")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    part, parts = map(int, args.part.split("/"))
    args.out.mkdir(parents=True, exist_ok=True)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(args.site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html?film")
        page.wait_for_function("window.landingFrame", timeout=60000)
        for i in range(part - 1, (SCENES - 1) * STEP + 1, parts):
            data = page.evaluate("([p, w, h]) => landingFrame(p, w, h)", [i / STEP, *SIZE])
            (args.out / f"{i:03}.webp").write_bytes(base64.b64decode(data.split(",", 1)[1]))
        browser.close()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
