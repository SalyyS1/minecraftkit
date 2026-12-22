"""mckit look: one page and one picture with everything in it, so that the user and the assistant judge the same thing."""
from __future__ import annotations

import base64
import html
import io
import json
import os
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mckit_project import Project, Stop, command, digest, read_json, say, write_json

VIEW = (720, 450)
OVERLAYS = ("low_health", "freeze", "burn", "void", "wipe", "wipe_hex", "vignette", "cinematic")
WORLD = ("circle", "portal", "runes", "shockwave", "shield", "tech")
SHEET_LIMIT = 190_000                                                 # an assistant reads this picture back


def looked(project: Project, state: dict) -> bool:
    file = project.root / "look" / "state.json"
    try:
        return (project.root / "look" / "sheet.jpg").is_file() and json.loads(file.read_text(encoding="utf-8")).get("joined") == state.get("joined") is not None
    except (OSError, ValueError):
        return False


def rgb(text: str) -> tuple:
    return tuple(int(text.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------- pictures of one part
def map_pictures(project: Project, info: dict, out: Path) -> tuple[list, list[str]]:
    import map_builder
    from map_render import Renderer
    m = map_builder.load_schem(project.root / "build" / "map" / "spawn.schem")
    sx, sy, sz = info["marks"]["spawn"]
    yaw = info.get("yaw", 180)
    names = {"top": "From above", "!spawn": "What a player sees on arrival"}
    jobs = []
    for i, view in enumerate(info["views"]):
        text = view.replace("!spawn", f"stand:{sx:g}:{sy:g}:{sz:g}:{yaw:g}:0", 1) if view.startswith("!spawn") else view
        plain = "!spawn" if view.startswith("!spawn") else view.split("!")[0]      # without flags such as !night and !bright
        kind = names.get(plain) or ("From above" if view.startswith("top") else "On the ground" if view.startswith("stand") else "Floor plan" if view.startswith("plan") else "From the air")
        jobs.append((f"map-{i + 1}.jpg", text, kind, view))
    try:
        renderer = Renderer(m, info["tint"] or default_tint(project))
        with ThreadPoolExecutor(3) as pool:                             # the ray caster spends its time in numpy
            images = list(pool.map(lambda j: renderer.picture(j[1], VIEW, rgb(info["sky"])), jobs))
    except (ValueError, IndexError) as e:
        return [], [f"The map views could not be drawn: {e}. Correct VIEWS in map/spawn.py; formats: map_render.py --help"]
    done = []
    for (name, text, kind, view), image in zip(jobs, images):
        image.save(out / name, quality=88)
        done.append({"file": name, "title": kind, "note": view})
    drawing = project.root / "build" / "map" / "plan.png"
    if drawing.is_file():
        from PIL import Image
        Image.open(drawing).convert("RGB").save(out / "map-plan.jpg", quality=88)
        done.append({"file": "map-plan.jpg", "title": "Plan", "note": "PLAN in map/spawn.py; mckit.py plan draws it alone"})
    return done, []


def default_tint(project: Project) -> dict:
    import mckit_themes
    return mckit_themes.of_project(project.theme)["land"]["tint"]


def pack_pictures(project: Project, info: dict, out: Path) -> tuple[list, list[str]]:
    from PIL import Image
    done = []
    for name, title in (("preview.png", "Weapons, armour (front and back), effects frame by frame, buttons, menus"), ("hud.png", "HUD on an empty screen; grey boxes are the vanilla hotbar, hearts and food")):
        file = project.root / "build" / "pack" / name
        if file.is_file():
            Image.open(file).convert("RGB").quantize(255).save(out / f"pack-{name}", optimize=True)
            done.append({"file": f"pack-{name}", "title": title, "note": "", "pixel": True})
    return done, []


def dialog_pictures(project: Project, info: dict, out: Path) -> tuple[list, list[str]]:
    from PIL import Image
    done, folder = [], project.root / "build" / "dialog" / "preview"
    pages = [(lang, page) for lang in info["languages"] for page in info["pages"]]
    for lang, page in pages:
        for suffix, look in (("", "with the pack"), ("-plain", "without the pack")):
            file = folder / lang / f"{page}{suffix}.png"
            if file.is_file():
                name = f"dialog-{lang}-{page.replace('/', '-')}{suffix}.png"
                Image.open(file).convert("RGB").quantize(255).save(out / name, optimize=True)
                done.append({"file": name, "title": page, "note": f"{lang}, {look}", "pixel": True, "plain": bool(suffix), "lang": lang})
    for lang in info["languages"]:
        if (folder / f"escape-{lang}.png").is_file():
            name = f"dialog-{lang}-escape.png"
            Image.open(folder / f"escape-{lang}.png").convert("RGB").quantize(255).save(out / name, optimize=True)
            done.append({"file": name, "title": "Escape menu", "note": f"{lang}, with the pack", "pixel": True, "plain": False, "lang": lang})
    return done, []


def shader_pictures(project: Project, info: dict, out: Path) -> tuple[list, list[str]]:
    """Drawn by the real shader code through the graphics driver. On a computer without one the page says so."""
    from PIL import Image, ImageChops
    import core_shader_kit as s
    try:
        from core_shader_gl import render_glyph
        files = s._pack_files(project.root / "build" / "shader" / "resourcepack")
        have = json.loads(files[s.MANIFEST])["glyphs"]
        done, glow = [], rgb(project.colour("glow"))
        behind = next(iter(sorted((project.root / "look").glob("map-3.jpg"))), None)
        ground = Image.open(behind).convert("RGB").resize((640, 360)) if behind else Image.new("RGB", (640, 360), (96, 128, 112))
        temp = out / "glyph.png"
        for name in (n for n in (*OVERLAYS, *WORLD) if n in have):
            world = name in WORLD
            colour = glow if world or name in s.COLOR_OVERLAYS else (200, 0, 0)
            layers = []
            for back in ((0, 0, 0), (255, 255, 255)):                 # drawn on black and on white: the difference is the transparency
                render_glyph(files, name, temp, colour, 200 if world else 170 if name in s.COLOR_OVERLAYS else 255, background=back)
                layers.append(Image.open(temp).convert("RGB").resize((360, 360) if world else (640, 360), Image.LANCZOS))
            hidden = ImageChops.invert(ImageChops.subtract(layers[1], layers[0]))
            base = Image.new("RGB", layers[0].size, tuple(v // 3 + 20 for v in rgb(project.colour("deep")))) if world else ground
            image = ImageChops.add(layers[0], ImageChops.multiply(base, ImageChops.invert(hidden)))
            image.save(out / f"effect-{name}.jpg", quality=86)
            done.append({"file": f"effect-{name}.jpg", "title": name.replace("_", " "), "note": "world effect" if world else "screen effect", "world": world})
        temp.unlink(missing_ok=True)
        return done, []
    except Exception as e:                                              # noqa: BLE001  every kind of missing graphics driver
        return [], [f"The effects were not drawn, because this computer has no usable OpenGL driver for it ({type(e).__name__}). They are built and can be seen in the game: {command('try')}"]


DRAW = {"map": map_pictures, "pack": pack_pictures, "dialog": dialog_pictures, "shader": shader_pictures}
TITLES = {"game": "In the game", "map": "Map", "pack": "Items, armour, menus, HUD", "dialog": "Dialogs", "shader": "Effects"}


def game_picture(project: Project, out: Path) -> list:
    """The arrival view with the HUD on it: the first thing a player sees."""
    from PIL import Image
    layer, view = project.root / "build" / "pack" / "hud-layer.png", None
    info = project.state()["parts"].get("map", {}).get("result")
    arrival = next((i for i, v in enumerate(info["views"], 1) if v.startswith("!spawn")), None) if info else None
    if arrival:
        view = out / f"map-{arrival}.jpg"
    if not layer.is_file() or not view or not view.is_file():
        return []
    hud = Image.open(layer).convert("RGBA")
    size = (hud.width * 3, hud.height * 3)
    picture = Image.open(view).convert("RGBA")
    ratio = size[0] / size[1]
    high = round(picture.width / ratio)
    picture = picture.crop((0, (picture.height - high) // 2, picture.width, (picture.height + high) // 2)).resize(size, Image.LANCZOS)
    picture.alpha_composite(hud.resize(size, Image.NEAREST))
    picture.convert("RGB").save(out / "game.jpg", quality=88)
    return [{"file": "game.jpg", "title": "Arrival with the HUD", "note": "map and HUD together; hand and item are not drawn"}]


# ---------------------------------------------------------------- the picture and the page
def wrap(text: str, width: int, measure, lines: int = 2) -> list[str]:
    """At most this many lines, cut between words; three dots say that something is missing."""
    out, words = [""], text.split()
    for i, word in enumerate(words):
        longer = f"{out[-1]} {word}".strip()
        if measure(longer) <= width or not out[-1]:
            out[-1] = longer
        elif len(out) < lines:
            out.append(word)
        else:
            while out[-1] and measure(out[-1] + " ...") > width:
                out[-1] = out[-1].rpartition(" ")[0]
            out[-1] += " ..."
            break
    return out


def contact_sheet(project: Project, pictures: dict, out: Path) -> None:
    from PIL import Image, ImageDraw
    wide, gap = 1400, 8
    paper = Image.new("RGB", (wide, 9000), (30, 28, 34))
    draw = ImageDraw.Draw(paper)
    y = gap
    for i, (role, _) in enumerate(project.theme.get("colors", {}).items()):
        for step in range(6):
            draw.rectangle((gap + i * 200 + step * 24, y + 14, gap + i * 200 + step * 24 + 23, y + 34), fill=rgb(project.colour(role, step)))
        draw.text((gap + i * 200, y), role, fill=(235, 230, 220))
    import pack_art as art                                              # its letters know Vietnamese, the ones of Pillow do not
    known = set(art.CHARSET) | {" "}
    title = "".join(c if c in known else "?" for c in f"{project.name}: {project.theme.get('name')}")
    for n, line in enumerate(wrap(title, 196, art.text_width)):
        words = art.write(art.Sprite(art.text_width(line) + 4, art.FONT_ROWS + 4), 1, art.FONT_BODY, line, "paper", 5).image()
        words = words.resize((words.width * 2, words.height * 2), Image.NEAREST)
        paper.paste(words, (1000, y - 4 + 21 * n), words)
    y += 42

    def row(items, across, label=None, high=None):
        nonlocal y
        if not items:
            return
        w = (wide - gap * (across + 1)) // across
        for i in range(0, len(items), across):
            tall = 0
            for j, item in enumerate(items[i:i + across]):
                im = Image.open(out / item["file"]).convert("RGB")
                im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
                paper.paste(im, (gap + j * (w + gap), y + 13))
                draw.text((gap + j * (w + gap), y), f"{item['title']}  {item['note']}"[:w // 6], fill=(235, 230, 220))
                tall = max(tall, im.height)
            y += tall + 13 + gap
    main = project.languages[0]
    row(pictures.get("map", []), 3)
    row(pictures.get("game", []), 2) if not pictures.get("dialog") else row(pictures.get("game", []) + [d for d in pictures["dialog"] if d["title"] == "Escape menu" and d["lang"] == main], 2)
    pages = [d for d in pictures.get("dialog", []) if d["lang"] == main and d["title"] != "Escape menu"]
    row([d for d in pages if not d["plain"]], 3)
    row([d for d in pages if d["plain"]][:4], 4)
    if any("preview" in p["file"] for p in pictures.get("pack", [])):
        im = Image.open(out / "pack-preview.png").convert("RGB")
        columns = slices(im, 3)
        w = min((wide - 4 * gap) // 3, max(c.width for c in columns))
        columns = [c.resize((round(c.width * w / max(q.width for q in columns)), round(c.height * w / max(q.width for q in columns))), Image.LANCZOS) for c in columns]
        for i, c in enumerate(columns):
            paper.paste(c, (gap + i * (w + gap), y))
        y += max(c.height for c in columns) + gap
    row([p for p in pictures.get("shader", []) if not p["world"]], 4)
    row([p for p in pictures.get("shader", []) if p["world"]], 6)
    sheet = paper.crop((0, 0, wide, y))
    for scale, quality in ((1, 85), (1, 72), (1, 60), (.8, 66), (.8, 54), (.65, 60), (.65, 48), (.5, 55), (.4, 50)):
        body = io.BytesIO()
        (sheet if scale == 1 else sheet.resize((round(wide * scale), round(y * scale)), Image.LANCZOS)).save(body, "JPEG", quality=quality, optimize=True)
        if body.tell() <= SHEET_LIMIT:
            break
    (out / "sheet.jpg").write_bytes(body.getvalue())


STYLE = """*{box-sizing:border-box}body{margin:0;background:#1b191f;color:#ece7dd;font:16px/1.5 system-ui,sans-serif}a{color:inherit}
header{padding:28px 24px 20px;border-bottom:4px solid var(--a);background:var(--d)}h1{margin:0 0 4px;font-size:30px}h2{margin:34px 0 4px;font-size:21px}p{margin:0 0 10px;color:#c3bcb0;max-width:75ch}
nav a{margin-right:16px}main{padding:0 24px 60px;max-width:1500px;margin:auto}.ramp{display:inline-flex;margin:10px 18px 0 0;align-items:center;gap:8px;font-size:13px}.ramp i{display:inline-block;width:20px;height:20px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}.grid.wide{grid-template-columns:1fr}.grid.small{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}
figure{margin:0;background:#26232c;border-radius:6px;overflow:hidden}img{display:block;width:100%;height:auto;cursor:zoom-in}.pixel{image-rendering:pixelated}figcaption{padding:7px 10px;font-size:14px}figcaption span{color:#a49c90}
label{margin-right:16px;font-size:14px}.note{background:#3a2f1c;padding:9px 12px;border-radius:6px}.hide{display:none}
dialog{padding:0;border:0;background:none;max-width:98vw;max-height:98vh}dialog::backdrop{background:#000d}dialog img{width:auto;max-width:98vw;max-height:98vh;cursor:zoom-out}"""
SCRIPT = """const z=document.querySelector('dialog'),i=z.querySelector('img');document.querySelectorAll('figure img').forEach(e=>{e.onclick=()=>{i.src=e.src;i.className=e.className;z.showModal()}});i.onclick=()=>z.close();
const f=()=>document.querySelectorAll('[data-lang]').forEach(e=>{const l=document.querySelector('[name=lang]:checked'),p=document.querySelector('[name=plain]:checked').value;e.classList.toggle('hide',(l&&e.dataset.lang!==l.value)||(p!=='both'&&e.dataset.plain!==p))});
document.querySelectorAll('.pick input').forEach(e=>e.onchange=f);if(document.querySelector('.pick'))f()"""


def slices(image, count: int) -> list:
    """A tall picture as columns, cut only through rows that are empty, without the empty right edge."""
    import numpy as np
    a = np.asarray(image).astype(int)
    drawn = np.abs(a - a[-1, -1]).sum(2) > 24
    empty = np.nonzero(~drawn.any(1))[0]
    cuts = [0] + [int(empty[np.abs(empty - image.height * i // count).argmin()]) for i in range(1, count)] + [image.height]
    out = []
    for top, bottom in zip(cuts, cuts[1:]):
        used = np.nonzero(drawn[top:bottom].any(0))[0]
        if len(used):
            out.append(image.crop((0, top, min(image.width, int(used[-1]) + 12), bottom)))
    return out


def page(project: Project, state: dict, pictures: dict, notes: list[str], out: Path) -> None:
    e = html.escape

    def figure(item):
        body = (out / item["file"]).read_bytes()
        kind = "png" if item["file"].endswith("png") else "jpeg"
        more = f' data-lang="{e(item["lang"])}" data-plain="{int(item["plain"])}"' if "lang" in item else ""
        look = ' class="pixel"' if item.get("pixel") else ""
        return f'<figure{more}><img{look} alt="{e(item["title"] + ", " + item["note"])}" src="data:image/{kind};base64,{base64.b64encode(body).decode()}"><figcaption>{e(item["title"])} <span>{e(item["note"])}</span></figcaption></figure>'
    ramps = "".join(f'<span class="ramp">{e(r)}' + "<span>" + "".join(f'<i style="background:{project.colour(r, i)}"></i>' for i in range(6)) + "</span></span>" for r in ("frame", "deep", "accent", "page", "glow"))
    about = {"game": "Drawn offline from the files of the project.", "map": "Shapes, light and shadows are close to the game; textures are average colours with grain.", "pack": "Look at outlines, hand shapes and colours. A weak drawing shows here first.",
             "dialog": "Players who decline the resource pack see the plain version, so it has to work too.", "shader": "Still pictures of moving effects, drawn by the real shader code."}
    sections = []
    for part in ("game", "map", "pack", "dialog", "shader"):
        items = pictures.get(part)
        if not items:
            continue
        pick = ""
        if part == "dialog":
            langs = list(dict.fromkeys(i["lang"] for i in items))
            pick = '<p class="pick">' + ("".join(f'<label><input type="radio" name="lang" value="{e(x)}"{" checked" * (n == 0)}> {e(x)}</label>' for n, x in enumerate(langs)) if len(langs) > 1 else "")
            pick += "".join(f'<label><input type="radio" name="plain" value="{v}"{" checked" * (v == "0")}> {t}</label>' for v, t in (("0", "with the pack"), ("1", "without the pack"), ("both", "both"))) + "</p>"
        grid = "grid wide" if part in ("game", "pack") else "grid small" if part == "shader" else "grid"
        sections.append(f'<h2 id="{part}">{TITLES[part]}</h2><p>{about[part]}</p>{pick}<div class="{grid}">{"".join(map(figure, items))}</div>')
    links = " ".join(f'<a href="#{p}">{TITLES[p]}</a>' for p in ("game", "map", "pack", "dialog", "shader") if pictures.get(p))
    text = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(project.name)}</title>
<style>:root{{--a:{project.colour('accent')};--d:{project.colour('deep', 1)}}}{STYLE}</style>
<header><h1>{e(project.name)}</h1><div>{e(str(project.theme.get('name')))}, Minecraft {e(project.config.get('minecraft', '1.21.11'))}</div>{ramps}<p></p><nav>{links}</nav></header>
<main>{''.join(f'<p class="note">{e(n)}</p>' for n in notes)}{''.join(sections)}</main><dialog><img alt=""></dialog><script>{SCRIPT}</script></html>
"""
    (out / "preview.html").write_text(text, encoding="utf-8", newline="\n")


def open_window(page: Path) -> bool:
    """True only when a browser really took the page."""
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        return webbrowser.open(page.as_uri())
    except (webbrowser.Error, OSError):
        return False


def look(project: Project, state: dict, show: bool = False, only: list[str] | None = None) -> int:
    fresh = not (project.root / "look").is_dir()
    out = project.generated("look")
    try:
        old = {} if fresh else read_json(out / "state.json", "The picture list")
    except (OSError, Stop):                                             # no list yet, or a damaged one: draw again
        old = {}
    pictures, notes, keys = {}, [], {}
    tool = digest(Path(__file__).read_bytes())
    for part in ("map", "pack", "dialog", "shader"):                    # the map first: effects are shown on top of it
        if part not in state["parts"]:
            continue
        keys[part] = digest(state["parts"][part]["key"], tool, state["parts"].get("map", {}).get("key", "") if part == "shader" else "")
        kept = old.get("pictures", {}).get(part)
        reuse = kept is not None and all((out / i["file"]).is_file() for i in kept) and (old.get("keys", {}).get(part) == keys[part] or only is not None and part not in only)
        if reuse:
            pictures[part] = kept
            notes += old.get("notes", {}).get(part, [])
            keys[part] = old["keys"][part]
            continue
        for item in kept or []:
            (out / item["file"]).unlink(missing_ok=True)
        say(f"  drawing {part} ...")
        pictures[part], said = DRAW[part](project, state["parts"][part]["result"], out)
        notes += said
        old.setdefault("notes", {})[part] = said
    pictures["game"] = game_picture(project, out)
    notes += [f"dialog/menu.json: {n}" for n in state["parts"].get("dialog", {}).get("result", {}).get("notes", [])]
    contact_sheet(project, pictures, out)
    page(project, state, pictures, notes, out)
    write_json(out / "state.json", {"joined": state["joined"] if only is None or set(keys) <= set(only) else None, "keys": keys, "pictures": {k: v for k, v in pictures.items() if k != "game"}, "notes": {k: v for k, v in old.get("notes", {}).items() if k in keys}})
    say(f"\nPage:    {out / 'preview.html'}\nPicture: {out / 'sheet.jpg'}")
    for note in notes:
        say(f"Note: {note}")
    if show:
        say("Opened in the browser." if open_window(out / "preview.html") else f"No window could be opened here (no screen or no browser). Send the user the picture {out / 'sheet.jpg'}, or the page as a file.")
    say(f"\nNext: name the weakest thing you see, change it, build and look again. When it is good: {command('check')}")
    return 0
