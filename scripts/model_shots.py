"""Render .bbmodel stills or video with the same viewer the website uses.

    python model_shots.py model.bbmodel out.png idle:0:35:14 attack:0.4:90:10      # clip:time:yaw:pitch[:zoom]; clip "rest" = no animation
    python model_shots.py film.bbmodel out.png film:0 film:2.5 --cinema            # in-model camera
    python model_shots.py film.bbmodel out.mp4 --clip film --cinema --fps 24

Yaw 0 looks at the front (north). Needs Playwright with Chromium, and ffmpeg for video.
"""

from __future__ import annotations

import argparse
import base64
import functools
import http.server
import io
import json
import subprocess
import threading
from pathlib import Path

from PIL import Image, ImageDraw

SITE = Path(__file__).resolve().parents[1] / "site"
PAGE = """<!DOCTYPE html><style>html,body,#v{margin:0;width:100%;height:100%;overflow:hidden}canvas{display:block;width:100%;height:100%}</style><div id=v></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">import {Viewer} from '/viewer.js';
const o=OPTIONS;const v=new Viewer(document.getElementById('v'),{...o,capture:true,autoplay:false});
v.load('/model.bbmodel').then(()=>{window.viewer=v},e=>{window.failed=String(e)});
window.shot=(clip,t,yaw,pitch,zoom)=>{const c=v.model.clips.find(c=>c.name===clip);if(clip&&clip!=='rest'&&!c)throw new Error('no clip '+clip);v.clip=c||null;
if(!o.cinema)v.fit(yaw,pitch,zoom);
v.controls.enableDamping=false;v.seek(t);return v.renderer.domElement.toDataURL('image/jpeg',.93)}</script>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("views", nargs="*")
    parser.add_argument("--clip", help="clip to film when the output is .mp4 or .webm")
    parser.add_argument("--fit", help="clip used to frame the camera (default: first)")
    parser.add_argument("--view", default="35:14:1", help="yaw:pitch:zoom for video")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--size", default="480x480")
    parser.add_argument("--cinema", action="store_true")
    parser.add_argument("--sky", default="#1b1d29")
    parser.add_argument("--ground", default="#262a3a")
    args = parser.parse_args()
    if not (SITE / "viewer.js").is_file():
        parser.error("site/viewer.js is missing; run this from a clone of the repository")
    from playwright.sync_api import sync_playwright

    width, height = (int(n) for n in args.size.split("x"))
    options = {"cinema": args.cinema, "sky": args.sky, "ground": args.ground, "clip": args.fit or args.clip}
    page_html, model = PAGE.replace("OPTIONS", json.dumps(options)).encode(), args.model.read_bytes()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            content = {"/": (page_html, "text/html"), "/model.bbmodel": (model, "application/json")}.get(self.path)
            if content is None:
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", content[1])
            self.send_header("Content-Length", str(len(content[0])))
            self.end_headers()
            self.wfile.write(content[0])

        def log_message(self, *_: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as play:
        browser = play.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": width, "height": height})
        page.on("pageerror", lambda error: print("page error:", error))
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_function("window.viewer||window.failed", timeout=60000)
        if failed := page.evaluate("window.failed"):
            raise SystemExit(failed)

        def shot(clip: str, *numbers: float) -> bytes:
            return base64.b64decode(page.evaluate("a=>shot(...a)", [clip, *numbers]).split(",", 1)[1])

        if args.out.suffix in {".mp4", ".webm"}:
            length = page.evaluate("n=>viewer.model.clips.find(c=>c.name===n).length", args.clip)
            yaw, pitch, zoom = (float(n) for n in args.view.split(":"))
            codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart"] if args.out.suffix == ".mp4" else ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0"]
            film = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(args.fps), "-i", "-", *codec, str(args.out)], stdin=subprocess.PIPE)
            for i in range(round(length * args.fps)):
                film.stdin.write(shot(args.clip, i / args.fps, yaw, pitch, zoom))
            film.stdin.close()
            if film.wait():
                raise SystemExit("ffmpeg failed")
        else:
            tiles = []
            for view in args.views:
                clip, *rest = view.split(":")
                numbers = [float(n) for n in rest] + [0, 35, 14, 1][len(rest):]
                tile = Image.open(io.BytesIO(shot(clip, *numbers))).convert("RGB")
                if len(args.views) > 1:
                    ImageDraw.Draw(tile).text((6, 6), view, fill=(255, 90, 120))
                tiles.append(tile)
            columns = min(len(tiles), 3 if width > height or len(tiles) in {3, 5, 6} else 4)
            sheet = Image.new("RGB", (width * columns, height * -(-len(tiles) // columns)))
            for i, tile in enumerate(tiles):
                sheet.paste(tile, (i % columns * width, i // columns * height))
            sheet.save(args.out)
        browser.close()
    server.shutdown()
    print(args.out)


if __name__ == "__main__":
    main()
