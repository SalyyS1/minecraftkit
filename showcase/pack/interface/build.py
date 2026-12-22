#!/usr/bin/env python3
"""Three complete interfaces from one short description: ESC menu, dialogs, seven chest menus, HUD, boss bar, toasts, tooltips.

    python build.py OUT          # OUT/<edition>/ with both packs, OUT/pixel-interface.zip with everything

editions.json says what differs: theme, frame family, HUD look, names. The rest is here once and works for each of them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts"))
import dialog_kit  # noqa: E402
import pack_kit  # noqa: E402

SCREENS = ("shop", "profile", "skills", "crate", "quests", "daily", "settings")


def pack(ns: str, e: dict) -> dict:
    look = {"theme": e["theme"]}
    title, icon, color = e["boss"]
    return {
        "namespace": ns, "title": f"{e['name']}: pixel interface", "style": e["style"],
        "extend": {"big_icons": {"pumpkin": {"parts": [["disc", [1, 6, 11, 21], "autumn", 3], ["disc", [12, 6, 22, 21], "autumn", 3], ["disc", [6, 5, 17, 22], "autumn", 3, "o"], ["line", [11, 5, 12, 1, 15, 1], "leaf", 3, "2"],
                                                          ["poly", [6, 11, 9, 13, 6, 14], "gold", 5, "f"], ["poly", [17, 11, 14, 13, 17, 14], "gold", 5, "f"], ["line", [6, 17, 9, 18, 11, 17, 13, 18, 17, 17], "gold", 5, "f"]]}}} if ns == "harvest" else {},
        "interface": {**look, "hud": e["hud"], **({"second": e["second"]} if "second" in e else {})},
        "tooltips": {"plain": e["theme"]},
        "bosses": {"king": {"title": title, "icon": icon, "color": color, **look}},
        "menus": {s: {"screen": s, **look} for s in SCREENS},
        "hud": {**look, "parts": [
            {"id": "compass", "compass": 120, "x": -60, "top": 3, "source": "yaw"},
            {"id": "quest", "tracker": 116, "title": e["quest"]["title"], "icon": "scroll", "corner": "right", "offset": [-4, -24], "source": f"score:{ns}.quest", "steps": [{"text": e["quest"]["text"], "share": i / 4, "count": f"{i}/4"} for i in range(5)]}]}}


def dialogs(ns: str, e: dict) -> dict:
    T = lambda en, vi: {"en": en, "vi": vi}
    dark = dialog_kit.frames.BODY[e["style"]] == "deep"
    strong = "gold:4" if dark else "autumn:1"
    cards = [("hero", "player", T("Hero", "Nhân vật")), ("talk", "talk", T(e["guide_name"], e["guide_name"])), ("places", "map", T("Travel", "Du hành")), ("home", "gift", T("Gifts", "Quà"))]
    menu = lambda icon, text, page: {"label": text, "icon": icon, "width": 128, "click": {"open": page}}
    stats = [("heart", T("Health", "Máu"), "blood", .9), ("sword", T("Attack", "Công"), "autumn", .55), ("shield", T("Armour", "Giáp"), "ice", .7), ("stamina", T("Speed", "Tốc"), "leaf", .4)]
    home = {"title": e["name"], "size": [300, 206], "top": 11, "tags": ["pause_screen_additions", "quick_actions"], "external_title": T("Server menu", "Menu máy chủ"), "external_icon": "home",
            "elements": [{"type": "text", "x": 20, "y": 25, "w": 260, "align": "center", "text": T("Where to?", "Bạn muốn đi đâu?")}, {"type": "line", "x": 40, "y": 40, "w": 220},
                         *({"type": "card", "x": 20 + 66 * i, "y": 58, "w": 62, "h": 78, "look": "accent" if page == "hero" else "deep" if dark else "page", "click": {"open": page}, "plain": False, "elements": [
                             {"type": "icon", "icon": icon, "size": 24, "x": 19, "y": 14}, {"type": "text", "x": 0, "y": 52, "w": 62, "align": "center", "font": "pixel", "text": text}]} for i, (page, icon, text) in enumerate(cards)),
                         {"type": "text", "x": 20, "y": 146, "w": 260, "align": "center", "text": T("Press G to open this menu", "Bấm phím G để mở menu này"), "plain": False}],
            "columns": 2, "buttons": [menu("player", T("Hero", "Nhân vật"), "hero"), menu("map", T("Travel", "Du hành"), "places")]}
    hero = {"title": T("Hero", "Nhân Vật"), "emblem": "player", "size": [300, 177], "top": 30, "elements": [
        {"type": "card", "x": 22, "y": 35, "w": 96, "h": 98, "look": "accent", "plain": False}, {"type": "player", "x": 50, "y": 47, "size": 40},
        {"type": "live", "storage": f"{ns}_ui:ui me", "x": 70, "y": 98, "font": "pixel", "color": "paper:5", "preview": "Player"}, {"type": "live", "id": "coins", "score": f"{ns}.coins", "x": 70, "y": 114, "suffix": T(" coins", " xu"), "font": "pixel", "color": "gold:4", "preview": 250},
        *(x for i, (icon, text, ramp, share) in enumerate(stats) for x in ({"type": "icon", "icon": icon, "x": 128, "y": 38 + 25 * i}, {"type": "text", "x": 144, "y": 37 + 25 * i, "font": "pixel", "text": text}, {"type": "bar", "x": 128, "y": 50 + 25 * i, "w": 156, "h": 9, "value": share, "ramp": ramp}))],
        "buttons": [{"label": T("Back", "Quay lại"), "icon": "left", "width": 110, "click": {"open": "home"}}]}
    talk = {"title": e["guide_name"], "emblem": "talk", "size": [300, 177], "top": 30, "elements": [
        {"type": "portrait", "character": "guide", "mood": "happy", "x": 16, "y": 36, "base": "minecraft:nautilus_shell"}, {"type": "bubble", "x": 83, "y": 35, "w": 201, "h": 72},
        {"type": "text", "x": 99, "y": 40, "text": e["guide_name"], "font": "pixel", "plain": False, "color": strong}, {"type": "typed", "x": 99, "y": 53, "w": 176, "h": 52, "text": e["line"]}],
        "columns": 1, "buttons": [{"label": T("I will help", "Để tôi giúp"), "icon": "check", "width": 262, "click": {"open": "home"}}], "exit": {"label": T("Goodbye", "Tạm biệt"), "width": 130, "click": {"close": True}}}
    places = {"title": T("Travel", "Du Hành"), "emblem": "map", "size": [300, 206], "top": 11, "elements": [{"type": "map", "x": 50, "y": 28, "w": 200, "h": 120, "options": {"ground": "leaf" if ns == "harvest" else "steel", "seed": 7, "marks": [{"icon": "crown", "x": 100, "y": 34}, {"icon": "coin", "x": 44, "y": 66}, {"icon": "skull", "x": 150, "y": 70}], "route": [[44, 70], [80, 50], [100, 40]]}}],
              "columns": 2, "buttons": [menu("crown", T("Castle", "Lâu đài"), "home"), menu("left", T("Back", "Quay lại"), "home")]}
    return {"namespace": f"{ns}_ui", "languages": ["en", "vi"], "quiet_chat": True, "style": e["style"], "theme": e["theme"], "widgets": e["theme"], "characters": {"guide": e["guide"]},
            "escape": {"theme": e["theme"], "title": "", "background": ["ink", 0, 140], "logo": e["name"].upper(), "news": T("Double XP this weekend", "Nhân đôi XP cuối tuần này"),
                       "left": {"icon": "calendar", "title": T("EVENTS", "SỰ KIỆN"), "lines": [T("Boss at 20:00", "Boss lúc 20:00"), T("Fishing day on Sunday", "Chủ nhật câu cá")]}, "right": {"icon": "scroll", "title": T("RULES", "LUẬT"), "lines": [T("Be kind", "Tử tế với nhau"), T("Ask before you borrow", "Hỏi trước khi mượn")]}},
            "pages": {"home": home, "hero": hero, "talk": talk, "places": places}}


def functions(ns: str) -> dict[str, str]:
    """One function per screen, and one that builds a row of them."""
    out = {f"show/{s}": f"# A chest two blocks ahead; right click opens it. Vanilla has no command that opens a chest.\nexecute at @s rotated ~ 0 positioned ^ ^ ^2 align xyz run function {ns}:menu/{s}\n" for s in SCREENS}
    out |= {f"show/{p}": f"function {ns}_ui:ui/open {{page:\"{p}\"}}\n" for p in ("home", "hero", "talk", "places")}
    out["show/hud"] = f"function {ns}:hud/show\n"
    out["show/boss"] = f"function {ns}:boss/king/show\nbossbar set {ns}:boss_king value 70\n"
    out["show/all"] = "# Every chest menu in a row, three blocks apart, north of you.\n" + "".join(f"execute positioned ~{3 * i - 9} ~ ~-3 run function {ns}:menu/{s}\n" for i, s in enumerate(SCREENS)) + f"function {ns}:show/hud\n"
    return {f"data/{ns}/function/{k}.mcfunction": v for k, v in out.items()}


def make(ns: str, e: dict, out: Path) -> dict[str, dict]:
    spec = pack(ns, e)
    kit = pack_kit.build(spec, out / "pack")
    result = dialog_kit.build(dialogs(ns, e))
    dialog_kit.preview(result, out / "preview")
    raw = lambda files: {k: v if isinstance(v, bytes) else v.encode() for k, v in files.items()}
    resources = raw(dialog_kit.merge(kit.res, result.assets, {"pack.mcmeta": kit.res["pack.mcmeta"]}))
    data = raw(kit.dat) | raw(functions(ns))
    for path, body in raw(result.data).items():
        if path in data and "/tags/" in path:                                # both halves want to be told when the server starts
            mine = json.loads(data[path])
            data[path] = json.dumps({"values": [*mine["values"], *json.loads(body)["values"]]}).encode()
        elif path != "pack.mcmeta":
            data[path] = body
    pack_kit.write_zip(out / f"{ns}-resources.zip", resources), pack_kit.write_zip(out / f"{ns}-data.zip", data)
    return {f"{ns}/{ns}-resources.zip": (out / f"{ns}-resources.zip").read_bytes(), f"{ns}/{ns}-data.zip": (out / f"{ns}-data.zip").read_bytes(), f"{ns}/pack.json": json.dumps(spec, ensure_ascii=False, indent=1).encode(), f"{ns}/dialogs.json": json.dumps(dialogs(ns, e), ensure_ascii=False, indent=1).encode()}


def main() -> int:
    out, files = Path(sys.argv[1] if len(sys.argv) > 1 else "out"), {}
    for ns, e in json.loads((HERE / "editions.json").read_text(encoding="utf-8")).items():
        files |= make(ns, e, out / ns)
        print(ns, "ready")
    files["README.md"] = (HERE / "README.md").read_bytes()
    pack_kit.write_zip(out / "pixel-interface.zip", files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
