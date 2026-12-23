"""Takes the photographs of the site with the kit's own renderer in a headless Chromium. By hand, when the island, a light or a piece is new.
    node site/prepare.mjs WORK things; node site/prepare.mjs WORK camera; python3 site/work/pictures.py WORK [island lights heads things]
Everything seen here is made of own shapes. Needs Pillow and Playwright; site/make.mjs needs neither."""
import base64, functools, http.server, io, json, os, sys, threading
from PIL import Image
from playwright.sync_api import sync_playwright
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); READY = SITE + "/ready/"; IMG = READY + "img/"; WORK = sys.argv[1] + "/camera"; WHAT = sys.argv[2:] or ["island", "lights", "heads", "things"]
MOODS = list(json.load(open(SITE + "/../data/moods.json"))["moods"]); WAIT = ["lighthouse", "noodles", "lanterns", "windmill", "cabin", "tree", "gumball", "shuttle", "knight"]
LIGHT = {"island": "sea-morning", "hearth": "storybook", "sunny": "toy-day", "lantern": "campfire-evening", "neon": "city-sundown", "orbit": "bright-shop"}
HEADS = [("start", "golden", ["lighthouse"], [22, 11.5, 98], [-26, 12, 40], 44), ("account", "village-morning", ["lighthouse"], [-34, 11, 12], [46, 12, -34], 40), ("studio", "blue-hour", ["lighthouse", "noodles"], [60, 10, 66], [10, 9, 40], 40),
    ("players", "sea-morning", ["lighthouse", "noodles"], [-8, 13, 28], [34, 9, -30], 44), ("release", "story-dusk", ["lighthouse"], [-6, 26, 64], [-92, 30, -24], 42), ("learn", "clear-noon", ["lighthouse"], [-70, 34, -6], [40, 2, 30], 46), ("questions", "storybook", ["lighthouse", "cabin"], [-88, 18, 46], [-134, 16, -22], 42),
    ("effects", "show-night", ["lighthouse", "noodles", "lanterns"], [74, 26, 96], [-20, 24, 0], 44), ("checks", "pink-dawn", ["lighthouse"], [84, 14, 30], [20, 10, -24], 42), ("about", "candy-dusk", ["lighthouse", "windmill"], [-60, 40, 110], [-104, 24, -20], 46)]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=WORK)); threading.Thread(target=server.serve_forever, daemon=True).start()
def keep(image, name, quality=76, small=0):
    os.makedirs(os.path.dirname(IMG + name), exist_ok=True); image.save(IMG + name + ".webp", quality=quality, method=6)
    if small: image.resize((small, round(image.height * small / image.width)), Image.LANCZOS).save(IMG + name + "-s.webp", quality=quality - 3, method=6)
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]); page = browser.new_page(); page.set_default_timeout(150000)
    picture = lambda data: Image.open(io.BytesIO(base64.b64decode(data.split(",")[1]))).convert("RGB")
    def world(file, land=None, hidden=()):
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html"); page.wait_for_function("document.documentElement.dataset.ready === 'yes'")
        page.evaluate("async ([file, land, hidden]) => { const moods = await (await fetch('moods.json')).json(); await openWorld(file, land, moods, 2, hidden); }", [file, land, list(hidden)])
    def island(mood, here, eye, look, fov, w, h, clear=False, soft=False):
        return picture(page.evaluate("([mood, here, all, eye, look, fov, w, h, clear, soft]) => { place.soft = soft; for (const n of all) place.show(n, here.includes(n), { quick: true }); place.mood(mood, 0); place.go({ eye, look, fov, aside: soft ? [0.2, -0.02] : undefined, drift: 0 }, 0); place.canvas.width = w; place.canvas.height = h; place.step(0.01); return snap(place.cam, w, h, clear); }", [mood, here, WAIT, eye, look, fov, w, h, clear, soft]))
    if set(WHAT) & {"island", "lights", "heads"}: world("island.world", "island.land", WAIT)
    if "island" in WHAT:
        first = ([92, 24, 82], [-50, 14, -6], 50); keep(island(None, [], *first, 1920, 1080, soft=True), "island", 76, 900); keep(island(None, ["lighthouse"], *first, 1600, 900, soft=True), "island-full")
        island("golden", ["lighthouse", "noodles"], [96, 22, 86], [-44, 17, -6], 46, 1200, 630).save(IMG + "share.jpg", quality=84); keep(island("clear-noon", ["lighthouse", "noodles"], [10, 1500, 10], [10, 0, 9.9], 7.2, 1200, 900, clear=True), "above", 78)
    if "lights" in WHAT:
        colours = {}
        for mood in MOODS:
            i = island(mood, ["lighthouse", "noodles"], [30, 21, 118], [-28, 17, -30], 50, 800, 450); keep(i, "light/" + mood, 74)
            area = lambda a, b, c, d: "#%02x%02x%02x" % i.crop((int(a * 800), int(b * 450), int(c * 800), int(d * 450))).resize((1, 1), Image.BOX).getpixel((0, 0)); colours[mood] = [area(.02, .02, .35, .14), area(.02, .36, .22, .46), area(.03, .62, .2, .8), area(.62, .56, .9, .66)]
        json.dump(colours, open(READY + "lights.json", "w"), indent=1)
    if "heads" in WHAT:
        for name, mood, here, eye, look, fov in HEADS: keep(island(mood, here, eye, look, fov * 600 / 1080 * 1.15, 1920, 600), "head/" + name, 78, 960)
    if "things" in WHAT:
        things = json.load(open(READY + "things.json"))
        for style in LIGHT:
            world(f"things/{style}.world"); page.evaluate("(mood) => place.mood(mood, 0)", LIGHT[style])
            for name, t in things.items():
                if t["style"] == style: keep(picture(page.evaluate("([lo, hi]) => snap(viewOf(lo, hi))", [t["lo"], t["hi"]])).resize((480, 360), Image.LANCZOS), "things/" + name)
    browser.close(); print("taken:", ", ".join(WHAT))
