# Sunken Dunes: a desert pirate pack

A second, smaller example for Minecraft Java 1.21.11. All of it comes from one text file, `desert-pirate.json`, and the pack tool of
MinecraftKit: ten weapons with effects, three armour sets, animated items, three menus and a HUD. No image files, no Python.

## Install

1. Unzip this file; leave the two zips inside it zipped.
2. Copy `dunes-data.zip` into the world's `datapacks` folder and restart the world or server.
3. Players copy `dunes-resources.zip` into `.minecraft/resourcepacks` and switch it on, or the server sends it.

## Try it

| Command | What it does |
|---|---|
| `/function dunes:give/all` | every item |
| `/function dunes:wear/corsair` | puts on a set; also `deckhand`, `sultan` |
| `/function dunes:fx/sun_lance` | plays an effect; press Tab after `fx/` for the others |
| `/function dunes:menu/bazaar` | places a chest with a drawn menu; also `treasure_map`, `chest` |
| `/function dunes:hud/show`, `/function dunes:hud/hide` | the HUD. It reads the scores `mana` (0-100) and `gold` |

Hold *use* with the Bonecaller, the pistol or the logbook to charge and cast. The crossbow and the shield work like the vanilla ones.

## Make your own

```
python scripts/pack_kit.py example --theme desert-pirate > mine.json
python scripts/pack_kit.py build mine.json out
```

Change names and colours, then open `out/preview.png`. The section `extend` holds the shapes that are new in this pack: an axe, a headscarf,
a scarab, two icons and one colour ramp.

This pack hides the vanilla hearts and food bars and makes yellow boss bars invisible for everybody who uses it, and it brings text shaders.
All art was made for this pack. Use, change and share it for non-commercial purposes with credit: "MinecraftKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit" (CC BY-NC 4.0; code: PolyForm Noncommercial 1.0.0). Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
