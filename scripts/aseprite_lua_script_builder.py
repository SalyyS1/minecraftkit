"""Turn a JSON drawing spec into a self-contained Aseprite Lua script.

The spec is validated here (the system boundary) and every value is baked into the
script as a Lua literal, so the script needs no ``--script-param`` plumbing and no
JSON library inside Aseprite. The generated script is pure ASCII: non-ASCII text is
emitted as Lua decimal byte escapes.

Spec shape (create a new sprite)::

    {
      "width": 16, "height": 16,
      "palette": {".": "#00000000", "o": "#3b2a1a", "g": "#e8c547ff"},
      "layers": ["outline", "fill"],              # bottom -> top, optional
      "frame_count": 4,                           # optional, inferred from draw/durations
      "durations_ms": [100, 100, 150, 100],       # or one int for every frame
      "draw": [{"layer": "fill", "frame": 0, "x": 0, "y": 0, "rows": ["..oo..", ...]}],
      "tags": [{"name": "idle", "from": 0, "to": 3, "direction": "pingpong"}]
    }

Edit an existing file by passing ``"source": "path/to/file.aseprite"`` instead of
width/height. Frames are 0-based in the spec (Aseprite Lua is 1-based; the script
converts). In ``rows`` every character must be a palette key, except a space, which
means "leave this pixel unchanged".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_CANVAS = 1024
MAX_FRAMES = 256
MAX_LAYERS = 64
MAX_PATCH_PIXELS = 4_000_000
DIRECTIONS = {
    "forward": "AniDir.FORWARD",
    "reverse": "AniDir.REVERSE",
    "pingpong": "AniDir.PING_PONG",
    "pingpong_reverse": "AniDir.PING_PONG_REVERSE",
}
SKIP_CHAR = " "
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")
OK_SENTINEL = "MCKIT_ASEPRITE_OK"


@dataclass
class DrawPatch:
    layer: str
    frame: int
    x: int
    y: int
    width: int
    height: int
    pixels: list[int]  # 0 = skip, otherwise 1-based palette slot


@dataclass
class DrawingSpec:
    output: Path
    source: Path | None
    width: int | None
    height: int | None
    palette: list[tuple[int, int, int, int]]
    palette_keys: list[str]
    layers: list[str]
    frame_count: int
    durations_ms: dict[int, int]
    patches: list[DrawPatch]
    tags: list[dict[str, Any]]
    set_sprite_palette: bool
    warnings: list[str] = field(default_factory=list)


def parse_hex_color(raw: Any, *, where: str) -> tuple[int, int, int, int]:
    """Parse ``#RRGGBB`` or ``#RRGGBBAA`` into an RGBA tuple."""
    if not isinstance(raw, str):
        raise ValueError(f"{where}: colour must be a '#RRGGBB' or '#RRGGBBAA' string.")
    match = _HEX_RE.fullmatch(raw.strip())
    if match is None:
        raise ValueError(f"{where}: invalid colour {raw!r}; expected '#RRGGBB' or '#RRGGBBAA'.")
    rgb = match.group(1)
    alpha = match.group(2) or "ff"
    return int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16), int(alpha, 16)


def _int_field(raw: Any, *, where: str, minimum: int, maximum: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"{where} must be an integer.")
    if raw < minimum or raw > maximum:
        raise ValueError(f"{where} must be between {minimum} and {maximum}; got {raw}.")
    return raw


def _name_field(raw: Any, *, where: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"{where} must be a non-empty string.")
    if len(raw) > 64:
        raise ValueError(f"{where} must be at most 64 characters.")
    # Aseprite 1.3.18.5 writes layer/tag names into its --data JSON without escaping control
    # characters, which makes that JSON unparseable; such names are also useless in an editor.
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in raw):
        raise ValueError(f"{where} must not contain control characters.")
    return raw


