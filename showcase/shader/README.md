# Server Effects

A resource pack for vanilla Minecraft Java **1.21.11** whose shaders are driven by the server. Players install no mod. The server sends a title, an action bar, a boss bar, a text display or an item, and the pack turns it into an animated HUD, a frozen screen, a boss telegraph or a sword with flowing energy.

It is built by `scripts/core_shader_kit.py` of MCKit, the HUD functions too (`live_hud`). Pick your own features and art and you get your own version.

## In the download

- `server-effects-pack.zip`: the resource pack.
- `server-effects-demo.zip`: a data pack that plays every effect by command, plus a small duel arena.
- `ServerEffects.java`: a one-file Paper example (HUD per player, boss mood, ground slam, screen shake, hit direction).

## Try it

1. Copy `server-effects-demo.zip` into the `datapacks` folder of a **test** world and restart the server. It adds the arena dimension and six biomes, which are read at start only.
2. Put `server-effects-pack.zip` into your `resourcepacks` folder and turn it on, or send it as the server resource pack.
3. As an operator: `/function seasons:fx/menu` prints a menu. Click a name to play it.

| Group | Functions (`/function seasons:fx/...`) |
|---|---|
| Text | `text/wave` shake rainbow shine pulse glitch type bounce gradient outline fire frost neon swing |
| Screen | `overlay/low_health` freeze burn poison cinematic speed void hurt fade iris wipe wipe_spring wipe_summer wipe_autumn wipe_winter wipe_hex wipe_blocks wipe_scan wipe_ink vignette low_oxygen radiation sandstorm mana_low off |
| HUD | `hud/on`, `hud/off`: one carved wooden set: plate with health and mana, two cooldown tags, purse, boss beam with Rowan's hammer |
| World | `world/circle` cone lane shockwave portal shield wall runes tech target slash aura boss_slam |
| Sky, for whoever is near | `sky/blood_moon` void storm ember aurora golden_hour off |
| Arena | `arena` takes you there, then `mood/blood_moon` void storm ember aurora golden_hour |
| Items | `item/rift_blade` ember_axe star_orb spirit_mask holo_crystal petal_coin smith_hammer, `item/dissolve` for the mask in your hand |
| Armour | `armor/spring` summer autumn winter |
| Glow | `glow/black` rainbow, `glow/dark_blue` electric, `glow/dark_gray` ember |

Use a world you can throw away. A world remembers its dimensions, so after the demo data pack is removed that world will not start any more. The resource pack has no such effect, and the effects themselves need no dimension.

## Paper example

Compile `ServerEffects.java` against the Paper API with a `plugin.yml` that declares the command `sfx`:

```yaml
name: ServerEffects
version: "1.0"
main: ServerEffects
api-version: "1.21.11"
commands:
  sfx:
    usage: /sfx mood|hud|slam|shake|freeze|wipe|off
    permission: servereffects.use
```

It shows what commands cannot do: a boss mood for one player (boss bar flags and a sky display that only this player sees), a HUD that follows real health, and an arc towards the attacker.

## How it works

- **Placed pictures.** Four almost invisible pixels in each corner of a glyph hold its place and size. The vertex shader reads them, so the picture lands in its corner at every GUI scale, whatever line it was sent in.
- **Trigger colours.** The first hex digits of a text colour are the tint, the second digits say what to do. `#F1F0FD` is white text that waves.
- **The client is the clock.** Title fades and the opacity of a text display are interpolated by the client for every frame. The shader uses them as progress, so one command gives a smooth animation.
- **Marked pixels.** Alpha values from 245 to 253 in an item texture choose an effect for that pixel. The item's tint or dye gives the colour.

## Together with Season Shaders

Only one pack can own a core shader file. `season-shaders-with-effects.zip` in the Season Shaders download is both in one build. `SEASONS.md` describes that pack.

## Build

`python3 build.py [output folder]`, Python 3.9 or newer with NumPy and Pillow. `effects.py` holds the configuration and the data pack, `art.py` the items, `hud_art.py` the HUD and Rowan's hammer mark (an example of a custom sheet), `scripts/effect_sheets.py` the frost, petals, portal and other drawings, `scene.py` the gardens, `module/` the Season Shaders as a module of the kit. No Mojang files are included.

## Without the pack

Every effect carries a second, plain look that the client shows when it does not have the pack: the HUD is a line of text, overlays are a short title, telegraphs and force fields are frames of ordinary characters, painted skies are not there. Only the demo items need the pack; without it they are purple and black cubes.

## Off switch and safety

`overlay/off` clears the screen. No effect flashes fast; the low health pulse runs at 0.9 per second. Give players a setting that stops you from sending overlays.

## Tested

See `showcase.json`. In short: Paper 1.21.11 and the vanilla 1.21.11 client with software rendering. The self-test (`/function seasons:fx/selftest`) looks the same with Sodium 0.8.15 and with Iris 1.10.8 without a shader pack; Sodium logs a note about the fog include file. Not tested: hardware graphics cards and Iris shader packs; the short `slash` effect was not caught on a screenshot with the mods. If you have a real card, `SELFTEST.md` takes four minutes and helps a lot.
