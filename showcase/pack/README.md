# Four Seasons Pack

A resource pack plus a datapack for Minecraft Java **1.21.11** that shows how far vanilla goes without
mods or plugins: 20 weapons with their own effects, four armour sets with 3D helmets and wings, animated items,
eight drawn menus, a complete HUD, food, tooltips, paintings, a placeable block, vaults with custom keys,
enchantments and an advancement tree.

Every texture is drawn by the Python files in this folder. There is no image to import and nothing
copied from the game.

## Build

```
python3 build.py            # needs Python 3.10+, Pillow and numpy; writes out/
python3 ../../scripts/pack_check.py out/four-seasons-resources.zip --with out/four-seasons-data.zip
```

A second example, a desert pirate pack, needs no code at all: `python3 ../../scripts/pack_kit.py build ../../data/pack-example-desert-pirate.json out/pirate`.
`package.py` builds and checks everything and writes the downloads. Installing the pirate pack: [PIRATE-README.md](PIRATE-README.md).

`out/four-seasons-pack.zip` is the download. Installing and commands: [PACK-README.md](PACK-README.md).

| File | Contents |
|---|---|
| `collection.py` | the season collection as a description for `scripts/pack_kit.py`: flat weapons, effects, armour, animated items, menus, HUD |
| `gallery.py` | the hall that shows the collection, and the tour that plays every effect |
| `art.py` | finds `scripts/pack_art.py`: colour ramps, sprites typed as text, sprites turned into 3D models |
| `weapons.py`, `items.py`, `paintings.py`, `gui.py` | drawings made by hand: the four 3D weapons, food, keys, planters, paintings, the season bar |
| `catalog.py` | one table of all items: name in two languages, base item, components |
| `data.py` | recipes, loot, vaults, advancements, enchantments, functions, show room |
| `build.py` | writes both packs and the zips |

## How it works

**The collection.** `pack_kit.py` draws and writes it. Its guide, `references/gui-hud-and-vfx.md`, explains every technique:
effects are item displays that show one picture per tick; the moving light on the armour is an animated trim sprite;
wings are the `wings` layer of the equipment file; a 3D helmet is an item model on the head; menus are one glyph in the
container name; HUD parts are glyphs in the action bar and in the name of an invisible boss bar. The parts in the screen
corners use the core shaders of `scripts/core_shader_kit.py`; everything else works without a shader.

**3D weapons.** Each of the first four weapons is one upright drawing with a thickness per part. `Model.extrude` merges equal
neighbours into cuboids and drops hidden sides, so a 25x48 drawing becomes about a hundred cuboids.
Item ids: `seasons:spring_blade`, `seasons:summer_trident`, `seasons:autumn_axe`, `seasons:winter_spear`.
A plugin only has to set the `item_model` component; the Four Seasons RPG plugin uses the same ids.

**One item, several looks** (`assets/seasons/items/`):

| Item | Node | Changes with |
|---|---|---|
| `petal` | `range_dispatch` on `count` | one coin, a few coins from 8, a pouch from 32 |
| `almanac` | `select` on `context_dimension`, then `local_time` | the season world you stand in; elsewhere the real month |
| `season_lantern` | `select` on `custom_model_data`, `condition` on `using_item`, `range_dispatch` on `use_duration` | its season, being held, and for how long |

**Hats.** The straw hat and the four helmets have
`equippable` *without* an asset, which makes the game draw the item model itself on the head.

**Almanac menu.** The barrel's custom name is one bitmap glyph of 216x200 pixels. A space provider moves it 28
pixels left first and 189 back afterwards, and the readable title follows. It is a picture behind a real
container: players can take the items. Real buttons need a dialog or a plugin.

**Season bar.** The boss bar name is a drawn frame with an open slot; the real bar shows through. The word on it is
translated by giving `en_us.json` and `vi_vn.json` different glyphs for the same key. This part replaces two
vanilla sprites, the white boss bar, so other packs or plugins that use a white bar look the same.

**Planter.** Vanilla has no custom blocks. The item is an item frame that carries `entity_data`. Placing it fires
an advancement, and its function swaps the frame for a barrier (collision), an `item_display` (the look) and
an `interaction` entity (the click). Nothing runs every tick.

| Technique | Good | Bad |
|---|---|---|
| `item_display` + barrier + `interaction` (used here) | works in vanilla, any shape, does not touch other blocks | 2 entities per block, pistons and explosions do not treat it as a block |
| Retextured note block or mushroom block states | a real block, fast in large numbers | needs a plugin to stop state changes; steals states from vanilla |
| Item in an item frame | simplest | one per block face, players pop it off |

**Vaults** accept any item as key, including its components, so `summer_key` opens only the summer vault.

## Overlays

`pack.mcmeta` says `min_format: [75, 0], max_format: 75` (resources) and `[94, 1]` to `94` (data), the numbers in
1.21.11's own `version.json`. The pack has no overlay folder because one version needs none. To support another
version, add its folder under `overlays.entries` with its own `min_format` and `max_format`; the folder holds
only files that differ and wins over the base when the range matches.

## Tested

On Paper 1.21.11 with the vanilla 1.21.11 client:

- no error or warning about this pack on either side, and `pack_check.py` reports 0 errors and 0 warnings for both halves;
- all sixteen flat weapons in first person, 21 of the 28 effects in motion, a melee hit, a charged cast and an arrow hit on a cow;
- the four armour sets from front and back, with wings and the moving light;
- the seven new menus; shop, skill tree and HUD at GUI scale 2, 3 and 4 and in a 1024x768 window; Vietnamese menu titles;
- the pirate pack: ten weapons in first person, three sets with capes from front and back, charged casts, a crossbow hit, three menus, the HUD;
- with the pack switched off: menu titles and item names stay readable, item pictures are magenta cubes.

Tested with the first edition and not repeated: all 39 recipes, the spring vault with its key, the lantern through all four
seasons, placing and picking up a planter, Frostbite on a husk.

Not tested: the other seven effects in the game, bells and compass over a long time, several players with the HUD at once,
single player, other Minecraft versions, and vaults with the wrong key.
