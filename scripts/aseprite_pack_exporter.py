"""Write Aseprite art into a plain vanilla resource-pack folder.

Two input modes:
  * ``.aseprite`` source -> Aseprite is run headless to export a vertical sheet + JSON
    (and, for equipment/trims, one sheet per layer via ``--layer``);
  * pre-exported ``sheet_png`` + ``sheet_json`` (works without Aseprite installed).

Asset kinds and where they land (paths verified against misode/mcmeta release assets):
  * ``item``         textures/item/<p>.png (+ .mcmeta), models/item/<p>.json,
                     items/<p>.json (1.21.4+ item model definition)
  * ``texture``      textures/<p>.png (+ .mcmeta), e.g. ``block/ruby_ore``
  * ``gui_sprite``   textures/gui/sprites/<p>.png (+ gui.scaling / animation mcmeta)
  * ``font_glyph``   textures/font/<p>.png and a bitmap provider merged into font/<font>.json
  * ``equipment``    textures/entity/equipment/<layer_type>/<p>.png per layer, equipment/<p>.json
  * ``trim_pattern`` textures/trims/entity/<humanoid|humanoid_leggings>/<p>.png plus, for 26.3+
                     (format >= 97), a palette mcmeta; for 1.21.11/26.1/26.2 an entry in
                     assets/minecraft/atlases/armor_trims.json. Other formats are refused.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import aseprite_cli
import mc_versions
from aseprite_sheet_animation import SheetData, build_animation, load_sheet_json
from pack_texture_validator import read_png_info

KINDS = ("item", "texture", "gui_sprite", "font_glyph", "equipment", "trim_pattern")
EQUIPMENT_LAYER_TYPES = frozenset({
    "humanoid", "humanoid_leggings", "humanoid_baby", "wings", "wolf_body", "horse_body", "llama_body",
    "happy_ghast_body", "nautilus_body", "pig_saddle", "strider_saddle", "camel_saddle", "horse_saddle",
    "donkey_saddle", "mule_saddle", "skeleton_horse_saddle", "zombie_horse_saddle",
})
TRIM_LAYER_TYPES = ("humanoid", "humanoid_leggings")
TRIM_PALETTE_FORMAT = mc_versions.release("26.3")["resource"][0]  # 97: trims/entity textures carry {"palette": {"base_palette": "trim_base"}}
# Before 26.3 the trim textures are listed in the armor_trims atlas. Atlas sources from every active
# pack are combined (minecraft.wiki "Atlas"), so a pack adds one paletted_permutations source.
# The palette key and the 16 permutations below are identical in the vanilla
# assets/minecraft/atlases/armor_trims.json of 1.21.11, 26.1 and 26.2 (misode/mcmeta *-assets tags),
# so only those release formats are accepted; other formats are refused rather than guessed.
TRIM_ATLAS_FORMATS = {mc_versions.release(v)["resource"][0]: name for v, name in (("1.21.11", "1.21.11"), ("26.1", "26.1.x"), ("26.2", "26.2"))}
TRIM_ATLAS_REL = "assets/minecraft/atlases/armor_trims.json"
TRIM_ATLAS_PALETTE_KEY = "minecraft:trims/color_palettes/trim_palette"
TRIM_ATLAS_PERMUTATIONS = {
    material: f"minecraft:trims/color_palettes/{material}"
    for material in (
        "amethyst", "copper", "copper_darker", "diamond", "diamond_darker", "emerald", "gold", "gold_darker",
        "iron", "iron_darker", "lapis", "netherite", "netherite_darker", "quartz", "redstone", "resin",
    )
}
ITEM_PARENTS = {"generated": "minecraft:item/generated", "handheld": "minecraft:item/handheld"}
DEFAULT_MC_VERSION = "26.3"
_NAMESPACE_RE = re.compile(r"^[a-z0-9_.-]+$")
_PATH_RE = re.compile(r"^[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*$")


# Device names Windows refuses as file names regardless of extension (CON.png is still CON).
_WINDOWS_RESERVED = frozenset(
    {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
)


def _check_id(namespace: str, path: str) -> None:
    """Accept only Minecraft resource-location characters, so ids can never leave the pack root.

    fullmatch (not match + '$', which tolerates a trailing newline) with an ASCII charset rules out
    absolute paths, drive letters (':'), backslashes and '..'/'.' segments are rejected explicitly.
    """
    if not isinstance(namespace, str) or not _NAMESPACE_RE.fullmatch(namespace) or namespace in (".", ".."):
        raise ValueError(f"namespace {namespace!r} must match [a-z0-9_.-]+.")
    if not isinstance(path, str) or not _PATH_RE.fullmatch(path):
        raise ValueError(f"name {path!r} must be a lowercase resource path like 'ruby_sword' or 'tools/ruby'.")
    for part in path.split("/"):
        if part in (".", "..") or part.split(".")[0] in _WINDOWS_RESERVED:
            raise ValueError(f"name {path!r} contains the reserved path segment {part!r}.")


def resolve_pack_format(mc_version: str) -> tuple[int, int | None]:
    """Resolve a release id (e.g. '26.3') or numeric format ('97', '97.1') using data/versions.json."""
    if mc_version.strip() in mc_versions.releases():
        return tuple(mc_versions.release(mc_version.strip())["resource"])
    import mcp_server  # local import: mcp_server imports this module's MCP glue

    return mcp_server._resolve_pack_format(mc_version, pack_type="resource", dynamic_caps={})


def pack_mcmeta_payload(fmt: tuple[int, int | None], description: str) -> dict[str, Any]:
    major, minor = fmt
    if major >= 65:
        value: int | list[int] = major if minor is None else [major, minor]
        return {"pack": {"description": description, "min_format": value, "max_format": value}}
    return {"pack": {"description": description, "pack_format": major}}


class _Writer:
    """Tracks every file written so results list exactly what changed."""

    def __init__(self, pack_root: Path, overwrite: bool) -> None:
        self.root = pack_root
        self.overwrite = overwrite
        self.written: list[str] = []
        self.warnings: list[str] = []

    def _target(self, relative: str) -> Path:
        target = self.root / relative
        if target.exists() and not self.overwrite:
            raise FileExistsError(f"{relative} already exists; pass overwrite=true to replace it.")
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def json(self, relative: str, payload: Any) -> None:
        target = self._target(relative)
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.written.append(relative)

    def json_merged(self, relative: str, payload: Any) -> None:
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.written.append(relative)

    def copy(self, relative: str, source: Path) -> None:
        target = self._target(relative)
        shutil.copyfile(source, target)
        self.written.append(relative)

    def remove_stale(self, relative: str) -> None:
        target = self.root / relative
        if target.is_file() and self.overwrite:
            target.unlink()
            self.warnings.append(f"Removed stale {relative} (the new texture is not animated).")


def export_sheet(
    binary: aseprite_cli.AsepriteBinary,
    source: Path,
    out_dir: Path,
    stem: str,
    *,
    layer: str | None = None,
    tag: str | None = None,
    scale: int = 1,
) -> tuple[Path, Path]:
    """Export ``source`` as a vertical sheet + json-array data. Option order matters: --layer/--tag
    apply to the file that follows them, --scale to the files before it."""
    # Absolute paths can never be mistaken for CLI options (a relative "--script.aseprite" could).
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Aseprite source not found: {source}")
    sheet_png = out_dir.resolve() / f"{stem}.png"
    sheet_json = out_dir.resolve() / f"{stem}.json"
    args: list[str] = []
    if layer is not None:
        args += ["--layer", layer]
    if tag is not None:
        args += ["--tag", tag]
    args.append(str(source))
    if scale != 1:
        args += ["--scale", str(scale)]
    args += [
        "--sheet", str(sheet_png), "--sheet-type", "vertical",
        "--data", str(sheet_json), "--format", "json-array", "--list-tags", "--list-layers",
    ]
    aseprite_cli.run_batch(binary, args)
    # Aseprite exits 0 even when it could not open the input, so verify the outputs exist.
    if not sheet_png.is_file() or not sheet_json.is_file():
        raise aseprite_cli.AsepriteRunError(f"Aseprite produced no sheet for {source}.")
    return sheet_png, sheet_json


def _source_layers(binary: aseprite_cli.AsepriteBinary, source: Path, work: Path) -> SheetData:
    _, data = export_sheet(binary, source, work, "_probe")
    return load_sheet_json(data)


def _single_frame(sheet: SheetData, what: str) -> None:
    if len(sheet.frames) != 1:
        raise ValueError(f"{what} must be a single frame; got {len(sheet.frames)} frames.")


def export_to_pack(
    *,
    kind: str,
    pack_dir: str | Path,
    namespace: str,
    name: str,
    source: str | Path | None = None,
    sheet_png: str | Path | None = None,
    sheet_json: str | Path | None = None,
    layer_pngs: dict[str, str] | None = None,
    tag: str | None = None,
    interpolate: bool = False,
    item_parent: str = "generated",
    gui_scaling: dict[str, Any] | None = None,
    font: str = "default",
    glyph_chars: list[str] | None = None,
    glyph_ascent: int | None = None,
    glyph_height: int | None = None,
    equipment_layers: dict[str, str] | None = None,
    mc_version: str = DEFAULT_MC_VERSION,
    description: str = "Generated with minecraftkit + Aseprite",
    overwrite: bool = False,
    aseprite_binary: str | None = None,
) -> dict[str, Any]:
    """Export one asset into ``pack_dir`` and return what was written plus warnings."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}.")
    if not isinstance(interpolate, bool) or not isinstance(overwrite, bool):
        raise ValueError("interpolate and overwrite must be booleans.")
    _check_id(namespace, name)
    if (source is None) == (sheet_png is None and layer_pngs is None):
        raise ValueError("Pass exactly one input: source (.aseprite) or sheet_png+sheet_json / layer_pngs.")
    fmt = resolve_pack_format(mc_version)
    if kind == "trim_pattern" and fmt[0] < TRIM_PALETTE_FORMAT and fmt[0] not in TRIM_ATLAS_FORMATS:
        supported = ", ".join(f"{label} (format {number})" for number, label in TRIM_ATLAS_FORMATS.items())
        raise ValueError(
            f"trim_pattern cannot target {mc_version} (resource format {fmt[0]}): supported are 26.3+ "
            f"(format >= {TRIM_PALETTE_FORMAT}, palette mcmeta) and the armor_trims atlas releases {supported}. "
            "Older releases use different trim texture paths or palette sets, which were not verified."
        )
    pack_root = Path(pack_dir)
    writer = _Writer(pack_root, overwrite)
    base = f"assets/{namespace}"

    meta_rel = "pack.mcmeta"
    if (pack_root / meta_rel).is_file():
        writer.warnings.append("pack.mcmeta already exists and was left untouched.")
    else:
        pack_root.mkdir(parents=True, exist_ok=True)
        writer.json(meta_rel, pack_mcmeta_payload(fmt, description))

    with tempfile.TemporaryDirectory(prefix="mckit-aseprite-") as tmp:
        work = Path(tmp)
        binary = aseprite_cli.locate_aseprite(aseprite_binary) if source is not None else None
        source_path = Path(source) if source is not None else None

        if kind in ("equipment", "trim_pattern"):
            layer_files = _layer_textures(kind, binary, source_path, layer_pngs, equipment_layers, work)
            for layer_type, png in layer_files.items():
                if kind == "equipment":
                    texture_rel = f"{base}/textures/entity/equipment/{layer_type}/{name}.png"
                else:
                    texture_rel = f"{base}/textures/trims/entity/{layer_type}/{name}.png"
                writer.copy(texture_rel, png)
                if kind == "trim_pattern" and fmt[0] >= TRIM_PALETTE_FORMAT:
                    writer.json(texture_rel + ".mcmeta", {"palette": {"base_palette": "trim_base"}})
            if kind == "trim_pattern" and fmt[0] < TRIM_PALETTE_FORMAT:
                _merge_trim_atlas(
                    writer, [f"{namespace}:trims/entity/{layer_type}/{name}" for layer_type in layer_files]
                )
            if kind == "equipment":
                writer.json(
                    f"{base}/equipment/{name}.json",
                    {"layers": {layer: [{"texture": f"{namespace}:{name}"}] for layer in layer_files}},
                )
            else:
                writer.warnings.append(
                    f"Trim patterns also need a data-pack entry data/{namespace}/trim_pattern/{name}.json "
                    f"with asset_id '{namespace}:{name}'; that file is not part of a resource pack."
                )
            return _result(kind, writer, pack_root, fmt, animation=None)

        # The whole timeline is exported; a chosen tag only shapes the mcmeta frame order, which keeps
        # the tag's direction (pingpong etc.) that Aseprite's --tag sheet export would flatten.
        if source_path is not None:
            assert binary is not None
            png_path, json_path = export_sheet(binary, source_path, work, "sheet")
        else:
            if sheet_json is None:
                raise ValueError("sheet_png needs sheet_json (Aseprite --data output).")
            png_path, json_path = Path(sheet_png), Path(sheet_json)
        sheet = load_sheet_json(json_path)
        tag_for_animation = tag
        info = read_png_info(png_path)
        if (info.width, info.height) != (sheet.sheet_w, sheet.sheet_h):
            raise ValueError(
                f"sheet PNG is {info.width}x{info.height} but the JSON says {sheet.sheet_w}x{sheet.sheet_h}."
            )
        animation = build_animation(sheet, tag=tag_for_animation, interpolate=interpolate)
        writer.warnings.extend(animation.warnings)

        if kind == "font_glyph":
            _single_frame(sheet, "font glyph sheets")
            texture_rel = f"{base}/textures/font/{name}.png"
            writer.copy(texture_rel, png_path)
            _merge_font(writer, base, namespace, name, font, glyph_chars, glyph_ascent, glyph_height, info.width, info.height)
            return _result(kind, writer, pack_root, fmt, animation=None)

        if kind == "item":
            texture_rel = f"{base}/textures/item/{name}.png"
        elif kind == "gui_sprite":
            texture_rel = f"{base}/textures/gui/sprites/{name}.png"
        else:
            texture_rel = f"{base}/textures/{name}.png"
        writer.copy(texture_rel, png_path)

        mcmeta: dict[str, Any] = dict(animation.mcmeta or {})
        if kind == "gui_sprite" and gui_scaling is not None:
            mcmeta["gui"] = {"scaling": _validated_gui_scaling(gui_scaling)}
        if mcmeta:
            writer.json(texture_rel + ".mcmeta", mcmeta)
        else:
            writer.remove_stale(texture_rel + ".mcmeta")

        if kind == "item":
            if item_parent not in ITEM_PARENTS:
                raise ValueError(f"item_parent must be one of {sorted(ITEM_PARENTS)}.")
            writer.json(
                f"{base}/models/item/{name}.json",
                {"parent": ITEM_PARENTS[item_parent], "textures": {"layer0": f"{namespace}:item/{name}"}},
            )
            if fmt[0] >= 46:
                writer.json(
                    f"{base}/items/{name}.json",
                    {"model": {"type": "minecraft:model", "model": f"{namespace}:item/{name}"}},
                )
            else:
                writer.warnings.append("Target is older than 1.21.4 (format 46): no items/ definition written.")
        return _result(kind, writer, pack_root, fmt, animation=animation.mcmeta)


