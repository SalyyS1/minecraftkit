"""Starter files of a new project: small, complete, in the theme of the project, and the user's own from then on.

Every colour is written as theme_frame, theme_deep, theme_accent, theme_page or theme_glow, so that one change in
mckit.json changes the weapons, the menus, the dialogs and the effects together.
"""
from __future__ import annotations

import json
from pathlib import Path

import mckit_map_starter
import mckit_quests
import mckit_themes
from mckit_project import PARTS, Project, Stop

NO_CHARGE = ("bow", "crossbow", "shield")
NO_GLOW = ("bow", "crossbow", "shield")
SOUND = {"slash": "minecraft:entity.player.attack.sweep", "spin": "minecraft:entity.player.attack.sweep", "claw": "minecraft:entity.player.attack.sweep", "thrust": "minecraft:item.trident.throw", "lance": "minecraft:item.trident.throw",
         "smash": "minecraft:item.mace.smash_ground", "shot": "minecraft:entity.firework_rocket.blast", "burst": "minecraft:entity.firework_rocket.blast", "circle": "minecraft:block.beacon.activate", "column": "minecraft:block.beacon.activate", "gather": "minecraft:block.beacon.ambient"}


class Words:
    """T("Shop", "Cửa Hàng") -> what the project's languages need: one string, or one per language."""

    def __init__(self, languages):
        self.languages = languages

    def __call__(self, en: str, vi: str):
        return (vi if self.languages == ["vi"] else en) if len(self.languages) == 1 else {x: vi if x == "vi" else en for x in self.languages}


def bright(kind: str, options: dict) -> list[str]:
    """The theme colours that this drawing really shows in light steps; only those can shine in the dark."""
    import pack_weapons
    seen = {ramp for ramp, level, *_ in pack_weapons.weapon(kind, **options).px.values() if level >= 3}
    return [c for c in ("theme_glow", "theme_accent") if c in seen][:1]


