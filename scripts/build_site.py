#!/usr/bin/env python3
"""Build the MCKit website into a folder:  python scripts/build_site.py OUT [--serve PORT]

English pages go to OUT/, Vietnamese pages to OUT/vi/. Every skill page is made from
showcase/<id>/showcase.json (text, downloads, pictures) and the skill's guide in references/.
Only the standard library is needed.
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import re
import shutil
import zipfile
from pathlib import Path

import pixel_font  # noqa: E402
from site_markdown import code, inline, markdown

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
REPO = "https://github.com/SalyyS1/minecraftkit"
URL = "https://salyys1.github.io/minecraftkit/"
E = html.escape

# id, season, guide files, short name
GROUPS = [
    ({"en": "Worlds and art", "vi": "Thế giới và mỹ thuật"}, [
        ("map", "spring", ["map-building.md", "map-detailing.md", "map-types.md"], {"en": "Maps", "vi": "Map"}),
        ("wild", "summer", ["wild-structures.md"], {"en": "Wild structures", "vi": "Công trình hoang dã"}),
        ("sky", "winter", ["living-sky.md"], {"en": "Living sky", "vi": "Bầu trời sống"}),
        ("shader", "winter", ["core-shader-effects.md", "shaders-and-rendering.md"], {"en": "Shaders", "vi": "Shader"}),
        ("hud", "spring", ["minimap-waypoints-wardrobe.md"], {"en": "Minimap and wardrobe", "vi": "Minimap và tủ đồ"}),
        ("model", "autumn", ["model-craft-playbook.md", "models-and-animation.md"], {"en": "Models", "vi": "Model"}),
        ("interface", "autumn", [], {"en": "Pixel interface", "vi": "Giao diện pixel"}),
        ("font", "autumn", [], {"en": "Pixel font", "vi": "Font pixel"}),
        ("kills", "summer", [], {"en": "Kill effects", "vi": "Kill effect"}),
        ("hands", "autumn", ["weapons-in-hand-and-crates.md"], {"en": "Weapons and crates", "vi": "Vũ khí và rương"}),
        ("cutscene", "spring", ["cutscenes.md"], {"en": "Cutscenes", "vi": "Cutscene"}),
        ("cast", "winter", [], {"en": "NPCs and furniture", "vi": "NPC và nội thất"}),
        ("bosses", "winter", [], {"en": "Bosses", "vi": "Boss"}),
        ("pack", "summer", ["gui-hud-and-vfx.md", "resource-and-data-packs.md"], {"en": "Packs", "vi": "Resource pack"})]),
    ({"en": "Gameplay", "vi": "Lối chơi"}, [
        ("rpg", "autumn", ["rpg-feature-design.md"], {"en": "RPG", "vi": "RPG"}),
        ("dialog", "spring", ["dialog-skins.md", "dialogs-and-client-actions.md"], {"en": "Dialogs", "vi": "Dialog"}),
        ("mythic", "autumn", ["mythic-suite.md"], {"en": "MythicMobs family", "vi": "Bộ MythicMobs"}),
        ("build", "summer", ["plugin-build-and-shipping.md", "kotlin-java-gradle.md", "database-config-and-runtime.md", "release-publishing-checklist.md"], {"en": "Plugin builds", "vi": "Build plugin"})]),
    ({"en": "Engine", "vi": "Lõi kỹ thuật"}, [
        ("core", "spring", ["core-platforms-and-versions.md"], {"en": "Platforms", "vi": "Nền tảng"}),
        ("minestom", "spring", ["minestom.md"], {"en": "Minestom games", "vi": "Game Minestom"}),
        ("client", "summer", ["client-and-projection.md"], {"en": "Client view", "vi": "Hiển thị client"}),
        ("protocol", "winter", ["packets-and-protocols.md"], {"en": "Packets", "vi": "Packet"}),
        ("nms", "autumn", ["nms-and-mappings.md"], {"en": "NMS", "vi": "NMS"})]),
    ({"en": "Testing and hosting", "vi": "Kiểm thử và vận hành"}, [
        ("server", "autumn", ["server-from-zero.md"], {"en": "Server from zero", "vi": "Dựng server từ đầu"}),
        ("player", "spring", ["player-with-a-mind.md"], {"en": "Test player", "vi": "Người chơi thử"}),
        ("eyes", "summer", ["ai-test-client.md"], {"en": "AI test client", "vi": "Client cho AI"}),
        ("bot", "spring", ["autonomous-bot-qa.md"], {"en": "Test bots", "vi": "Bot kiểm thử"}),
        ("qa", "summer", ["end-to-end-qa-pipeline.md"], {"en": "QA reports", "vi": "Báo cáo QA"}),
        ("ops", "winter", ["hosting-vps-sftp-ops.md"], {"en": "Server ops", "vi": "Vận hành server"}),
        ("suite", "autumn", ["unified-salyvn-toolchain.md"], {"en": "Tool suite", "vi": "Bộ công cụ"})]),
]
SKILLS = [s for _, group in GROUPS for s in group]
WITH_PACKS = {"cast", "cutscene", "dialog", "font", "hands", "hud", "interface", "kill-effects", "map", "pack", "shader", "sky", "wild"}     # pages whose downloads hold packs: one file for 1.21.11, 26.3 and 26.4.1
SEASONS = {"spring": {"en": "Spring", "vi": "Xuân"}, "summer": {"en": "Summer", "vi": "Hạ"}, "autumn": {"en": "Autumn", "vi": "Thu"}, "winter": {"en": "Winter", "vi": "Đông"}}
T = {
    "en": dict(start="Get started", showcase="Showcase", tools="Tools", other="Tiếng Việt", menu="Menu", download="Download", source="View the source", prompt="The request", what="What it is", install="Install", how="How it works",
               tested="Tested", limits="Limits", guide="The guide your assistant reads", copy="Copy", copied="Copied", drag="Drag to turn it.", footer="Built by SalyVn. Free with credit, also on servers that earn money. Do not sell the files. Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.", license="License", core="Used most", guide_note="", next="Next", prev="Previous",
               skip="Skip to content", season="Season", loading="Loading…", fail="This browser cannot show 3D.", play="Play", pause="Pause", more="Zoom in", less="Zoom out", gif="Save this clip as a GIF", second="Skills in the second form", flat="This device shows recorded clips instead of 3D.", all="Every item is a real file you can download, install and change.",
               only="Made for Minecraft 1.21.11, 26.3 and 26.4.1: one file for all three. On 26.1 and 26.2 menus and items work, drawn effects are missing."),
    "vi": dict(start="Bắt đầu", showcase="Showcase", tools="Công cụ", other="English", menu="Menu", download="Tải về", source="Xem mã nguồn", prompt="Câu yêu cầu", what="Đây là gì", install="Cài đặt", how="Cách hoạt động",
               tested="Đã kiểm thử", limits="Giới hạn", guide="Cẩm nang mà trợ lý AI sẽ đọc", copy="Chép", copied="Đã chép", drag="Kéo để xoay.", footer="SalyVn thực hiện. Miễn phí khi ghi nguồn, dùng được cả trên server có kiếm tiền. Không được bán lại file. Không phải sản phẩm Minecraft chính thức, không được Mojang hay Microsoft phê duyệt và không liên kết với họ.", license="Giấy phép", core="Hay dùng nhất", guide_note="Cẩm nang viết bằng tiếng Anh vì đây là file gốc mà trợ lý AI đọc.", next="Tiếp", prev="Trước",
               skip="Tới nội dung", season="Mùa", loading="Đang tải…", fail="Trình duyệt này không hiển thị được 3D.", play="Phát", pause="Dừng", more="Phóng to", less="Thu nhỏ", gif="Tải clip này dạng GIF", second="Skill ở hình thái hai", flat="Máy này không vẽ được 3D nên đang xem bản quay sẵn.", all="Món nào cũng là file thật: tải về, cài và chỉnh sửa thoải mái.",
               only="Dùng được cho Minecraft 1.21.11, 26.3 và 26.4.1, một file cho cả ba. Ở 26.1 và 26.2 thì menu và vật phẩm vẫn chạy, chỉ thiếu các hiệu ứng vẽ."),
}
FONTS = "https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,600;0,700;1,400&amp;family=JetBrains+Mono&amp;display=swap"
LICENSE_NOTE = """MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit

