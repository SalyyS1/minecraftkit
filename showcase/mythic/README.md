# Bosses, mobs and items for the Mythic plugins

Configs for servers that already own MythicMobs, ModelEngine, MythicCrucible, MMOItems or Nexo. The plugins are not in here: only our own models and our own
files, and the script that writes and checks them (`scripts/mythic_kit.py`).

| File | What |
|---|---|
| `build.py` | builds `site/downloads/mythic-bosses.zip` from the five bosses of `showcase/bosses` |
| `PACK-README.md`, `PACK-HUONG-DAN.md` | the guides inside that zip |
| `examples/marsh-mobs.json` | two swamp mobs with skills, loot, a spawner and natural spawns |
| `examples/season-weapons.json` | a sword, a glaive, a gem, a material, a tier, a set, a forge for MMOItems, with a Mythic skill on right click |
| `examples/christmas-furniture.json` | three pieces of the Christmas furniture for Nexo or Crucible |
| `build_reference.py` | makes `data/mythic-reference.json` from saved pages of the official wiki |

## Try it

```text
python3 -B showcase/mythic/build.py --keep out                      the boss pack as files, and checked

python3 -B scripts/mythic_kit.py mobs showcase/mythic/examples/marsh-mobs.json --out out --lang vi
python3 -B scripts/mythic_kit.py items showcase/mythic/examples/season-weapons.json --for mmoitems --out out --resource-pack four-seasons-resources.zip
python3 -B scripts/mythic_kit.py items showcase/mythic/examples/christmas-furniture.json --for nexo --out out --resource-pack christmas-furniture-resources.zip
python3 -B scripts/mythic_kit.py check out
python3 -B scripts/mythic_kit.py install out /path/to/server/plugins
```

The two resource packs lie inside `four-seasons-pack.zip` and `christmas-furniture.zip` on the download page.

How the plugins fit together, folder map, mistakes and test recipe: `references/mythic-suite.md`.
