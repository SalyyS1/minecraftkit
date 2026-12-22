#!/usr/bin/env python3
"""Make the pictures of the front page's islands and dragon for devices without a graphics card.

Run it again after changing the scenes in site/landing.js or the map in site/pages/home.json:
    python3 scripts/build_site.py OUT && python3 scripts/film_landing.py OUT
Needs Playwright with Chromium, and Pillow. --part 1/6 makes a sixth of them, so six can run side by side.
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import io
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEASONS, SCENES = ("spring", "summer", "autumn", "winter"), 6
GROW, SWAY, TRIP, FLAPS = 24, 30, 16, 24            # as in site/landing-island.js and site/landing.js
SIZE = (1100, 750)

DRAGON = """async ([i, n]) => {
  const THREE = await import('three'), { buildModel, pose } = await import('./viewer.js');
  if (!window.dragon) {
    const model = await buildModel(await (await fetch('models/rong_ly.bbmodel')).json());
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }), scene = new THREE.Scene();
    renderer.setSize(1100, 750, false);
    scene.add(model.root, new THREE.HemisphereLight('#fff6e0', '#4a5a70', 2.6));
    const sun = new THREE.DirectionalLight('#fff0d0', 2.4);
    sun.position.set(-40, 90, 60);
    scene.add(sun);
    const clip = model.clips.find(c => c.name === 'fly'), box = new THREE.Box3(), at = new THREE.Vector3(), size = new THREE.Vector3();
    for (let k = 0; k < 8; k++) { pose(model, clip, clip.length * k / 8); model.root.updateMatrixWorld(true); box.expandByObject(model.root, true); }
    box.getCenter(at); box.getSize(size);
    const camera = new THREE.PerspectiveCamera(30, 1100 / 750, 1, 6000), dist = Math.max(size.x, size.z) * 1.45;
    camera.position.set(at.x + dist * SIDE, at.y + dist * 0.16, at.z + dist * 0.35);
    camera.lookAt(at);
    window.dragon = { model, clip, renderer, scene, camera };
  }
  const { model, clip, renderer, scene, camera } = window.dragon;
  pose(model, clip, clip.length * i / n);
  renderer.render(scene, camera);
  return renderer.domElement.toDataURL('image/webp', 0.95);
}""".replace("SIDE", "-1")


def jobs() -> list[tuple]:
    out = []
    for season in SEASONS:
        out += [(season, f"g{i:02}", 0, i / GROW, 0) for i in range(GROW + 1)]
        out += [(season, f"s{i:02}", 0, 1, i / SWAY * 2 - 1) for i in range(SWAY + 1)]
        out += [(season, f"t{i:02}", i / TRIP, 1, 0) for i in range((SCENES - 1) * TRIP + 1)]
    return out + [("dragon", f"{i:02}", i) for i in range(FLAPS)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("site", type=Path, help="folder made by build_site.py")
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "media" / "film")
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--only", nargs="*", help="names such as spring/t40 or dragon/00")
    args = parser.parse_args()
    from PIL import Image
    from playwright.sync_api import sync_playwright
    part, parts = map(int, args.part.split("/"))
    todo = jobs()
    todo = todo[len(todo) * (part - 1) // parts:len(todo) * part // parts]
    if args.only:
        todo = [j for j in jobs() if f"{j[0]}/{j[1]}" in args.only]

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(args.site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html?film")
        page.wait_for_function("!!window.landingFrame", timeout=60000)
        for season, name, *view in todo:
            data = page.evaluate(DRAGON, [view[0], FLAPS]) if season == "dragon" else \
                page.evaluate("a => landingFrame(...a)", [season, *view, *SIZE])
            path = args.out / season / f"{name}.avif"
            path.parent.mkdir(parents=True, exist_ok=True)
            picture = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1])))
            picture.resize((960, 654), Image.LANCZOS).save(path, quality=50, speed=7)
        browser.close()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