Free to use, change and share, also on servers that earn money, under two conditions:
1. Keep this credit where people can find it.
2. Do not sell these files, changed or unchanged, alone or inside a paid product.
Selling items, models or ranks inside your own server is fine.

Full terms: LICENSE (code) and LICENSE-ASSETS (maps, art, texts) at the address above.
Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
"""
# "build" is a name that ignore rules and tools treat as generated output
FOLDERS = {"build": "paper-plugin-template", "kills": "kill-effects"}
MEDIA = {"build": "template"}
THREE = {"imports": {"three": "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.min.js", "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}
# Runs before the first paint: pick the season (by month unless chosen) and send Vietnamese visitors to their pages once.
BOOT = """const d=document.documentElement;let s,l;try{s=localStorage.mckSeason;l=localStorage.mckLang}catch(e){}
if(!d.hasAttribute('data-fixed'))d.dataset.season=['spring','summer','autumn','winter'].includes(s)?s:['spring','summer','autumn','winter'][Math.floor(((new Date().getMonth()+10)%12)/3)];
if(d.lang==='en'&&!l&&/^vi/i.test(navigator.language)&&!navigator.webdriver){try{localStorage.mckLang='vi'}catch(e){}location.replace('vi/'+(location.pathname.split('/').pop()||'index.html')+location.hash)}"""


def link(target: str) -> str:
    """Where a link inside a guide should lead on the website."""
    if target.startswith(("http://", "https://", "#", "mailto:")):
        return target
    if target.startswith("media/"):
        return "@UP@" + target                                               # simple() knows how deep its page lies
    path = target.split("#")[0]
    name = path.split("/")[-1]
    if "/" not in path and name.endswith(".html"):
        return target
    page = next((sid for sid, _, guides, _ in SKILLS if name in guides), None)
    if page:
        return f"{page}.html"
    folder = "references/" if "/" not in path and (ROOT / "references" / name).is_file() else ""
    return f"{REPO}/blob/main/{folder}{target.lstrip('./')}"


def md(text: str, shift: int = 1) -> str:
    return markdown(text, link, shift)


def say_inline(text: str) -> str:
    return inline(text, link)


# The pixel letters are wide, so phone headings break often. These pairs are one word to a Vietnamese reader.
PAIRS = re.compile(r"\b(bầu trời|bị mèo|bố cục|cả server|căn phòng|cắt cảnh|chiếc rương|chính bạn|con rồng|công trình|của bạn|dân làng|Giáng Sinh|giao diện|không cần|kiểm thử|kill effect|máy chủ|người chơi|nhân vật|phong cách|"
                   r"sống động|sơ đồ|tài nguyên|thành trì|theo mùa|thế giới|tiếng Việt|tính năng|trò chơi|tủ đồ|vận hành|vũ khí)\b", re.I)


def head(text: str) -> str:
    """A heading: escaped, and never broken inside a Vietnamese word of two syllables."""
    return PAIRS.sub(lambda m: m[0].replace(" ", "\u00a0"), E(text))


def size_of(name: str) -> str:
    path = SITE / name
    if not path.is_file():
        return ""
    n = path.stat().st_size
    return f"{n / 1048576:.1f} MB" if n > 900_000 else f"{max(1, round(n / 1024))} KB"


class Page:
    def __init__(self, lang: str):
        self.l, self.t = lang, T[lang]
        self.up = "../" if lang == "vi" else ""

    def say(self, value) -> str:
        return (value.get(self.l) or value.get("en", "")) if isinstance(value, dict) else str(value)

    def items(self, value) -> list:
        got = (value.get(self.l) or value.get("en", [])) if isinstance(value, dict) else value
        return got if isinstance(got, list) else [got]

    # ---------------------------------------------------------- frame
    def shell(self, name, title, description, body, season="", image="", active="") -> str:
        t = self.t
        file = "" if name == "index.html" else name
        other, other_lang = ("vi/" if self.l == "en" else "../") + name, "vi" if self.l == "en" else "en"
        nav = "".join(f'<a href="{h}"{" aria-current=page" if a and a == active else ""}>{E(x)}</a>' for h, x, a in (("start.html", t["start"], "start"), ("showcase.html", t["showcase"], "showcase"), ("tools.html", t["tools"], "tools"), (REPO, "GitHub", "")))
        chips = "".join(f'<button type="button" data-season="{s}" aria-pressed="false" title="{E(n[self.l])}"><span>{E(n[self.l])}</span></button>' for s, n in SEASONS.items())
        chooser = "" if season else f'<div class="seasons" role="group" aria-label="{E(t["season"])}">{chips}</div>'
        here = URL + ("vi/" if self.l == "vi" else "") + file
        words = json.dumps({k: t[k] for k in ("copy", "copied", "loading", "fail", "play", "pause", "more", "less", "gif", "flat", "second")}, ensure_ascii=False)
        return f"""<!DOCTYPE html>
