"""Pictures of a map without starting Minecraft.

    python map_shots.py spawn.schem out.jpg 35:28 215:20:1.4 top stand:0:41:-20:0:5 "plan:64" "30:35!cut=70"

A .schem file is drawn offline by map_render.py (numpy only): see `python map_render.py --help` for all views and flags.
A .bin file (Map.save_preview) is drawn by the web viewer instead, to check what visitors of a site will see; that needs a
clone of the repository and Playwright with Chromium, and knows orbit, `top` and `stand` views only.
"""

from __future__ import annotations

import argparse
import base64
import functools
import http.server
import io
import json
import sys
import threading
from pathlib import Path

from PIL import Image, ImageDraw

SITE = Path(__file__).resolve().parents[1] / "site"
PAGE = """<!DOCTYPE html><style>html,body,#v{margin:0;width:100%;height:100%;overflow:hidden}canvas{display:block;width:100%;height:100%}</style><div id=v></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">import {MapViewer} from '/mapview.js';import * as T from 'three';
const v=new MapViewer(document.getElementById('v'),{capture:true,...OPTIONS});v.controls.enableDamping=false;v.controls.maxPolarAngle=Math.PI;
v.load('/map.bin').then(()=>{window.viewer=v},e=>{window.failed=String(e)});
window.shot=(k,n)=>{if(k==='stand')v.stand(...n);else v.look(n[0],n[1],n[2]||1,n.length>5?new T.Vector3(n[3],n[4],n[5]):v.center);v.draw();return v.renderer.domElement.toDataURL('image/jpeg',.92)}</script>"""


def main() -> None:
    if any(a.endswith(".schem") for a in sys.argv[1:2]):
        import map_render
        return map_render.main()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("map", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("views", nargs="+")
    parser.add_argument("--size", default="800x500")
    parser.add_argument("--sky", default="#cfe6f5")
    args = parser.parse_args()
    if not (SITE / "mapview.js").is_file():
        parser.error("the web viewer is not part of an installed kit; give the .schem file instead, it is drawn offline")
    from playwright.sync_api import sync_playwright

    width, height = (int(n) for n in args.size.split("x"))
    pages = {"/": (PAGE.replace("OPTIONS", json.dumps({"sky": args.sky})).encode(), "text/html"), "/map.bin": (args.map.read_bytes(), "application/octet-stream")}

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path not in pages:
                return super().do_GET()
            body, kind = pages[self.path]
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tiles = []
    with sync_playwright() as play:
        browser = play.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_function("window.viewer||window.failed", timeout=60000)
        if failed := page.evaluate("window.failed"):
            raise SystemExit(failed)
        for view in args.views:
            kind, numbers = ("stand", view.split(":")[1:]) if view.startswith("stand:") else ("orbit", "0:89.9".split(":") if view == "top" else view.split(":"))
            data = page.evaluate("a=>shot(...a)", [kind, [float(n) for n in numbers]])
            tile = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1]))).convert("RGB")
            if len(args.views) > 1:
                ImageDraw.Draw(tile).text((6, 6), view, fill=(200, 30, 60))
            tiles.append(tile)
        browser.close()
    server.shutdown()
    columns = min(len(tiles), 2)
    sheet = Image.new("RGB", (width * columns, height * -(-len(tiles) // columns)))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (i % columns * width, i // columns * height))
    sheet.save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()