def validate_spec(spec: Any, *, output: str | Path) -> DrawingSpec:
    """Validate a drawing spec and normalise it. Raises ``ValueError`` with a precise path on bad input."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object.")
    out_path = Path(output)
    if out_path.suffix.lower() not in {".aseprite", ".ase"}:
        raise ValueError("output must end with .aseprite or .ase.")

    source_raw = spec.get("source")
    source: Path | None = None
    width: int | None = None
    height: int | None = None
    if source_raw is not None:
        if not isinstance(source_raw, str) or not source_raw.strip():
            raise ValueError("spec.source must be a path string.")
        source = Path(source_raw)
        if source.suffix.lower() not in {".aseprite", ".ase"}:
            raise ValueError("spec.source must be an .aseprite/.ase file.")
        if "width" in spec or "height" in spec:
            raise ValueError("Pass either spec.source (edit) or spec.width/height (create), not both.")
    else:
        width = _int_field(spec.get("width"), where="spec.width", minimum=1, maximum=MAX_CANVAS)
        height = _int_field(spec.get("height"), where="spec.height", minimum=1, maximum=MAX_CANVAS)

    raw_palette = spec.get("palette", {})
    if not isinstance(raw_palette, dict):
        raise ValueError("spec.palette must be an object mapping one character to a colour.")
    if len(raw_palette) > 256:
        raise ValueError("spec.palette may hold at most 256 entries.")
    palette_keys: list[str] = []
    palette: list[tuple[int, int, int, int]] = []
    for key, value in raw_palette.items():
        if not isinstance(key, str) or len(key) != 1:
            raise ValueError(f"spec.palette key {key!r} must be exactly one character.")
        if key == SKIP_CHAR:
            raise ValueError("spec.palette must not use ' ' (space): it is reserved for 'leave pixel unchanged'.")
        palette_keys.append(key)
        palette.append(parse_hex_color(value, where=f"spec.palette[{key!r}]"))
    slot_of = {key: index + 1 for index, key in enumerate(palette_keys)}

    raw_layers = spec.get("layers", [])
    if not isinstance(raw_layers, list) or len(raw_layers) > MAX_LAYERS:
        raise ValueError(f"spec.layers must be a list of at most {MAX_LAYERS} names.")
    layers = [_name_field(name, where=f"spec.layers[{i}]") for i, name in enumerate(raw_layers)]
    if len(set(layers)) != len(layers):
        raise ValueError("spec.layers contains duplicate names.")

    raw_durations = spec.get("durations_ms")
    durations: dict[int, int] = {}
    uniform_duration: int | None = None
    if isinstance(raw_durations, list):
        if len(raw_durations) > MAX_FRAMES:
            raise ValueError(f"spec.durations_ms may list at most {MAX_FRAMES} frames.")
        for index, value in enumerate(raw_durations):
            durations[index] = _int_field(value, where=f"spec.durations_ms[{index}]", minimum=1, maximum=65535)
    elif raw_durations is not None:
        uniform_duration = _int_field(raw_durations, where="spec.durations_ms", minimum=1, maximum=65535)

    raw_draw = spec.get("draw", [])
    if not isinstance(raw_draw, list):
        raise ValueError("spec.draw must be a list of patches.")
    patches: list[DrawPatch] = []
    total_pixels = 0
    for index, item in enumerate(raw_draw):
        where = f"spec.draw[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{where} must be an object.")
        layer = _name_field(item.get("layer"), where=f"{where}.layer")
        if layers and layer not in layers and source is None:
            raise ValueError(f"{where}.layer {layer!r} is not declared in spec.layers.")
        frame = _int_field(item.get("frame", 0), where=f"{where}.frame", minimum=0, maximum=MAX_FRAMES - 1)
        limit = MAX_CANVAS - 1
        x = _int_field(item.get("x", 0), where=f"{where}.x", minimum=0, maximum=limit)
        y = _int_field(item.get("y", 0), where=f"{where}.y", minimum=0, maximum=limit)
        rows = item.get("rows")
        if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
            raise ValueError(f"{where}.rows must be a non-empty list of strings.")
        patch_w = max(len(row) for row in rows)
        patch_h = len(rows)
        if width is not None and height is not None and (x + patch_w > width or y + patch_h > height):
            raise ValueError(
                f"{where} ({patch_w}x{patch_h} at {x},{y}) does not fit the {width}x{height} canvas."
            )
        pixels: list[int] = []
        for row_index, row in enumerate(rows):
            for col_index in range(patch_w):
                char = row[col_index] if col_index < len(row) else SKIP_CHAR
                if char == SKIP_CHAR:
                    pixels.append(0)
                    continue
                slot = slot_of.get(char)
                if slot is None:
                    raise ValueError(
                        f"{where}.rows[{row_index}][{col_index}] uses {char!r}, which is not a palette key."
                    )
                pixels.append(slot)
        total_pixels += len(pixels)
        if total_pixels > MAX_PATCH_PIXELS:
            raise ValueError(f"spec.draw exceeds {MAX_PATCH_PIXELS} pixels in total.")
        patches.append(DrawPatch(layer, frame, x, y, patch_w, patch_h, pixels))

    inferred = max(
        [len(durations)] + [patch.frame + 1 for patch in patches] + [1],
    )
    raw_count = spec.get("frame_count")
    frame_count = inferred if raw_count is None else _int_field(
        raw_count, where="spec.frame_count", minimum=1, maximum=MAX_FRAMES
    )
    if frame_count < inferred:
        raise ValueError(f"spec.frame_count={frame_count} is smaller than the frames used ({inferred}).")
    if uniform_duration is not None:
        durations = {index: uniform_duration for index in range(frame_count)}

    raw_tags = spec.get("tags", [])
    if not isinstance(raw_tags, list):
        raise ValueError("spec.tags must be a list.")
    tags: list[dict[str, Any]] = []
    for index, tag in enumerate(raw_tags):
        where = f"spec.tags[{index}]"
        if not isinstance(tag, dict):
            raise ValueError(f"{where} must be an object.")
        name = _name_field(tag.get("name"), where=f"{where}.name")
        start = _int_field(tag.get("from"), where=f"{where}.from", minimum=0, maximum=frame_count - 1)
        end = _int_field(tag.get("to"), where=f"{where}.to", minimum=start, maximum=frame_count - 1)
        direction = tag.get("direction", "forward")
        if direction not in DIRECTIONS:
            raise ValueError(f"{where}.direction must be one of {sorted(DIRECTIONS)}.")
        tags.append({"name": name, "from": start, "to": end, "direction": direction})

    set_palette = spec.get("set_sprite_palette", source is None)
    if not isinstance(set_palette, bool):
        raise ValueError("spec.set_sprite_palette must be a boolean.")
    if set_palette and not palette:
        set_palette = False

    return DrawingSpec(
        output=out_path,
        source=source,
        width=width,
        height=height,
        palette=palette,
        palette_keys=palette_keys,
        layers=layers,
        frame_count=frame_count,
        durations_ms=durations,
        patches=patches,
        tags=tags,
        set_sprite_palette=set_palette,
    )


def lua_string(value: str) -> str:
    """Quote ``value`` as an ASCII-only Lua string literal."""
    out = ['"']
    for byte in value.encode("utf-8"):
        char = chr(byte)
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif 0x20 <= byte < 0x7F:
            out.append(char)
        else:
            out.append(f"\\{byte:03d}")
    out.append('"')
    return "".join(out)


def _lua_int_list(values: list[int]) -> str:
    return "{" + ",".join(str(value) for value in values) + "}"


_LUA_RUNTIME = r"""
local function fail(msg) error("mckit: " .. msg) end