<html lang="{self.l}" data-season="{season or 'winter'}"{' data-fixed' if season else ''}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(description)}">
<link rel="canonical" href="{here}"><link rel="alternate" hreflang="en" href="{URL}{file}"><link rel="alternate" hreflang="vi" href="{URL}vi/{file}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(description)}"><meta property="og:image" content="{URL}{image or 'media/map/spring-island.webp'}"><meta property="og:url" content="{here}"><meta name="twitter:card" content="summary_large_image">
<script>{BOOT}</script>
<link rel="icon" href="{self.up}logo.webp"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}"><link rel="stylesheet" href="{self.up}site.css">
<script type="importmap">{json.dumps(THREE)}</script>
</head><body>
<a class="skip" href="#main">{E(t['skip'])}</a>
<header class="top"><a class="brand" href="index.html"><img src="{self.up}logo.webp" alt="" width="30" height="30">MCKit</a><nav aria-label="{E(t['menu'])}">{nav}</nav>{chooser}<a class="lang" href="{other}" hreflang="{other_lang}" data-lang="{other_lang}">{E(t['other'])}</a></header>
{body}
<footer><p>{E(t['footer'])}</p><p><a href="{REPO}">GitHub</a> <a href="https://www.npmjs.com/package/minecraftkit">npm</a> <a href="{REPO}/releases">Releases</a> <a href="{URL}roblox/{'vi/' if self.l == 'vi' else ''}">RBXKit (Roblox)</a> <a href="{REPO}#license">{E(t['license'])}</a></p></footer>
<script type="application/json" id="words">{words}</script><script type="module" src="{self.up}site.js"></script>
</body></html>
"""

    def aside(self, active: str, data: dict) -> str:
        t = self.t

        def entry(target, label):
            return f'<li><a href="{target}.html"{" aria-current=page" if target == active else ""}>{E(label)}</a></li>'
        blocks = [f"<ul>{entry('start', t['start'])}{entry('tools', t['tools'])}</ul>"]
        for name, group in GROUPS:
            blocks.append(f"<h2>{E(name[self.l])}</h2><ul>" + "".join(entry(sid, label[self.l]) for sid, _, _, label in group if sid in data) + "</ul>")
        return f'<aside class="side"><details open><summary>{E(t["menu"])}</summary><div>{"".join(f"<div>{b}</div>" for b in blocks)}</div></details></aside>'

    # ---------------------------------------------------------- parts
    def local(self, target: str) -> str:
        return target if target.startswith("http") else self.up + target

    def stage(self, v: dict) -> str:
        """Interactive 3D view. v = {"type": "map" or "model", "items": [{"file", "name", "poster", ...}]}"""
        items = []
        for raw in v["items"]:
            item = dict(raw, name=self.say(raw.get("name", "")))
            for key in ("file", "poster", "download"):
                if item.get(key):
                    item[key] = self.local(item[key])
            if "clips" in item:
                item["clips"] = {k: self.say(n) for k, n in item["clips"].items()}
                films = {k: f"media/motion/{Path(raw['file']).stem}/{k}.webp" for k in item["clips"]}      # made by model_motion.py
                item["motion"] = {k: self.local(f) for k, f in films.items() if (SITE / f).is_file()}
            items.append(item)
        tabs = "".join(f'<button type="button" data-item="{k}" aria-pressed="{str(not k).lower()}">{E(i["name"])}</button>' for k, i in enumerate(items)) if len(items) > 1 else ""
        poster = f'<img class="poster" src="{items[0]["poster"]}" alt="{E(items[0]["name"])}">' if items[0].get("poster") else ""
        return f'<div class="viewer" data-kind="{v["type"]}"><div class="stage">{poster}</div>{f"<div class=tabs role=group>{tabs}</div>" if tabs else ""}<div class="ctl"></div><p class="hint">{E(self.t["drag"])}</p><script type="application/json">{json.dumps(items, ensure_ascii=False)}</script></div>'

    def media(self, m: dict, eager=False) -> str:
        f, alt = self.up + m.get(f"file_{self.l}", m["file"]), E(self.say(m.get("alt", "")))
        if m["file"].endswith(".mp4"):
            poster = f' poster="{self.up}{m["poster"]}"' if m.get("poster") else ""
            return f'<figure><video src="{f}"{poster} muted loop playsinline controls preload="metadata" data-auto></video><figcaption>{alt}</figcaption></figure>'
        return f'<figure><a href="{f}"><img src="{f}" alt="{alt}" width="1280" height="720"{"" if eager else " loading=lazy"} decoding="async"></a><figcaption>{alt}</figcaption></figure>'

    def files(self, d: dict, limit=99) -> str:
        rows = (f'<li><a class="btn" href="{f.get("url") or self.up + f["file"]}" download>{E(self.t["download"])}</a><span><strong>{E(self.say(f["label"]))}</strong><small>{E(Path(f["file"]).name)}, {f["size"] if f.get("url") else size_of(f["file"])}</small></span></li>' for f in d.get("files", [])[:limit])
        return f'<ul class="files">{"".join(rows)}</ul>'

    def cover(self, d: dict) -> str:
        m = next((m for m in d.get("media", []) if not m["file"].endswith(".mp4")), None)
        return f'<img src="{self.up}{m.get(f"file_{self.l}", m["file"])}" alt="" width="1280" height="720" loading="lazy" decoding="async">' if m else ""

    def poster(self, d: dict) -> str:
        return next(m["file"] for m in d["media"] if not m["file"].endswith(".mp4"))

    def guides(self, names: list[str]) -> str:
        out = []
        for name in names:
            path = ROOT / "references" / name
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8").split("\n")
            at = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
            title = lines.pop(at)[2:] if at is not None else name
            out.append(f'<details class="guide"><summary>{E(title)}<small>references/{name}</small></summary><div class="prose" lang="en">{md(chr(10).join(lines))}</div></details>')
        return "".join(out)

    # ---------------------------------------------------------- pages
    def skill(self, sid, season, guides, label, data) -> str:
        t, d = self.t, data[sid]
        shots, lead = d.get("media", []), ""
        if d.get("viewer"):
            lead = self.stage(d["viewer"])
        elif shots:
            first = next((m for m in shots if m["file"].endswith(".mp4")), shots[0])
            lead, shots = f'<div class="lead">{self.media(first, True)}</div>', [m for m in shots if m is not first]

        def facts(key):
            return "<ul>" + "".join(f"<li>{say_inline(s)}</li>" for s in self.items(d.get(key, []))) + "</ul>"
        steps = "".join(f"<li>{say_inline(s)}</li>" for s in self.items(d.get("install", [])))
        extra = "".join(f'<section><h2>{head(self.say(x["title"]))}</h2>{"".join(f"<p>{say_inline(p)}</p>" for p in self.items(x["text"]))}{"<div class=shots>" + "".join(self.media(m) for m in x["media"]) + "</div>" if x.get("media") else ""}</section>' for x in d.get("extra", []))
        for x in d.get("code", []):                                            # excerpts: {"title", "file" under site/, "lang"}
            extra += f'<section><h2>{head(self.say(x["title"]))}</h2>{code((SITE / x["file"].removeprefix("site/")).read_text(encoding="utf-8").strip(), x.get("lang", ""))}</section>'
        order = [s for s in SKILLS if s[0] in data]
        k = [s[0] for s in order].index(sid)

        def step(s, word):
            return f'<a href="{s[0]}.html"><small>{t[word]}</small>{E(s[3][self.l])}</a>'
        pager = f'<nav class="pager">{step(order[k - 1], "prev") if k else "<span></span>"}{step(order[k + 1], "next") if k + 1 < len(order) else ""}</nav>'
        guide = f"""<section><h2>{t['guide']}</h2>{f"<p>{E(t['guide_note'])}</p>" if t['guide_note'] else ''}<div>{self.guides(guides)}</div></section>""" if guides else ""
        body = f"""<div class="doc">{self.aside(sid, data)}<main id="main">