def pack(project: Project, p: dict) -> dict:
    import pack_frames
    import pack_kit
    import pack_weapons
    pack_kit.extend(project.kit_theme())
    sign = p["emblem"] if p["emblem"] in pack_weapons.SMALL else "eye"
    T = Words(project.languages)
    effects = {"charge": {"kind": p["fx"][3], "ramp": "theme_glow", "motif": p["fx"][2], "sound": SOUND["gather"]}}
    weapons = {}
    for i, (name, kind, options, en, vi) in enumerate(p["arms"]):
        fx = p["fx"][i]
        effects[f"{name}_hit"] = {"kind": fx, "ramp": "theme_glow" if i == 0 else "theme_accent", "accent": "theme_accent" if i == 0 else "theme_glow", "motif": p["fx"][2], **({"roll": 20} if fx == "slash" else {}), "sound": SOUND[fx]}
        weapons[name] = {"kind": kind, **options, "blade": "theme_glow" if i == 0 else "theme_accent", "metal": "theme_frame", "grip": "theme_deep", "gem": "theme_accent" if i == 0 else "theme_glow", "emblem": sign, "effect": f"{name}_hit",
                         **({} if kind in NO_CHARGE else {"charge": "charge"}), "title": T(en, vi), "tooltip": "project"}
        shines = [] if kind in NO_GLOW else bright(kind, {k: weapons[name][k] for k in (*options, "blade", "metal", "grip", "gem", "emblem")})
        if shines:
            weapons[name]["glow"] = shines
    name, style, helmet, back, en, vi = p["armour"]
    pieces = {"helmet": ("Helmet", "Mũ"), "chestplate": ("Chestplate", "Giáp Ngực"), "leggings": ("Leggings", "Giáp Chân"), "boots": ("Boots", "Giày")}
    armour = {name: {"style": style, "main": "theme_accent", "trim": "theme_frame", "gem": "theme_glow", "helmet": helmet, **({"wings": back} if back else {}), "glow": "theme_glow", "tooltip": "project",
                     "names": {k: T(f"{en} {a}", f"{b} {vi}") for k, (a, b) in pieces.items()}}}
    draw, en, vi = p["trinket"]
    first, second = (a[0] for a in p["arms"])
    goods = [{"item": first, "price": 60, "rarity": "rare"}, {"item": second, "price": 90, "rarity": "epic"}, {"item": "trinket", "price": 25, "rarity": "uncommon"}, *({"item": f"{name}_{piece}", "price": price, "rarity": "legendary"} for piece, price in (("helmet", 120), ("chestplate", 200), ("boots", 100)))]
    words = {"words": "vi_vn"} if project.languages == ["vi"] else {"words": "en_us"} if "vi" not in project.languages else {}
    return {"title": project.name, "effects": effects, "weapons": weapons, "armour": armour,
            "animated": {"trinket": {"draw": draw, "colours": {"ramp": "theme_glow", "cap": "theme_frame", **({"accent": p["emblem"]} if draw == "medal" else {})}, "title": T(en, vi), "tooltip": "project"}},
            "style": pack_frames.for_project(project.theme, p), "tooltips": {"project": "project"},
            "menus": {"shop": {"screen": "shop", "title": T("Shop", "Cửa Hàng"), "theme": "project", "goods": goods, **words}, "profile": {"screen": "profile", "title": T("Profile", "Hồ Sơ"), "theme": "project", **words},
                      "skills": {"screen": "skills", "title": T("Skill Tree", "Kỹ Năng"), "theme": "project", **words}, "daily": {"screen": "daily", "title": T("Daily Gift", "Điểm Danh"), "theme": "project", **words}},
            "hud": {"theme": "project", "plain": {"actionbar": {"text": "Mana ", "extra": [{"score": {"name": "@s", "objective": f"{project.ns}.mana"}}, "   ", T("Coins", "Xu") if len(project.languages) == 1 else "Coins", " ", {"score": {"name": "@s", "objective": f"{project.ns}.coins"}}]}},
                    "parts": [{"id": "mana", "gauge": [80, 8], "icon": "drop", "ramp": "theme_glow", "mirror": True, "x": 2, "bottom": 52, "source": f"score:{project.ns}.mana", "max": 100},
                              {"id": "compass", "compass": 120, "x": -60, "top": 4, "source": "yaw", **({"letters": "BĐNT"} if project.languages == ["vi"] else {})},
                              {"id": "coins", "number": 4, "corner": "bottom_right", "offset": [-6, -5], "source": f"score:{project.ns}.coins"}]}}