local function find_layer(spr, name)
  for _, layer in ipairs(spr.layers) do
    if layer.name == name then return layer end
  end
  return nil
end

local function ensure_layer(spr, name)
  local layer = find_layer(spr, name)
  if layer then return layer end
  if layer == nil and spr.layers[1] and spr.layers[1].name == "Layer 1" and CREATED and not RENAMED_FIRST then
    RENAMED_FIRST = true
    spr.layers[1].name = name
    return spr.layers[1]
  end
  layer = spr:newLayer()
  layer.name = name
  return layer
end

local function apply_patch(spr, p)
  local layer = find_layer(spr, p.layer)
  if layer == nil then fail("layer not found: " .. p.layer) end
  if layer.isGroup then fail("cannot draw on group layer: " .. p.layer) end
  if p.x + p.w > spr.width or p.y + p.h > spr.height then
    fail("patch on layer " .. p.layer .. " does not fit the canvas")
  end
  local frame = p.frame + 1
  local canvas = Image(spr.spec)
  canvas:clear()
  local cel = layer:cel(frame)
  if cel then canvas:drawImage(cel.image, cel.position) end
  local i = 1
  for y = 0, p.h - 1 do
    for x = 0, p.w - 1 do
      local slot = p.px[i]
      if slot ~= 0 then canvas:drawPixel(p.x + x, p.y + y, COLORS[slot]) end
      i = i + 1
    end
  end
  spr:newCel(layer, frame, canvas, Point(0, 0))
