#!/usr/bin/env python3
"""Build Four Seasons Dialogs: python3 build.py [output folder] [--preview] [--client client.jar]

Writes four-seasons-dialogs.zip (datapack) and four-seasons-dialogs-resources.zip (resource pack). Each works without
the other. The skins come from scripts/dialog_kit.py of the MCKit; only Pillow is needed besides Python 3.10+.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in (HERE.parents[1] / "scripts", HERE / "kit"):       # inside the kit, or the copy in the source zip
    if (folder / "dialog_kit.py").exists():
        sys.path.insert(0, str(folder))
        break

import dialog_kit  # noqa: E402
import island  # noqa: E402
import pages  # noqa: E402
import staff  # noqa: E402

NAME = "four-seasons-dialogs"
dump = dialog_kit.dump


def game():
    """The hand-written half of the datapack: quest, shop, travel, gifts, stars, demo islands."""
    out = {f"data/seasons/dialog/{path}.json": dump(dialog) for path, dialog in staff.pages().items()}
    for tag in ("load", "tick"):
        out[f"data/minecraft/tags/function/{tag}.json"] = dump({"values": [f"seasons:{tag}"]})
    functions = {str(p.relative_to(HERE / "functions").with_suffix("")): p.read_text(encoding="utf-8") for p in sorted((HERE / "functions").rglob("*.mcfunction"))}
    functions.update(wares())
    functions.update(stars())
    functions.update(island.functions())
    for name, body in functions.items():
        out[f"data/seasons/function/{name}.mcfunction"] = body
    clicks = {f"click_{who}": (f"seasons.npc_{who}", f"npc/reward_{who}") for who in pages.PEOPLE}
    for who in pages.PEOPLE:
        out[f"data/seasons/function/npc/reward_{who}.mcfunction"] = f'function seasons:npc/click {{who:"{who}"}}\n'
    clicks.update({f"blossom_{i}": (f"seasons.blossom_{i}", f"mira/blossom_{i}") for i in (1, 2, 3)})
    for name, (tag, function) in clicks.items():
        out[f"data/seasons/advancement/{name}.json"] = dump({
            "criteria": {"click": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": {"type": "minecraft:interaction", "nbt": '{Tags:["%s"]}' % tag}}}},
            "rewards": {"function": f"seasons:{function}"}})
    return out


def wares():
    """The four things the shop hands out, named in the buyer's language."""
    out = {}
    for i in range(4):
        lines = []
        for lang, test in (("en", "unless"), ("vi", "if")):
            stack = pages.ware(lang, i)
            components = ",".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in stack["components"].items())
            lines.append(f"execute {test} score @s seasons.lang matches 2 run give @s {stack['id']}[{components}] 1")
        out[f"shop/ware_{i + 1}"] = "\n".join(lines) + "\n"
    return out


def stars():
    """Twelve stars in four columns; each needs the one above it."""
    prepare, apply, forget, out, number = ["# 0 = out of reach, 1 = can be learned, 2 = learned."], ["# Again after a death or a rejoin."], [], {}, 0
    for season in pages.SEASONS:
        for j, (_, _, attribute, amount, operation) in enumerate(pages.STARS[season]):
            number += 1
            tag, slot = f"seasons.star_{number}", f"#star{number} seasons.tmp"
            add = f"attribute @s minecraft:{attribute} modifier add seasons:star_{number} {amount} {operation}"
            remove = f"attribute @s minecraft:{attribute} modifier remove seasons:star_{number}"
            prepare += [f"scoreboard players set {slot} {0 if j else 1}"]
            if j:
                prepare.append(f"execute if entity @s[tag=seasons.star_{number - 1}] run scoreboard players set {slot} 1")
            prepare.append(f"execute if entity @s[tag={tag}] run scoreboard players set {slot} 2")
            apply += [remove, f"execute if entity @s[tag={tag}] run {add}"]
            forget += [remove, f"tag @s remove {tag}"]
            out[f"stars/learn_{number}"] = "\n".join([
                *([] if number > 1 else ["# A click is only a request, so every star checks again."]),
                f'execute if entity @s[tag={tag}] run return run function seasons:ui/open {{page:"stars"}}',
                *([f'execute unless entity @s[tag=seasons.star_{number - 1}] run return run function seasons:ui/open {{page:"stars"}}'] if j else []),
                "execute unless score @s seasons.points matches 1.. run return run function seasons:stars/none_left",
                "scoreboard players remove @s seasons.points 1", "scoreboard players add @s seasons.learned 1", f"tag @s add {tag}", add,
                "playsound minecraft:block.amethyst_block.resonate player @s ~ ~ ~ 1 1.3", 'function seasons:ui/open {page:"stars"}']) + "\n"
    out["stars/none_left"] = 'playsound minecraft:entity.villager.no player @s ~ ~ ~ 0.7 1.2\nfunction seasons:ui/open {page:"stars"}\n'
    out["stars/prepare"], out["stars/apply"], out["stars/forget"] = ("\n".join(v) + "\n" for v in (prepare, apply, forget))
    return out


def build():
    result = dialog_kit.build(pages.spec(), HERE)
    result.data = dialog_kit.merge(result.data, game(), {"README.md": (HERE / "PACK-README.md").read_text(encoding="utf-8")})
    result.assets["README.md"] = (HERE / "RESOURCES-README.md").read_text(encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", nargs="?", default=str(HERE / "out"))
    parser.add_argument("--preview", action="store_true"), parser.add_argument("--client")
    args = parser.parse_args()
    out, result = Path(args.out), build()
    result.write(out)
    dialog_kit.write_zip(out / f"{NAME}.zip", result.data)
    dialog_kit.write_zip(out / f"{NAME}-resources.zip", result.assets)
    if args.preview:
        dialog_kit.preview(result, out / "preview", args.client)
    for note in result.notes:
        print("check:", note)
    for name in (NAME, f"{NAME}-resources"):
        print(f"{name}.zip {(out / (name + '.zip')).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