def dialog(project: Project, p: dict, parts: list[str]) -> dict:
    import dialog_styles
    T, ns = Words(project.languages), project.ns
    import pack_frames
    import pack_icons
    style = dialog_styles.MATERIALS[pack_frames.FAMILIES.index(pack_frames.for_project(project.theme, p))]
    dark = dialog_styles.STYLES[style]["window"] == "deep"
    strong, soft = ("theme_glow:4", "theme_page:4") if dark else ("theme_accent:1", "theme_deep:2")
    name, person, line_en, line_vi = p["npc"]
    person = {"theme": "project", "emblem": None, **person}
    back = {"label": T("Back", "Quay lại"), "icon": "left", "width": 110, "click": {"open": "home"}}
    cards = [("talk", "book", "{npc}", "{npc}", {"open": "talk"})]
    if "quests" in parts:
        cards.append(("quests", "quest", "Quests", "Nhiệm vụ", {"open": "quests"}))
    if "pack" in parts:
        cards.append(("shop", "coin", "Shop", "Cửa hàng", {"open": "shop"}))
    if "map" in parts:
        cards.append(("places", "map", "Places", "Địa điểm", {"open": "places"}))
    if len(cards) < 3:
        cards.append(("rules", "quest", "Rules", "Luật chơi", {"open": "rules"}))
    wide = {1: 176, 2: 128, 3: 84, 4: 64}[len(cards)]
    left = (300 - len(cards) * wide - (len(cards) - 1) * 4) // 2
    pages: dict = {"home": {"title": project.name, "size": [300, 206], "top": 11, "tags": ["quick_actions", "pause_screen_additions"], "external_title": T("Server menu", "Menu máy chủ"), "external_icon": "home", "elements": [
        {"type": "text", "x": 20, "y": 25, "w": 260, "align": "center", "text": T("Where to?", "Bạn muốn đi đâu?"), "color": soft}, {"type": "line", "x": 40, "y": 40, "w": 220},
        {"type": "text", "x": 20, "y": 146, "w": 260, "align": "center", "text": T("Press G to open this menu", "Bấm phím G để mở menu này"), "color": soft, "plain": False},
        *({"type": "card", "x": left + i * (wide + 4), "y": 60, "w": wide, "h": 76, "click": click, "plain": False, "elements": [
            {"type": "icon", "icon": icon, "size": 24, "x": wide // 2 - 12, "y": 14}, {"type": "text", "x": 0, "y": 50, "w": wide, "align": "center", "font": "pixel", "text": T(en, vi)}]} for i, (_, icon, en, vi, click) in enumerate(cards))],
        "columns": len(cards), "buttons": [{"label": T(en, vi), **({"icon": icon} if wide > 70 else {}), "width": wide, "click": click} for _, icon, en, vi, click in cards]}}
    pages["talk"] = {"title": "{npc}", "npc": "{npc}", "size": [300, 177], "top": 30, "emblem": "talk", "elements": [
        {"type": "portrait", "character": "guide", "mood": "happy", "x": 16, "y": 36, "base": "minecraft:nautilus_shell"}, {"type": "bubble", "x": 83, "y": 35, "w": 201, "h": 72},
        {"type": "text", "x": 99, "y": 39, "text": "{npc}", "font": "pixel", "color": strong, "plain": False}, {"type": "typed", "x": 99, "y": 51, "w": 176, "h": 52, "text": T(line_en, line_vi)}],
        "columns": 1, "buttons": [{"label": T("Any work for me?", "Có nhiệm vụ gì không?") if "quests" in parts else T("What can I do here?", "Ở đây có gì chơi?"), "icon": "quest", "width": 262, "click": {"open": "quests" if "quests" in parts else "home"}}],
        "exit": {"label": T("Goodbye", "Tạm biệt"), "width": 130, "click": {"close": True}}}
    if "pack" in parts:
        goods = [(a[0], 32, f"{{item:{a[0]}}}", (60, 90)[i]) for i, a in enumerate(p["arms"])] + [("trinket", 16, "{item:trinket}", 25)]
        # The answer to a click stands on the page: the action bar belongs to the HUD and lies behind the open menu.
        answers = ((T("Click an item to buy it", "Bấm vào món đồ để mua"), soft), (T("Bought! It is in your bag", "Đã mua! Món đồ ở trong túi"), "leaf:4" if dark else "leaf:1"), (T("Not enough coins", "Không đủ xu"), "blood:4" if dark else "blood:2"))
        pages["shop"] = {"title": T("Shop", "Cửa Hàng"), "size": [300, 191], "top": 26, "emblem": "coins", "elements": [
            {"type": "live", "id": "coins", "x": 62, "y": 43, "score": f"{ns}.coins", "font": "pixel", "suffix": T(" coins", " xu"), "color": strong, "preview": 250},
            {"type": "state", "id": "answer", "x": 108, "y": 43, "storage": f"{ns}:shop answer", "preview": 0, "states": [{"elements": [{"type": "text", "x": 0, "y": 0, "w": 172, "align": "right", "font": "pixel", "text": text, "color": ink}], **({"plain": text} if i else {})} for i, (text, ink) in enumerate(answers)]},
            *({"type": "card", "x": 20 + 88 * i, "y": 57, "w": 84, "h": 86, "click": {"run": f"{ns}:shop/buy {{item:\"{item}\",price:{price}}}"}, "plain": T(f"» {name}: {price} coins", f"» {name}: {price} xu"), "elements": [
                {"type": "image", "image": f"item:{item}", "x": 42 - size // 2, "y": 20 - size // 2}, {"type": "text", "x": 5, "y": 41, "w": 74, "align": "center", "text": name}, {"type": "icon", "icon": "coin", "x": 24, "y": 67}, {"type": "text", "x": 39, "y": 69, "w": 40, "font": "pixel", "text": str(price), "color": "gold:4" if dark else "gold:1"}]} for i, (item, size, name, price) in enumerate(goods))],
            "buttons": [back]}
    if "map" in parts:
        pages["places"] = {"title": T("Places", "Địa Điểm"), "size": [300, 206], "emblem": "map", "elements": [{"type": "map", "x": 60, "y": 28, "w": 180, "h": 92, "options": {"ground": "steel" if p["land"]["top"] in ("polished_deepslate", "blackstone", "smooth_stone") else "sand" if p["land"]["top"] == "sand" else "leaf", "seed": 7, "marks": [{"icon": p["emblem"], "x": 90, "y": 26}, {"icon": "coin", "x": 40, "y": 48}, {"icon": "potion", "x": 138, "y": 48}]}}],
                           "columns": 2, "buttons": [{"label": T("Landmark", "Công trình chính"), "icon": p["emblem"], "width": 128, "click": {"run": f"{ns}:map/go/landmark"}}, {"label": T("Shop street", "Khu mua bán"), "icon": "coin", "width": 128, "click": {"run": f"{ns}:map/go/shop"}},
                                                     {"label": T("Tavern", "Quán trọ"), "icon": "potion", "width": 128, "click": {"run": f"{ns}:map/go/inn"}}, {**back, "width": 128}]}
    if any(c[0] == "rules" for c in cards):
        pages["rules"] = {"title": T("Rules", "Luật Chơi"), "size": [300, 199], "emblem": "scroll", "elements": [{"type": "text", "x": 24, "y": 64 + 24 * i, "w": 252, "text": T(en, vi)} for i, (en, vi) in enumerate((
            ("1. Be kind. Nobody here is a stranger twice.", "1. Tử tế với nhau. Gặp lần hai đã là người quen."), ("2. Build with others, not over them.", "2. Xây cùng người khác, đừng xây đè lên họ."), ("3. Ask before you borrow.", "3. Hỏi trước khi mượn.")))], "buttons": [back]}
    logo = {"logo": project.name.upper()} if pack_icons.can_write(project.name) else {}
    boards = {"left": {"icon": "compass", "title": T("TIPS", "MẸO"), "lines": [T("Press G for the server menu", "Bấm G để mở menu máy chủ")]}, "right": {"icon": "scroll", "title": T("RULES", "LUẬT"), "lines": [T("Be kind", "Tử tế với nhau"), T("Ask before you borrow", "Hỏi trước khi mượn")]}}
    if logo and pack_icons.art.text_width(project.name) < 90:
        boards["news"] = T(f"Welcome to {project.name}", f"Chào mừng đến {project.name}")
    return {"quiet_chat": True, "style": style, "theme": "project", "widgets": "project", "characters": {"guide": person}, "escape": {**logo, **boards, "theme": "project", "title": "", "background": ["theme_deep", 1, 150], "labels": {"back": {x: {"vi": "Quay Lại Trò Chơi"}.get(x, "Back to Game") for x in project.languages}}, **({} if logo else {"elements": [{"type": "text", "text": project.name.upper(), "x": 0, "y": 18, "w": 244, "align": "center", "color": "theme_page:5"}]})}, "pages": pages}


def shader(project: Project, p: dict) -> dict:
    return {"features": {"text_effects": {}, "overlays": {}, "world_fx": {}, "glow_colors": {}, "sky_display": {}}}


BUY = '''# Called by the shop page: $(item) is a file in give/, $(price) a number. Anyone can click at any time, so the price is checked here.
$execute unless score @s {ns}.coins matches $(price).. run return run function {ns}:shop/answer {{answer:2,sound:"block.note_block.bass",pitch:0.7}}
$scoreboard players remove @s {ns}.coins $(price)
scoreboard players add @s {ns}.bought 1
$function {ns}:give/$(item)
function {ns}:shop/answer {{answer:1,sound:"entity.experience_orb.pickup",pitch:1.2}}
'''
ANSWER = '''# Shows the shop page again with an answer in its upper line: 1 = bought, 2 = not enough coins, 0 = the hint.
# It stands on the page because the HUD writes the action bar four times a second: a message there is gone at once.
$data modify storage {ns}:shop answer set value $(answer)
$playsound minecraft:$(sound) player @s ~ ~ ~ 0.7 $(pitch)
function {ns}:ui/open {{page:"shop"}}
data modify storage {ns}:shop answer set value 0
'''

PLUGIN_YML = '''name: {java}
version: "1.0.0"
main: {package}.{java}
api-version: "{mc}"
description: {about}
commands:
  menu:
    description: {open}
  spawn:
    description: {spawn}
'''
JAVA = '''package {package};

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scoreboard.Objective;

import java.time.LocalDate;

/** Small base for your own code: /menu, /spawn and the first arrival. The menus themselves are dialogs in the data pack. */
public final class {java} extends JavaPlugin implements Listener {{

    @Override
    public void onEnable() {{
        saveDefaultConfig();
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getScheduler().runTaskTimer(this, this::writeDate, 40, 1200);
    }}

    /** The daily page (mckit add daily) takes the day from here; without a plugin it counts the hours the server runs. */
    private void writeDate() {{
        Objective day = Bukkit.getScoreboardManager().getMainScoreboard().getObjective("{ns}.day");
        if (day != null) day.getScore("#date").setScore((int) LocalDate.now().toEpochDay());
    }}

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {{
        if (!event.getPlayer().hasPlayedBefore()) event.getPlayer().teleport(spawn());
    }}

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {{
        if (!(sender instanceof Player player)) {{
            sender.sendMessage("{players}");
            return true;
        }}
        if (command.getName().equals("spawn")) player.teleport(spawn());
        else if (!run(player, getConfig().getString("menu-function", ""))) player.sendMessage("{missing}");
        return true;
    }}

    private Location spawn() {{
        return Bukkit.getWorlds().getFirst().getSpawnLocation().toCenterLocation();
    }}

    /** The function name comes from config.yml, never from a player. */
    private boolean run(Player player, String function) {{
        return !function.isEmpty() && Bukkit.dispatchCommand(Bukkit.getConsoleSender(), "execute as " + player.getUniqueId() + " at @s run function " + function);
    }}
}}
'''
GRADLE = '''// Only for your editor and for plugins that need other libraries. `mckit build` compiles this folder without Gradle.
plugins {{ java }}
repositories {{ maven("https://repo.papermc.io/repository/maven-public/") }}
dependencies {{ compileOnly("io.papermc.paper:paper-api:{mc}-R0.1-SNAPSHOT") }}
java {{ toolchain.languageVersion = JavaLanguageVersion.of(21) }}
tasks.processResources {{ from(projectDir) {{ include("plugin.yml", "config.yml") }} }}
'''


def as_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def java_name(project: Project) -> str:
    name = "".join(w.capitalize() for w in project.ns.split("_")) or "Server"
    return (name if name[0].isalpha() else "Server" + name) + "Plugin"


def put(path: Path, text: str, made: list[Path]) -> None:
    """Writes a file that is not there yet. What a person wrote is never replaced."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    made.append(path)


def write_part(project: Project, part: str, preset: dict, parts: list[str]) -> list[Path]:
    from mckit_project import MINECRAFT
    made: list[Path] = []
    path = project.source(part)
    if part == "pack":
        put(path, as_json(pack(project, preset)), made)
        (project.root / "extra").mkdir(exist_ok=True)                       # where finished packs go; the guide says so
    elif part == "dialog":
        put(path, as_json(dialog(project, preset, parts)), made)
    elif part == "quests":
        put(path, as_json(mckit_quests.starter(project, preset, Words(project.languages))), made)
    elif part == "shader":
        put(path, as_json(shader(project, preset)), made)
    elif part == "map":
        put(path, mckit_map_starter.source(preset, project.ns, project.name, project.languages[0]), made)
    elif part == "plugin":
        java = java_name(project)
        T = Words(project.languages) if len(project.languages) == 1 else lambda en, vi: en          # a plugin has one text for everybody
        package = f"server.{project.ns}" if project.ns[0].isalpha() else f"server.p_{project.ns}"
        words = {"ns": project.ns, "java": java, "package": package, "mc": MINECRAFT, "about": json.dumps(T(f"Menu, spawn and welcome for {project.name}", f"Menu, điểm hồi sinh và lời chào của {project.name}"), ensure_ascii=False), "open": T("Open the server menu", "Mở menu máy chủ"), "spawn": T("Go to the spawn", "Về điểm hồi sinh"),
                 "players": T("This command is for players.", "Lệnh này chỉ dành cho người chơi."), "missing": T("The menu is not installed: set menu-function in config.yml.", "Chưa có menu: hãy điền menu-function trong config.yml.")}
        put(path, PLUGIN_YML.format(**words), made)
        put(path.parent / "config.yml", f"# What /menu opens. Leave it empty to switch the command off.\nmenu-function: \"{project.ns}:start/menu\"\n", made)
        put(path.parent / "src/main/java" / package.replace(".", "/") / f"{java}.java", JAVA.format(**words), made)
        put(path.parent / "build.gradle.kts", GRADLE.format(**words), made)
    if part in ("pack", "dialog") and {"pack", "dialog"} <= {part, *parts}:      # the goods come from the pack, the page from the dialogs: no shop without both
        for name, text in (("buy", BUY), ("answer", ANSWER)):
            put(project.root / f"extra/datapack/data/{project.ns}/function/shop/{name}.mcfunction", text.format(ns=project.ns), made)
    return made


def create(folder: Path, name: str, namespace: str, theme_words: str, parts: list[str], languages: list[str], platform: str, style: str | None, colours: list[str] | None, chosen: str | None = None) -> tuple[Project, list[Path], dict]:
    if (folder / "mckit.json").exists():
        raise Stop(f"{folder} is already a project.", "Go into it and run status, or choose another name or --folder.")
    theme, preset, known = mckit_themes.resolve(chosen or theme_words, style, colours)
    if chosen:
        theme.update({"name": theme_words.strip() or theme["name"], "as": chosen})
    screen = preset["screen"]
    sky = "aurora" if screen[2] == "golden_hour" and "night" in preset["mood"] else screen[2]      # no evening sun over a map at midnight
    config = {"name": name, "namespace": namespace, "minecraft": "1.21.11", "platform": platform, "languages": languages, "theme": theme, "parts": [p for p in PARTS if p in parts], "npc": preset["npc"][0],
              "welcome": {"title": name, "subtitle": Words(languages)("Welcome", "Chào mừng"), "effect": screen[1], "overlay": "cinematic", "sky": sky}}
    hour = next((h for word, h in (("sunset", "sunset"), ("morning", "sunrise"), ("sunrise", "sunrise")) if word in preset.get("mood", [])), None)
    if hour and "map" in parts:
        config["time"] = hour
    project = Project(folder, config)
    project.kit_theme()                                                  # wrong colours stop here, before a folder exists
    folder.mkdir(parents=True, exist_ok=True)
    project.save()
    made = [folder / "mckit.json"]
    put(folder / ".gitignore", "build/\nlook/\nserver/\nhistory/\n__pycache__/\n", made)
    try:
        for part in project.parts:
            made += write_part(project, part, preset, project.parts)
    except Exception:
        for file in made:                                                # no half project: the name stays free for the next attempt
            file.unlink(missing_ok=True)
        raise
    return project, made, {"preset": preset, "known": known, "heard": preset["heard"], "unused": preset["unused"], "ground": preset["land"]["ground"] + preset["land"]["extra"]}