<div class="title"><p class="skill-id">{E(d.get('skill', 'mc-' + sid))}</p><h1>{head(self.say(d['title']))}</h1><p class="tagline">{say_inline(self.say(d['tagline']))}</p></div>
{lead}
<div class="split"><section><h2>{t['what']}</h2><p>{say_inline(self.say(d['what']))}</p></section><section><h2>{t['prompt']}</h2><blockquote class="ask">{E(self.say(d['prompt']))}</blockquote></section></div>
<section><h2>{t['download']}</h2>{f"<p class=note>{E(t['only'])}</p>" if sid in WITH_PACKS else ''}{self.files(d)}<p><a href="{REPO}/tree/main/{d.get('source', 'showcase/' + sid)}">{t['source']}</a></p></section>
{'<section class="shots">' + ''.join(self.media(m) for m in shots) + '</section>' if shots else ''}
{f'<section><h2>{t["install"]}</h2><ol class="steps">{steps}</ol></section>' if steps else ''}
{extra}
<section><h2>{t['how']}</h2>{facts('how')}</section>
<div class="split"><section><h2>{t['tested']}</h2>{facts('tested')}</section><section><h2>{t['limits']}</h2>{facts('limits')}</section></div>
{guide}
{pager}</main></div>"""
        image = next((m["file"] for m in d.get("media", []) if not m["file"].endswith(".mp4")), "")
        return self.shell(f"{sid}.html", f"{self.say(d['title'])} | {label[self.l]} | MCKit", self.say(d["tagline"]), body, season, image, "showcase")

    def gallery(self, data) -> str:
        t, out = self.t, []
        for name, group in GROUPS:
            cards = "".join(f'<article><a class="pic" href="{sid}.html" tabindex="-1" aria-hidden="true">{self.cover(data[sid])}</a><div><p class="skill-id">{E(data[sid].get("skill", ""))}</p><h3><a href="{sid}.html">{head(self.say(data[sid]["title"]))}</a></h3><p>{say_inline(self.say(data[sid]["tagline"]))}</p>{self.files(data[sid], 1)}</div></article>' for sid, *_ in group if sid in data)
            if cards:
                out.append(f'<section class="group"><h2>{E(name[self.l])}</h2><div class="cards">{cards}</div></section>')
        lead = {"en": "Everything here was made with the kit, much of it for one imaginary server called Four Seasons.", "vi": "Tất cả đều làm bằng kit, phần lớn cho một server tưởng tượng tên Four Seasons."}[self.l]
        return self.shell("showcase.html", "Showcase | MCKit", lead, f'<main id="main" class="page"><h1>Showcase</h1><p class="tagline">{lead} {E(t["all"])}</p>{"".join(out)}</main>', active="showcase")

    def simple(self, active, data) -> str:
        text = (SITE / "pages" / f"{active}.{self.l}.md").read_text(encoding="utf-8")
        blocks = [b for b in text.split("\n\n") if b.strip()]
        title, intro = blocks[0].lstrip("# ").strip(), blocks[1].replace("`", "").replace("*", "")
        body = f'<div class="doc">{self.aside(active, data)}<main id="main" class="prose">{md(text, 0).replace("@UP@", self.up)}{self.tools() if active == "tools" else ""}</main></div>'
        return self.shell(f"{active}.html", f"{title} | MCKit", intro[:155], body, active=active)

    def tools(self) -> str:
        path = SITE / "tools.json"
        groups = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []

        def block(title, tools, is_open=False):
            rows = "".join(f"<tr><td><code>{E(x['name'])}</code></td><td>{say_inline(x['description'])}</td></tr>" for x in tools)
            return f'<details class="guide"{" open" if is_open else ""}><summary>{E(title)}<small>{len(tools)}</small></summary><div class="wide" lang="en"><table><tbody>{rows}</tbody></table></div></details>'
        core = [x for g in groups for x in g["tools"] if x.get("core")]
        out = [block(self.t["core"], core, is_open=True)] if core else []
        for g in groups:
            rest = [x for x in g["tools"] if not x.get("core")]
            if rest:
                out.append(block(self.say(g["title"]), rest))
        return f"<div>{''.join(out)}</div>"

    def home(self, data) -> str:
        c = json.loads((SITE / "pages" / "home.json").read_text(encoding="utf-8"))

        def s(node, key):
            return (head if key == "title" else E)(self.say(node[key]))

        def wide(word):
            return f"{pixel_font.width(word, 'heavy') / 32 * 1.6 * 1.12:.2f}"         # the letters of site/fonts, enlarged by size-adjust
        seasons = {k: {"name": self.say(x["name"]), "wide": wide(self.say(x["name"])), "say": self.say(x["say"]), "paper": x["paper"], "color": x["color"]} for k, x in c["seasons"].items()}
        first, chips = next(iter(seasons.values())), "".join(f'<button type="button" data-season="{k}">{s(x, "chip")}</button>' for k, x in c["seasons"].items())
        words, scenes = "", ""
        for n, x in enumerate(c["scenes"]):
            word = self.say(x["word"]) if n else first["name"]
            words += f'<div class="word" style="--n:{wide(word)}"><span>{E(word)}</span></div>'
            if n:
                scenes += f'<li class="step"><div class="label"><p class="chat">{s(x, "say")}</p><div class="answer"><h2>{s(x, "title")}</h2><p>{s(x, "text")}</p></div></div></li>'
            else:
                scenes += f"""<li class="step opening"><div class="pitch"><h1>{s(x, "title")}</h1><p>{s(x, "text")}</p></div>