end
"""


def build_lua_script(spec: DrawingSpec) -> str:
    """Render the validated spec as an Aseprite Lua script (pure ASCII)."""
    lines: list[str] = [
        "-- Generated by minecraftkit scripts/aseprite_lua_script_builder.py.",
        "-- Run headless: aseprite -b --script <this file>",
    ]
    colors = ",".join(f"{{{r},{g},{b},{a}}}" for r, g, b, a in spec.palette)
    lines.append(f"local RGBA = {{{colors}}}")
    lines.append("COLORS = {}")
    lines.append("for i, c in ipairs(RGBA) do COLORS[i] = app.pixelColor.rgba(c[1], c[2], c[3], c[4]) end")
    lines.append(f"CREATED = {'false' if spec.source else 'true'}")
    lines.append("RENAMED_FIRST = false")
    lines.append(_LUA_RUNTIME)

    if spec.source is not None:
        lines.append(f"local spr = app.open({lua_string(spec.source.as_posix())})")
        lines.append(f"if spr == nil then fail({lua_string('cannot open ' + spec.source.as_posix())}) end")
        lines.append('if spr.colorMode ~= ColorMode.RGB then fail("sprite must be RGB colour mode") end')
    else:
        lines.append(f"local spr = Sprite({spec.width}, {spec.height}, ColorMode.RGB)")

    if spec.set_sprite_palette:
        lines.append(f"local pal = Palette({len(spec.palette)})")
        lines.append("for i, c in ipairs(RGBA) do pal:setColor(i - 1, Color{r=c[1], g=c[2], b=c[3], a=c[4]}) end")
        lines.append("spr:setPalette(pal)")

    layer_names = list(spec.layers)
    for patch in spec.patches:
        if patch.layer not in layer_names:
            layer_names.append(patch.layer)
    for name in layer_names:
        lines.append(f"ensure_layer(spr, {lua_string(name)})")

    lines.append(f"while #spr.frames < {spec.frame_count} do spr:newEmptyFrame(#spr.frames + 1) end")
    for index, duration in sorted(spec.durations_ms.items()):
        lines.append(f"spr.frames[{index + 1}].duration = {duration / 1000:.3f}")

    for patch in spec.patches:
        lines.append(
            "apply_patch(spr, {"
            f"layer={lua_string(patch.layer)}, frame={patch.frame}, x={patch.x}, y={patch.y}, "
            f"w={patch.width}, h={patch.height}, px={_lua_int_list(patch.pixels)}"
            "})"
        )

    for tag in spec.tags:
        name = lua_string(tag["name"])
        lines.append(f"for _, old in ipairs(spr.tags) do if old.name == {name} then spr:deleteTag(old) break end end")
        lines.append("do")
        lines.append(f"  local tag = spr:newTag({tag['from'] + 1}, {tag['to'] + 1})")
        lines.append(f"  tag.name = {name}")
        lines.append(f"  tag.aniDir = {DIRECTIONS[tag['direction']]}")
        lines.append("end")

    lines.append(f"spr:saveAs({lua_string(spec.output.as_posix())})")
    lines.append(f'print("{OK_SENTINEL} " .. spr.width .. "x" .. spr.height .. " frames=" .. #spr.frames .. " layers=" .. #spr.layers)')
    return "\n".join(lines) + "\n"
