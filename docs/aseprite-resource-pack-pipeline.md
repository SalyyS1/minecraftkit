# Aseprite resource-pack pipeline

An AI agent (or you) can draw Minecraft pixel art in Aseprite headlessly and turn it into a plain
vanilla resource-pack folder. The output is an ordinary pack: no plugin-specific layout, so
Nexo, CraftEngine, ItemsAdder or a server `resource-pack=` URL can consume it as-is.

| Step | MCP tool | CLI (`python scripts/aseprite_pack_tools.py ...`) | Needs Aseprite |
|------|----------|----------------------------------------------------|----------------|
| Check install | `mc_aseprite_status` | `status` | probes for it |
| Draw / edit | `mc_aseprite_draw_sprite` | `draw --spec s.json --output a.aseprite` | yes (`--script-only` / `emit_script_only` does not) |
| Export to pack | `mc_aseprite_export_pack_asset` | `export --kind item --pack out --namespace ns --name id --source a.aseprite` | only with `source`; not with `sheet_png` + `sheet_json` |
| Validate | `mc_pack_validate_textures` | `validate --pack out` | no |

## Finding Aseprite

Order: `aseprite_binary` argument, `ASEPRITE_PATH`, `aseprite` on `PATH`, then the default
installer and Steam paths on Windows, macOS and Linux. The binary must report
`Aseprite 1.3` or newer from `--version`; the pipeline was run end to end with **1.3.18.5**.

LibreSprite is not used. Its `--script` runs JavaScript, not Aseprite Lua, so the generated
scripts cannot run there. LibreSprite documents the same `--sheet`/`--data` export, so you can
export a vertical sheet with it by hand and pass `sheet_png` + `sheet_json` to the exporter;
that path has not been tested.

## Drawing spec

```json
{
  "width": 16, "height": 16,
  "palette": {".": "#00000000", "o": "#3a0b14", "r": "#b3122e", "R": "#e8314f", "w": "#ffd6dd"},
  "layers": ["gem", "shine"],
  "durations_ms": [150, 100, 100, 150],
  "draw": [
    {"layer": "gem", "frame": 0, "x": 4, "y": 3, "rows": ["..oooooo", ".orrRRrro", "..."]},
    {"layer": "shine", "frame": 2, "x": 7, "y": 5, "rows": ["ww", " w"]}
  ],
  "tags": [{"name": "sparkle", "from": 0, "to": 3, "direction": "pingpong"}]
}
```

- Palette keys are single characters mapped to `#RRGGBB` or `#RRGGBBAA`. A **space** in `rows`
  leaves that pixel unchanged, so patches can be layered over existing art.
- Frames are 0-based. `durations_ms` is a list or one number for every frame.
- To edit, replace `width`/`height` with `"source": "art/ruby.aseprite"`. Missing layers are
  created and frames appended. The sprite must be in RGB colour mode.
- Every value is baked into the generated Lua as an ASCII literal, so the script runs with a plain
  `aseprite -b --script draw.lua` and can be read before it runs (`emit_script_only`).

A successful draw writes the `.aseprite` file, a vertical `<stem>.sheet.png` + `<stem>.sheet.json`
next to it, and returns an upscaled PNG preview inline over MCP.

Full example: `tests/fixtures/aseprite/ruby_gem_spec.json`. The `.aseprite`, sheet PNG and
sheet JSON fixtures next to it were made by that spec in Aseprite 1.3.18.5.

## Export kinds

| `kind` | Files written under `assets/<namespace>/` |
|--------|--------------------------------------------|
| `item` | `textures/item/<name>.png` (+ `.mcmeta`), `models/item/<name>.json` (`item/generated` or `item/handheld`), `items/<name>.json` (1.21.4+ item model definition; skipped for older targets) |
| `texture` | `textures/<name>.png` (+ `.mcmeta`), e.g. `name: "block/ruby_ore"` |
| `gui_sprite` | `textures/gui/sprites/<name>.png` + `gui.scaling` (`stretch` / `tile` / `nine_slice`) |
| `font_glyph` | `textures/font/<name>.png` + a `bitmap` provider merged into `font/<font>.json` (`glyph_chars` rows, `ascent` defaults to height − 1) |
| `equipment` | `textures/entity/equipment/<layer_type>/<name>.png` per Aseprite layer named after a layer type (`humanoid`, `humanoid_leggings`, `wings`, `wolf_body`, ...) + `equipment/<name>.json` |
| `trim_pattern` | `textures/trims/entity/<layer>/<name>.png` (layer `humanoid` or `humanoid_leggings`). For 26.3+ (resource format 97) each gets a `{"palette": {"base_palette": "trim_base"}}` mcmeta. For 1.21.11, 26.1 and 26.2 (formats 75, 84, 88) the textures are added to a `paletted_permutations` source in `assets/minecraft/atlases/armor_trims.json` (atlas sources merge across packs; palette key and 16 permutations copied from those releases). Other formats are refused. The data-pack `trim_pattern` entry is your job. |

`pack.mcmeta` is created for `mc_version` (default `26.3` → `min_format`/`max_format` `[97, 1]`)
when it does not exist. An existing one is never touched. Existing asset files are only replaced
with `overwrite: true`. Font JSON is always merged.

## Animation mapping

- Aseprite frame durations (ms) become ticks (÷ 50, rounded, minimum 1). Any rounding is reported.
- The most common tick count (ties: the shorter one) becomes `frametime`. Frames that differ get `{"index", "time"}`.
  A plain uniform strip emits only `frametime`.
- `tag` picks one Aseprite tag. Its direction becomes the `frames` order: `pingpong` 0‑3 plays
  `0,1,2,3,2,1`, and `pingpong_reverse` plays `3,2,1,0,1,2`. Minecraft always loops, so a tag `repeat` count is ignored.
- `width`/`height` are written only when the frame is not the default square (smaller image side).
- `interpolate: true` is passed through.

## Validation

`mc_pack_validate_textures` reports `error`/`warning` findings for:

- PNG signature/IHDR
- animation grid divisibility and frame indices
- `gui.scaling` required fields
- `palette.base_palette`
- non-power-of-two or non-square item/block textures (warning)
- `items/` → `models/` → texture references inside the pack (`minecraft:` references are assumed vanilla)
- bitmap font grids, `ascent <= height` and glyph size <= 256
- equipment layer textures
- the format-65 `pack.mcmeta` rules

## Sources

- Aseprite CLI and Lua API: <https://www.aseprite.org/docs/cli/>, <https://www.aseprite.org/api/>.
  Option order was checked against Aseprite 1.3.18.5: `--layer`/`--tag` apply to the file that
  follows them, and `--scale` to files already opened. Batch mode exits `0` even when the input
  file is missing, so the exporter checks that the outputs exist. A Lua error exits non-zero.
- Texture `.mcmeta` (`animation`, `gui.scaling`), bitmap font provider and equipment asset formats:
  minecraft.wiki "Resource pack", "Font definition" and "Equipment" pages.
- Vanilla file shapes (`items/*.json`, `equipment/diamond.json`, 26.3 trim `.mcmeta`, atlases) and
  resource-pack format numbers: misode/mcmeta `assets` and `summary` branches (26.3 = `[97, 1]`).