<div class="desk"><p class="chat"><span class="typed" aria-hidden="true">{E(first["say"])}</span><span class="sr">{E(first["say"])}</span></p><div class="picks" role="group" aria-label="{s(c, "pick")}">{chips}<a class="btn" href="start.html">{E(self.t["start"])}</a></div></div></li>"""
        reel = ""
        for x in c["reel"]:
            show = f'<video src="{self.up}{x["clip"]}" muted loop playsinline preload="none" poster="{self.up}{self.poster(data[x["id"]])}"></video>' if "clip" in x else \
                f'<div class="giant" style="--n:{wide(self.say(x["word"]))}" aria-hidden="true">{s(x, "word")}</div><canvas class="dragon" data-film="{self.up}{x["dragon"]}" aria-hidden="true"></canvas>'
            reel += f'<article class="panel of-{x["id"]}" style="--c:{x["color"]}">{show}<div class="cap"><h2>{s(x, "title")}</h2><p>{say_inline(self.say(data[x["id"]]["tagline"]))}</p><a href="{x["id"]}.html">{s(c, "reel_link")}</a></div></article>'
        ideas = json.dumps([{"paper": x["paper"], "text": self.say(x["text"])} for x in c["ideas"]], ensure_ascii=False)
        proof = c["proof"]
        body = f"""<main id="main"><section class="tour"><div class="stick"><div aria-hidden="true">{words}</div><img class="still" src="{self.up}{c['still']}" alt="" loading="lazy"><div class="stage3d" data-maps="{self.up}{c['maps']}" data-film="{self.up}{c['film']}" aria-hidden="true"></div><div class="finder"></div><div class="hud" aria-hidden="true"><i></i><b></b></div><button class="motion" type="button" data-on="{s(c, 'motion_on')}" data-off="{s(c, 'motion_off')}">{s(c, 'motion_off')}</button></div><ol class="scenes">{scenes}</ol></section>