def _layer_textures(
    kind: str,
    binary: aseprite_cli.AsepriteBinary | None,
    source: Path | None,
    layer_pngs: dict[str, str] | None,
    equipment_layers: dict[str, str] | None,
    work: Path,
) -> dict[str, Path]:
    allowed = EQUIPMENT_LAYER_TYPES if kind == "equipment" else frozenset(TRIM_LAYER_TYPES)
    result: dict[str, Path] = {}
    if layer_pngs is not None:
        if not isinstance(layer_pngs, dict) or not layer_pngs:
            raise ValueError("layer_pngs must map layer types to PNG paths.")
        for layer_type, png in layer_pngs.items():
            if layer_type not in allowed:
                raise ValueError(f"{layer_type!r} is not a {kind} layer type ({sorted(allowed)}).")
            path = Path(png)
            read_png_info(path)
            result[layer_type] = path
        return result

    assert binary is not None and source is not None
    if equipment_layers is not None and (
        not isinstance(equipment_layers, dict)
        or not all(isinstance(k, str) and isinstance(v, str) for k, v in equipment_layers.items())
    ):
        raise ValueError("equipment_layers must map Aseprite layer names to layer types (strings).")
    probe = _source_layers(binary, source, work)
    _single_frame(probe, f"{kind} sources")
    mapping = equipment_layers or {layer: layer for layer in probe.layers if layer in allowed}
    if not mapping:
        raise ValueError(
            f"No Aseprite layer is named after a {kind} layer type; name layers e.g. 'humanoid' and "
            "'humanoid_leggings' or pass equipment_layers={aseprite_layer: layer_type}."
        )
    for aseprite_layer, layer_type in mapping.items():
        if layer_type not in allowed:
            raise ValueError(f"{layer_type!r} is not a {kind} layer type ({sorted(allowed)}).")
        if aseprite_layer not in probe.layers:
            raise ValueError(f"Aseprite layer {aseprite_layer!r} not found (layers: {probe.layers}).")
        png, _ = export_sheet(binary, source, work, f"layer_{layer_type}", layer=aseprite_layer)
        result[layer_type] = png
    return result


