"""Figures of a map that look like their portrait in the dialogs, and open their dialog when they are clicked.

The figure is a vanilla mannequin. The pack dresses it in a costume (an equipment texture that covers head, body, arms and
legs) drawn from the same description as the portrait. Players without the pack see the plain vanilla figure under it.
"""
from __future__ import annotations

import io
import json

from mckit_project import Project, read_json, slug

LAYER = "textures/entity/equipment/humanoid"
SKIN = "wide/steve"                                                     # what players without the pack see
MACHINES = ("robot", "core")


def people(project: Project) -> dict[str, dict]:
    """Figure name -> {"page", "character"}: every dialog page with an "npc" field, or a talk page whose title is a name."""
    path = project.source("dialog")
    if "dialog" not in project.parts or not path.is_file():
        return {}
    spec, out = project.fill(read_json(path, "The dialog description")), {}
    for name, page in spec.get("pages", {}).items():
        portrait = next((e.get("character") for e in page.get("elements", []) if e.get("type") == "portrait"), None)
        who = page.get("npc") or (project.text(page.get("title", "")) if portrait and name.split("/")[0] in ("talk", "npc") else None)
        for person, look in (who if isinstance(who, dict) else {who: portrait}).items():      # {"Rosa": "seller", "Finn": "helper"}: two people open the same page
            if person and person not in out:
                out[person] = {"page": name, "character": spec.get("characters", {}).get(look, {} if isinstance(who, dict) else look) if isinstance(look, str) else look or {}}
    return out