<script type="application/json" id="seasons">{json.dumps(seasons, ensure_ascii=False)}</script>
<section class="reel"><div class="screen">{reel}</div></section>
<p class="more"><a href="showcase.html">{s(c, 'more').replace("{count}", str(len(data)))}</a></p>
<section class="proof"><img src="{self.up}{proof['image']}" alt="" loading="lazy"><div><h2>{s(proof, 'title')}</h2><p>{s(proof, 'text')}</p><p><a href="{proof['href']}">{s(proof, 'link')}</a></p></div></section>
<section class="end"><h2>{s(c, 'end')}</h2><p class="chat"><span class="typed" aria-hidden="true" data-ideas="{E(ideas)}">{s(c["ideas"][0], "text")}</span><span class="sr">{s(c["ideas"][0], "text")}</span></p>{code('npx minecraftkit')}<p>{s(c, 'end_text')} <a href="start.html">{s(c, 'end_link')}</a></p></section></main>
<script type="module" src="{self.up}landing.js"></script>"""
        page = self.shell("index.html", self.say(c["page"]), self.say(c["lead"]), body, season="spring")
        return page.replace("</head><body>", f'<link rel="stylesheet" href="{self.up}landing.css"></head><body class="landing">', 1)


def showcase_file(sid: str) -> Path:
    return ROOT / "showcase" / FOLDERS.get(sid, sid) / "showcase.json"


def showcases() -> dict:
    out = {}
    for sid, *_ in SKILLS:
        path = showcase_file(sid)
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("source", f"showcase/{path.parent.name}")
        extra = [m for x in data.get("extra", []) for m in x.get("media", [])]
        for kind, folder in (("files", "downloads/"), ("media", f"media/{MEDIA.get(sid, sid)}/")):
            for f in data.get(kind, []) + (extra if kind == "media" else []):
                if kind == "media" and f["file"].endswith(".mp4") and not f.get("poster"):
                    f["poster"] = next((m["file"] for m in data["media"] if not m["file"].endswith(".mp4")), "")     # phones show no first frame by themselves
                for key in ("file", "poster"):
                    if f.get(key):
                        f[key] = f[key].removeprefix("site/").lstrip("/")
                        if "/" not in f[key]:
                            f[key] = folder + f[key]
        out[sid] = data
    return out


def problems(out: Path) -> list[str]:
    """Local links and files that the finished site names but does not contain."""
    bad = set()
    for page in out.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        found = re.findall(r'(?:href|src|poster)="([^"]+)"', text) + re.findall(r'"(?:file|poster|download)": "([^"]+)"', text)
        for target in found:
            if not target.startswith(("http", "data:", "mailto:", "#")) and not (page.parent / target.split("#")[0]).exists():
                bad.add(f"missing: {page.relative_to(out)} -> {target}")
    return sorted(bad)


def add_license(archive: Path) -> None:
    """Every download says how it may be used, also when somebody passes it on. mckit_finished.py writes it: a file changed here would no longer have
    the SHA-1 that the kit knows."""
    with zipfile.ZipFile(archive) as z:
        if "LICENSE.txt" not in z.namelist():
            raise SystemExit(f"{archive.name} has no LICENSE.txt: run python3 scripts/mckit_finished.py, then build the site again.")


def build(out: Path) -> list[str]:
    data = showcases()
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=shutil.ignore_patterns("src", "pages", "tools.json", "*.html"))
    shutil.copy2(ROOT / "scripts" / "viewer.js", out / "viewer.js")
    (out / ".nojekyll").touch()
    for archive in sorted((out / "downloads").glob("*.zip")):
        add_license(archive)
    (out / "vi").mkdir()
    names = []
    for lang in ("en", "vi"):
        page, prefix = Page(lang), "" if lang == "en" else "vi/"
        made = {"index.html": page.home(data), "showcase.html": page.gallery(data), "start.html": page.simple("start", data), "tools.html": page.simple("tools", data)}
        made.update({f"{sid}.html": page.skill(sid, season, guides, label, data) for sid, season, guides, label in SKILLS if sid in data})
        for name, text in made.items():
            (out / prefix / name).write_text(text, encoding="utf-8")
            names.append(prefix + name)
    moved = '<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={0}"><title>MCKit</title><a href="{0}">MCKit</a>'
    (out / "docs.html").write_text(moved.format("start.html"), encoding="utf-8")
    (out / "404.html").write_text(moved.format("/minecraftkit/"), encoding="utf-8")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{URL}{n.removesuffix('index.html')}</loc></url>" for n in names) + "</urlset>\n", encoding="utf-8")
    return [p for p in problems(out) if "404.html" not in p]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--serve", type=int, metavar="PORT")
    args = parser.parse_args()
    target = args.out.resolve()
    if target in (ROOT, *ROOT.parents) or target.is_relative_to(ROOT) or (target.exists() and any(target.iterdir()) and not (target / "sitemap.xml").exists()):
        parser.error("OUT must be a new folder, or an earlier build, outside the repository")
    bad = build(target)
    print(f"{len(list(target.rglob('*.html')))} pages in {target}", *bad, sep="\n")
    if args.serve:
        http.server.ThreadingHTTPServer(("127.0.0.1", args.serve), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(target))).serve_forever()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
