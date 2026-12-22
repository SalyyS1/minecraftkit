#!/usr/bin/env python3
"""Film every clip of the website's models as small animated pictures, for devices that cannot draw 3D.

    python3 scripts/model_motion.py                    every model of every showcase that has no pictures yet
    python3 scripts/model_motion.py boss_yule --again  one model, new

Reads the `viewer` block of showcase/*/showcase.json (view, sky, clips), writes site/media/motion/<model>/<clip>.webp.
build_site.py finds them there. Needs Playwright with Chromium, and Pillow.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import io
import json
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "media" / "motion"
SIZE, FPS = (480, 270), 15
PAGE = """<!DOCTYPE html><style>html,body,#v{margin:0;width:480px;height:270px;overflow:hidden}canvas{display:block;width:100%;height:100%}</style><div id=v></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">import {Viewer} from '/viewer.js';
window.film=async(item,clip,fps)=>{window.now?.close();const v=window.now=new Viewer(document.getElementById('v'),{...item,capture:true,autoplay:false});
await v.load('/'+item.file);v.setClip(clip);const frames=await v.film({fps,width:480});window.frames=frames;return frames.length};
window.frame=i=>{const f=window.frames[i],c=document.createElement('canvas');c.width=f.width;c.height=f.height;c.getContext('2d').putImageData(f,0,0);return c.toDataURL('image/png')};
window.ready=true</script>"""


def models() -> dict[str, dict]:
    found = {}
    for path in sorted((ROOT / "showcase").glob("*/showcase.json")):
        viewer = json.loads(path.read_text(encoding="utf-8")).get("viewer", {})
        if viewer.get("type") == "model":
            found.update({Path(i["file"]).stem: i for i in viewer["items"] if not i.get("cinema")})
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--again", action="store_true", help="also those that exist")
    args = parser.parse_args()
    known = models()
    if strange := set(args.names) - set(known):
        parser.error(f"unknown: {', '.join(sorted(strange))}; use {', '.join(known)}")
    todo = [(n, c) for n in args.names or known for c in known[n].get("clips", {}) if args.again or not (OUT / n / f"{c}.webp").is_file()]
    if not todo:
        print("nothing to do")
        return 0
    import base64

    from PIL import Image
    from playwright.sync_api import sync_playwright

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            own = {"/film": (PAGE.encode(), "text/html"), "/viewer.js": ((ROOT / "scripts" / "viewer.js").read_bytes(), "text/javascript")}.get(self.path)
            if own is None:
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", own[1])
            self.end_headers()
            self.wfile.write(own[0])

        def log_message(self, *_: object) -> None:
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT / "site")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as play:
        browser = play.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.on("pageerror", lambda error: print("page error:", error))
        page.goto(f"http://127.0.0.1:{server.server_port}/film")
        page.wait_for_function("window.ready", timeout=60000)
        for name, clip in todo:
            count = page.evaluate("a => film(...a)", [known[name], clip, FPS])
            pictures = [Image.open(io.BytesIO(base64.b64decode(page.evaluate("i => frame(i)", i).split(",", 1)[1]))).convert("RGB") for i in range(count)]
            path = OUT / name / f"{clip}.webp"
            path.parent.mkdir(parents=True, exist_ok=True)
            pictures[0].save(path, save_all=True, append_images=pictures[1:], duration=round(1000 / FPS), loop=0, quality=68, method=4)
            print(f"{name}/{clip}: {count} pictures, {path.stat().st_size // 1024} KB", flush=True)
        browser.close()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