def costume(character: dict, theme) -> "Image.Image":                    # noqa: F821
    """64 x 32 in the layout of humanoid armour: head 0,0; legs 0,16; body 16,16; arms 40,16."""
    import portrait_kit as p
    from pack_art import Sprite, theme as look_of
    t, kind = look_of(theme), character.get("kind", "human")
    skin = character.get("skin", {"orc": "orc", "undead": "rot", "wolf": "greyfur", "cat": "fur", "skeleton": "bone", "robot": "steel", "core": "steel"}.get(kind, "fair"))
    part = lambda value, default: {**default, **({"style": value} if isinstance(value, str) else {k: v for k, v in (value or {}).items() if v})}
    hair = part(character.get("hair"), {"style": "short" if kind in ("human", "elf", "dwarf") else "bald", "color": "brown"})
    cloth = part(character.get("clothes"), {"style": "tunic", "color": t.deep if t.deep != "ink" else "wood", "trim": t.page})
    hat = part(character.get("headwear") or "none", {"style": "none"})
    colours = p.HEADWEAR.get(hat["style"], ("ink", "ink"))
    top, band = hat.get("color", colours[0]), hat.get("trim", colours[1])
    eye = character.get("eyes") or {"skeleton": "magma", "robot": "neon", "core": "neon"}.get(kind, "wood")
    c, h, trim, s = cloth["color"], hair["color"], cloth["trim"], Sprite(64, 32)

    def box(x, y, w, d, high, ramp, level=3):
        """Unfolded box: top and bottom, then right, front, left, back; edges are one step darker, the front is lightest."""
        s.rect(x + d, y, w, d, ramp, level + 1), s.rect(x + d + w, y, w, d, ramp, level - 2)
        for at, wide, shade in ((x, d, -1), (x + d, w, 0), (x + d + w, d, -1), (x + 2 * d + w, w, -1)):
            for i in range(wide):
                for j in range(high):
                    s.set(at + i, y + d + j, ramp, level + shade - (j > high - 3 and high > 8) + (j == 0))
    box(0, 0, 8, 8, 8, skin)                                              # head
    face = lambda i, j, ramp, level: s.set(8 + i, 8 + j, ramp, level)
    for i in (1, 5):
        face(i + (i == 5), 4, "snow" if kind not in ("skeleton", "robot", "core") else "ink", 5 if kind not in ("skeleton", "robot", "core") else 0), face(i + (i == 1), 4, eye, 1 if kind not in ("skeleton", "robot", "core") else 4)
    for i in (3, 4):
        face(i, 6, skin if kind not in ("skeleton", "robot", "core") else "ink", 1 if kind not in ("skeleton", "robot", "core") else 0)
    if kind == "orc":
        face(2, 6, "bone", 5), face(5, 6, "bone", 5)
    if hair["style"] != "bald":
        long = {"long": 8, "straight": 8, "braids": 8, "bob": 6, "ponytail": 5, "wild": 5, "curly": 5}.get(hair["style"], 3)
        s.rect(8, 0, 8, 8, h, 4)
        for i in range(8):
            face(i, 0, h, 4 if i % 3 else 3), face(i, 1, h, 3) if i in (0, 1, 2, 6, 7) else None
            for j in range(8):
                if j < long:
                    s.set(24 + i, 8 + j, h, 2 + (i + j) % 3 // 2)
                for side in (0, 16):                                     # the hair of the sides ends in front of the ear
                    back = i < 5 if side == 0 else i > 2
                    if j < (long if back else 2):
                        s.set(side + i, 8 + j, h, 2 + (i + j) % 2)
        if long >= 6:
            for j in range(2, long):
                face(0, j, h, 3), face(7, j, h, 2)
    beard = character.get("beard") or "none"
    if beard != "none":
        for i in range(8):
            for j in range(5 if beard in ("full", "long") and i in (0, 7) else 6, 8):
                if (i, j) not in ((3, 6), (4, 6)) and (beard in ("full", "long") or 2 <= i <= 5):
                    face(i, j, h, 2 if j == 7 else 3)
    style = hat["style"]
    if style not in ("none", "horns"):
        rows = {"visor": 0, "goggles": 0, "headset": 0, "diadem": 0, "flower_crown": 1, "bandana": 2, "crown": 2, "helmet": 3, "cap": 2, "hood": 2, "space_helmet": 2}.get(style, 2)
        if rows > 1:
            s.rect(8, 0, 8, 8, top, 4)
        for at in range(0, 32):
            for j in range(rows):
                s.set(at, 8 + j, top, 4 - (j == rows - 1) - (at < 8 or at >= 16))
            if style in ("straw_hat", "bamboo_hat", "wizard_hat", "crown", "bandana", "helmet", "diadem", "flower_crown", "cap"):
                s.set(at, 8 + max(rows, 1), band if at % 3 or style not in ("flower_crown", "crown") else "gold", 4 - (at < 8 or at >= 16))
        if style in ("hood", "helmet", "space_helmet"):                   # closed at the sides and behind
            for at in (*range(0, 8), *range(16, 32)):
                for j in range(8):
                    s.set(at, 8 + j, top, 3 - (at + j) % 2)
            for j in range(8):
                face(0, j, top, 3), face(7, j, top, 2)
        if style in ("visor", "goggles"):
            for i in range(8):
                face(i, 3, band, 3), face(i, 4, top, 5 if i in (1, 6) else 4), face(i, 5, top, 2)
        if style == "headset":
            s.rect(8, 3, 8, 2, top, 4), s.rect(3, 11, 2, 3, band, 4), s.rect(19, 11, 2, 3, band, 4)
        if style == "diadem":
            face(3, 1, band, 5), face(4, 1, band, 5)
    if character.get("extras") and "eyepatch" in character["extras"]:
        for i in range(8):
            face(i, 3, "ink", 1)
        face(1, 4, "ink", 0), face(2, 4, "ink", 0)
    box(16, 16, 8, 4, 12, c)                                              # body
    for j in range(12):
        s.set(23, 20 + j, trim if cloth["style"] in ("coat", "kimono", "robe", "suit", "armour", "tunic") else c, 3)
        s.set(24, 20 + j, trim if cloth["style"] in ("coat", "kimono", "robe", "suit") else c, 2)
    for at in range(16, 40):
        s.set(at, 29, trim, 3 if 20 <= at < 28 else 2)                    # belt
    s.rect(22, 20, 4, 1, skin, 3) if cloth["style"] not in ("armour", "spacesuit", "scarf") else s.rect(20, 20, 8, 1, trim, 4)
    if cloth["style"] == "apron":
        s.rect(21, 22, 6, 10, trim, 4)
    box(40, 16, 4, 4, 12, c)                                              # arms: sleeve, cuff, hand
    for at in range(40, 56):
        s.set(at, 28, trim, 3 - (at >= 48))
        for j in range(29, 32):
            s.set(at, j, skin if cloth["style"] not in ("armour", "spacesuit") else trim, 3 - (at >= 48))
    s.rect(48, 16, 4, 4, skin, 2)
    machine = kind in MACHINES or cloth["style"] == "spacesuit"            # no leather and no trousers on metal
    long_robe = cloth["style"] in ("robe", "kimono", "coat")
    legs, boots = (c if long_robe or cloth["style"] == "spacesuit" else skin if machine else "wood"), "ink" if machine else "wood"
    box(0, 16, 4, 4, 12, legs, 3 if long_robe or machine else 2)          # legs and boots
    for at in range(16):
        if long_robe:
            s.set(at, 28, trim, 3)
        for j in range(29, 32):
            s.set(at, j, boots, 1 + (j == 29) * (2 if machine else 1))
        if machine:                                                      # a joint at the knee
            s.set(at, 24, "ink", 1), s.set(at, 25, trim, 3)
    if kind in MACHINES:                                                 # a dark glass with two lights instead of a face, bolts and an antenna
        for i in range(8):
            for j in range(2, 6):
                face(i, j, skin if i in (0, 7) else "ink", 2 if i in (0, 7) else 1 if j == 2 else 0)
            face(i, 6, skin, 2)
            face(i, 7, "ink" if i % 2 and 0 < i < 7 else skin, 1 if i % 2 else 3)
        for i in (2, 5):
            face(i, 3, eye, 5), face(i, 4, eye, 4)
        face(1, 2, "snow", 4)
        for side in (3, 19):                                             # round ears on both sides
            s.rect(side, 11, 3, 3, trim, 3), s.set(side + 1, 12, eye, 4)
        s.rect(11, 3, 2, 2, eye, 4)                                      # a light on top of the head
        s.rect(21, 22, 6, 4, "ink", 1)                                   # and a small panel on the chest
        for i in range(3):
            s.set(22 + 2 * i, 23, (eye, trim, "gold")[i], 4), s.set(21 + i, 25, eye, 3)
    return s.image()


def files(project: Project) -> dict[str, bytes]:
    """Resource pack files of all costumes."""
    out = {}
    if not people(project):
        return out
    import pack_kit
    pack_kit.extend(project.kit_theme())
    for name, who in people(project).items():
        key, body = f"figure/{slug(name)}", io.BytesIO()
        costume(who["character"], "project").save(body, "PNG")
        out[f"assets/{project.ns}/{LAYER}/{key}.png"] = body.getvalue()
        out[f"assets/{project.ns}/equipment/{key}.json"] = (json.dumps({"layers": {"humanoid": [{"texture": f"{project.ns}:{key}"}]}}) + "\n").encode()
    return out


def dress(project: Project, m) -> list[str]:
    """Give the mannequins of the map their costume and put a click box around each. Returns the names that can be clicked."""
    from map_builder import Byte, Float, Int
    known, found, boxes = people(project), [], []
    for i, (x, y, z, yaw, kind, tags) in enumerate(m.entities):
        name = (tags.get("CustomName") or {}).get("text") if isinstance(tags.get("CustomName"), dict) else None
        if kind != "mannequin" or name not in known:
            continue
        look = f"{project.ns}:figure/{slug(name)}"
        piece = lambda part, slot: {"id": f"minecraft:leather_{part}", "count": Int(1), "components": {"minecraft:equippable": {"slot": slot, "asset_id": look}}}
        gear = {"head": piece("helmet", "head"), "chest": piece("chestplate", "chest"), "feet": piece("boots", "feet")}
        if "mainhand" in tags.get("equipment", {}):
            gear["mainhand"] = tags["equipment"]["mainhand"]
        m.entities[i] = (x, y, z, yaw, kind, {**tags, "equipment": gear})
        boxes.append((x, y, z, yaw, "interaction", {"width": Float(1.3), "height": Float(2.1), "response": Byte(1), "Tags": [f"{project.ns}_npc_{slug(name)}"]}))
        found.append(name)
    m.entities += boxes
    return found


def stand(project: Project, name: str) -> list[str]:
    """Commands that put this figure where the player who runs them stands, looking where he looks. For worlds that were not made here."""
    ns, key = project.ns, slug(name)
    piece = lambda part, slot: {"id": f"minecraft:leather_{part}", "count": 1, "components": {"minecraft:equippable": {"slot": slot, "asset_id": f"{ns}:figure/{key}"}}}
    data = {"Tags": [f"{ns}_here_{key}", f"{ns}_new"], "CustomName": {"text": name, "color": "gold"}, "CustomNameVisible": True, "Invulnerable": True, "immovable": True, "hide_description": True, "Silent": True,
            "profile": {"texture": f"minecraft:entity/player/{SKIN}", "model": SKIN.split("/")[0]}, "equipment": {"head": piece("helmet", "head"), "chest": piece("chestplate", "chest"), "feet": piece("boots", "feet")}}
    return [f"# Puts {name} where you stand, looking where you look. Once more moves the figure; {ns}:npc/{key}/remove takes it away.", f"function {ns}:npc/{key}/remove", f"summon minecraft:mannequin ~ ~ ~ {json.dumps(data, ensure_ascii=False)}",
            f"execute as @n[type=minecraft:mannequin,tag={ns}_new] run rotate @s ~ 0", f"tag @e[type=minecraft:mannequin,tag={ns}_new] remove {ns}_new",
            f'summon minecraft:interaction ~ ~ ~ {{width:1.3f,height:2.1f,response:1b,Tags:["{ns}_here_{key}","{ns}_npc_{key}"]}}', f"execute as @n[type=minecraft:interaction,tag={ns}_here_{key}] run rotate @s ~ 0"]


# What a figure says when somebody hits it.
COMPLAINTS = {"figure.ouch": {"en": "Ow! What was that for?", "vi": "Ui da! Sao lại đánh tôi?"}, "figure.easy": {"en": "Easy! If you want to talk, right-click me.", "vi": "Từ từ nào! Muốn nói chuyện thì bấm chuột phải vào tôi."},
              "figure.noted": {"en": "I will remember that face.", "vi": "Tôi nhớ mặt bạn rồi đấy."}}


def hit_files(project: Project, name: str) -> dict[str, bytes]:
    """A figure cannot be hurt, but it notices: it turns round, complains, and looks ahead again after three seconds. Until then it does not listen."""
    ns, key = project.ns, slug(name)
    box = f"type=minecraft:interaction,tag={ns}_npc_{key}"
    entity = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type": "minecraft:interaction", "nbt": f'{{Tags:["{ns}_npc_{key}"]}}'}}
    rule = {"criteria": {"hit": {"trigger": "minecraft:player_hurt_entity", "conditions": {"entity": [entity]}}}, "rewards": {"function": f"{ns}:npc/{key}/hit"}}
    said = [json.dumps([{"text": f"{name}: ", "color": "gold"}, {"translate": f"{ns}.{word}", "fallback": texts["en"], "color": "white"}], ensure_ascii=True, separators=(",", ":")) for word, texts in COMPLAINTS.items()]
    lines = [f"# {name} was hit.", f"execute at @n[{box},distance=..10] run rotate @n[type=minecraft:mannequin,distance=..1] facing entity @s eyes", f"execute at @n[{box},distance=..10] run particle minecraft:angry_villager ~ ~1.9 ~ 0.3 0.2 0.3 0 3",
             f"execute at @n[{box},distance=..10] run playsound minecraft:entity.villager.no neutral @a[distance=..16] ~ ~1.6 ~ 1 1.1", f"execute store result score #word {ns}.figure run random value 1..{len(said)}",
             *(f"execute if score #word {ns}.figure matches {i} run tellraw @s {text}" for i, text in enumerate(said, 1)), f"schedule function {ns}:npc/{key}/calm 3s"]
    calm = [f"# {name} looks ahead again and notices the next hit.", f"execute as @e[{box}] at @s run rotate @n[type=minecraft:mannequin,distance=..1] ~ 0", f"advancement revoke @a only {ns}:npc/{key}/hit"]
    return {f"data/{ns}/advancement/npc/{key}/hit.json": (json.dumps(rule, indent=1) + "\n").encode(), f"data/{ns}/function/npc/{key}/hit.mcfunction": ("\n".join(lines) + "\n").encode(), f"data/{ns}/function/npc/{key}/calm.mcfunction": ("\n".join(calm) + "\n").encode()}


def click_files(project: Project, names: list[str], greet: dict[str, list[str]] | None = None) -> dict[str, bytes]:
    """Data pack files: a click on the figure opens its page. names: the figures the map placed. Everybody who has a page also gets
    npc/KEY/place and npc/KEY/remove, for a world without a map of this project. greet: extra commands before the page opens."""
    out, ns = {}, project.ns
    known = people(project)
    for name in dict.fromkeys([*names, *known]):
        key = slug(name)
        out[f"data/{ns}/function/npc/{key}/place.mcfunction"] = ("\n".join(stand(project, name)) + "\n").encode()
        out[f"data/{ns}/function/npc/{key}/remove.mcfunction"] = f"# Only the figure that npc/{key}/place put down, and only while its area is loaded.\nkill @e[tag={ns}_here_{key}]\n".encode()
        entity = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type": "minecraft:interaction", "nbt": f'{{Tags:["{ns}_npc_{key}"]}}'}}
        rule = {"criteria": {"click": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": [entity]}}}, "rewards": {"function": f"{ns}:npc/{key}"}}
        out[f"data/{ns}/advancement/npc/{key}.json"] = (json.dumps(rule, indent=1) + "\n").encode()
        lines = [f"# {name} was clicked.", f"advancement revoke @s only {ns}:npc/{key}", *((greet or {}).get(name, [])), f'function {ns}:ui/open {{page:"{known[name]["page"]}"}}']
        out[f"data/{ns}/function/npc/{key}.mcfunction"] = ("\n".join(lines) + "\n").encode()
        out.update(hit_files(project, name))
    return out