def _merge_trim_atlas(writer: _Writer, textures: list[str]) -> None:
    """Add trim textures to this pack's armor_trims atlas, keeping any sources already there."""
    target = writer.root / TRIM_ATLAS_REL
    data: dict[str, Any] = {"sources": []}
    if target.is_file():
        try:
            data = json.loads(target.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as error:
            raise ValueError(f"{TRIM_ATLAS_REL} is not valid JSON: {error}") from error
        if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
            raise ValueError(f"{TRIM_ATLAS_REL} has no 'sources' list.")
    source = next(
        (
            item for item in data["sources"]
            if isinstance(item, dict)
            and item.get("type") in ("minecraft:paletted_permutations", "paletted_permutations")
            and item.get("palette_key") == TRIM_ATLAS_PALETTE_KEY
            and isinstance(item.get("textures"), list)
        ),
        None,
    )
    if source is None:
        source = {
            "type": "minecraft:paletted_permutations",
            "textures": [],
            "palette_key": TRIM_ATLAS_PALETTE_KEY,
            "permutations": dict(TRIM_ATLAS_PERMUTATIONS),
        }
        data["sources"].append(source)
    for texture in textures:
        if texture not in source["textures"]:
            source["textures"].append(texture)
    writer.json_merged(TRIM_ATLAS_REL, data)


def _validated_gui_scaling(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("gui_scaling must be an object.")
    kind = raw.get("type", "stretch")
    if kind not in ("stretch", "tile", "nine_slice"):
        raise ValueError("gui_scaling.type must be stretch, tile or nine_slice.")
    if kind in ("tile", "nine_slice"):
        for key in ("width", "height"):
            value = raw.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"gui_scaling.{key} (int >= 1) is required for {kind}.")
    if kind == "nine_slice" and "border" not in raw:
        raise ValueError("gui_scaling.border is required for nine_slice.")
    return dict(raw)


def _merge_font(
    writer: _Writer,
    base: str,
    namespace: str,
    name: str,
    font: str,
    chars: list[str] | None,
    ascent: int | None,
    height: int | None,
    image_w: int,
    image_h: int,
) -> None:
    if not isinstance(chars, list) or not chars or not all(isinstance(row, str) and row for row in chars):
        raise ValueError("glyph_chars must be a non-empty list of non-empty strings (one per glyph row).")
    columns, rows = max(len(row) for row in chars), len(chars)
    if image_w % columns or image_h % rows:
        raise ValueError(f"{image_w}x{image_h} glyph sheet does not split into {columns}x{rows} cells.")
    glyph_h = image_h // rows
    if image_w // columns > 256 or glyph_h > 256:
        raise ValueError("Bitmap glyphs must not be larger than 256x256.")
    provider_height = glyph_h if height is None else height
    provider_ascent = (provider_height - 1) if ascent is None else ascent
    if provider_ascent > provider_height:
        raise ValueError(f"glyph_ascent {provider_ascent} is higher than height {provider_height}.")
    font_ns, _, font_path = font.partition(":") if ":" in font else (namespace, "", font)
    _check_id(font_ns, font_path)
    font_rel = f"assets/{font_ns}/font/{font_path}.json"
    target = writer.root / font_rel
    data: dict[str, Any] = {"providers": []}
    if target.is_file():
        try:
            data = json.loads(target.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as error:
            raise ValueError(f"{font_rel} is not valid JSON: {error}") from error
        if not isinstance(data, dict) or not isinstance(data.get("providers"), list):
            raise ValueError(f"{font_rel} has no 'providers' list.")
    file_ref = f"{namespace}:font/{name}.png"
    providers = [p for p in data["providers"] if not (isinstance(p, dict) and p.get("file") == file_ref)]
    claimed = {
        char for p in providers if isinstance(p, dict) and isinstance(p.get("chars"), list)
        for row in p["chars"] if isinstance(row, str) for char in row
    }
    clash = sorted({char for row in chars for char in row if char != "\u0000"} & claimed)
    if clash:
        writer.warnings.append(
            "Characters already mapped by another provider in this font (the earlier provider wins): "
            + ", ".join(f"U+{ord(char):04X}" for char in clash)
        )
    providers.append({
        "type": "bitmap", "file": file_ref, "ascent": provider_ascent, "height": provider_height, "chars": chars,
    })
    data["providers"] = providers
    writer.json_merged(font_rel, data)


def _result(
    kind: str, writer: _Writer, pack_root: Path, fmt: tuple[int, int | None], *, animation: dict[str, Any] | None
) -> dict[str, Any]:
    return {
        "ok": True,
        "kind": kind,
        "pack": str(pack_root),
        "resource_pack_format": fmt[0] if fmt[1] is None else [fmt[0], fmt[1]],
        "written": writer.written,
        "mcmeta": animation,
        "warnings": writer.warnings,
    }
