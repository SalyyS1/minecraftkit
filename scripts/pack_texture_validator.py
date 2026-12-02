"""Offline validator for the vanilla resource-pack art this kit exports.

Checks, per pack folder:
  * every ``assets/<ns>/textures/**/*.png`` is a real PNG (signature + IHDR);
  * ``.png.mcmeta`` files parse and their ``animation`` / ``gui.scaling`` / ``palette``
    sections match the documented schema (minecraft.wiki "Resource pack"), and animated
    images divide evenly into frames whose indices exist;
  * item/block atlas textures are power-of-two (warning: vanilla's are, and odd sizes
    are a common mistake) and square per frame (warning);
  * ``items/*.json`` -> ``models/*.json`` -> texture references resolve inside the pack
    (references into the ``minecraft`` namespace are assumed to be vanilla);
  * bitmap font providers point at existing files whose size divides by the ``chars``
    grid, with ``ascent <= height`` and glyphs no larger than 256x256;
  * ``equipment/*.json`` layer textures exist;
  * ``pack.mcmeta`` follows the format-65 split (``min_format``/``max_format`` vs
    ``pack_format``/``supported_formats``).
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ATLAS_TEXTURE_DIRS = ("item", "block")
GUI_SCALING_TYPES = ("stretch", "tile", "nine_slice")
FIRST_MINOR_VERSION_FORMAT = 65


@dataclass(frozen=True)
class PngInfo:
    width: int
    height: int
    bit_depth: int
    color_type: int


def read_png_info(path: Path) -> PngInfo:
    """Read width/height from the IHDR chunk. Raises ``ValueError`` if the file is not a PNG."""
    try:
        with path.open("rb") as handle:
            head = handle.read(33)
    except OSError as error:
        raise ValueError(f"cannot read {path}: {error}") from error
    if len(head) < 33 or head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise ValueError(f"{path.name} is not a PNG file (bad signature or missing IHDR).")
    width, height, bit_depth, color_type = struct.unpack(">IIBB", head[16:26])
    if width == 0 or height == 0:
        raise ValueError(f"{path.name} has a zero dimension.")
    return PngInfo(width, height, bit_depth, color_type)


def is_power_of_two(value: int) -> bool:
    return value > 0 and value & (value - 1) == 0


class _Report:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.findings: list[dict[str, str]] = []
        self.counts = {"textures": 0, "mcmeta": 0, "item_definitions": 0, "models": 0, "fonts": 0, "equipment": 0}

    def add(self, severity: str, rule: str, path: Path, message: str) -> None:
        try:
            shown = path.relative_to(self.root).as_posix()
        except ValueError:
            shown = str(path)
        self.findings.append({"severity": severity, "rule": rule, "path": shown, "message": message})


def _load_json(report: _Report, path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        report.add("error", "json_parse", path, f"invalid JSON: {error}")
        return None


def _is_int(value: Any, minimum: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _check_animation(report: _Report, path: Path, section: Any, info: PngInfo | None) -> None:
    if not isinstance(section, dict):
        report.add("error", "mcmeta_animation", path, "'animation' must be an object.")
        return
    for key in ("width", "height", "frametime"):
        if key in section and not _is_int(section[key], 1):
            report.add("error", "mcmeta_animation", path, f"animation.{key} must be an integer >= 1.")
            return
    if "interpolate" in section and not isinstance(section["interpolate"], bool):
        report.add("error", "mcmeta_animation", path, "animation.interpolate must be a boolean.")
    if info is None:
        return
    width, height = section.get("width"), section.get("height")
    if width is None and height is None:
        width = height = min(info.width, info.height)
    elif width is None:
        width = height
    elif height is None:
        height = width
    if info.width % width or info.height % height:
        report.add(
            "error", "animation_grid", path,
            f"{info.width}x{info.height} image is not divisible into {width}x{height} frames (missing texture in game).",
        )
        return
    frame_count = (info.width // width) * (info.height // height)
    frames = section.get("frames")
    if frames is None:
        return
    if not isinstance(frames, list) or not frames:
        report.add("error", "mcmeta_animation", path, "animation.frames must be a non-empty list.")
        return
    for position, entry in enumerate(frames):
        if isinstance(entry, dict):
            index = entry.get("index")
            if "time" in entry and not _is_int(entry["time"], 1):
                report.add("error", "mcmeta_animation", path, f"animation.frames[{position}].time must be >= 1.")
        else:
            index = entry
        if not _is_int(index, 0):
            report.add("error", "mcmeta_animation", path, f"animation.frames[{position}] needs an integer index >= 0.")
        elif index >= frame_count:
            report.add(
                "error", "animation_frame_index", path,
                f"animation.frames[{position}] references frame {index}, but the image holds {frame_count}.",
            )


def _check_gui(report: _Report, path: Path, section: Any) -> None:
    scaling = section.get("scaling") if isinstance(section, dict) else None
    if not isinstance(scaling, dict):
        report.add("error", "mcmeta_gui", path, "'gui.scaling' must be an object.")
        return
    kind = scaling.get("type", "stretch")
    if kind not in GUI_SCALING_TYPES:
        report.add("error", "mcmeta_gui", path, f"gui.scaling.type must be one of {GUI_SCALING_TYPES}.")
        return
    if kind in ("tile", "nine_slice"):
        for key in ("width", "height"):
            if not _is_int(scaling.get(key), 1):
                report.add("error", "mcmeta_gui", path, f"gui.scaling.{key} is required for type {kind}.")
    if kind == "nine_slice":
        border = scaling.get("border")
        valid = _is_int(border, 0) or (
            isinstance(border, dict) and all(_is_int(border.get(side), 0) for side in ("left", "top", "right", "bottom"))
        )
        if not valid:
            report.add("error", "mcmeta_gui", path, "nine_slice needs border as an int or {left,top,right,bottom}.")


def _check_textures(report: _Report, assets: Path) -> None:
    for png in sorted(assets.glob("*/textures/**/*.png")):
        report.counts["textures"] += 1
        try:
            info: PngInfo | None = read_png_info(png)
        except ValueError as error:
            report.add("error", "png_invalid", png, str(error))
            info = None
        meta_path = png.with_name(png.name + ".mcmeta")
        meta = _load_json(report, meta_path) if meta_path.is_file() else None
        animated = isinstance(meta, dict) and "animation" in meta
        if info is not None:
            category = png.relative_to(assets).parts[2]  # <ns>/textures/<category>/...
            if category in ATLAS_TEXTURE_DIRS:
                frame_w = info.width
                frame_h = info.width if animated else info.height
                if not (is_power_of_two(frame_w) and is_power_of_two(frame_h)):
                    report.add(
                        "warning", "not_power_of_two", png,
                        f"{category} frame {frame_w}x{frame_h} is not power-of-two; vanilla {category} textures all are.",
                    )
                if not animated and info.width != info.height:
                    report.add("warning", "non_square", png, f"{info.width}x{info.height} {category} texture is not square.")
    for meta_path in sorted(assets.glob("*/textures/**/*.png.mcmeta")):
        report.counts["mcmeta"] += 1
        png = meta_path.with_name(meta_path.name[: -len(".mcmeta")])
        meta = _load_json(report, meta_path)
        if meta is None:
            continue
        if not isinstance(meta, dict):
            report.add("error", "mcmeta_root", meta_path, "mcmeta root must be an object.")
            continue
        if not png.is_file():
            report.add("warning", "orphan_mcmeta", meta_path, "no matching .png next to this .mcmeta.")
        try:
            info = read_png_info(png) if png.is_file() else None
        except ValueError:
            info = None
        if "animation" in meta:
            _check_animation(report, meta_path, meta["animation"], info)
        if "gui" in meta:
            _check_gui(report, meta_path, meta["gui"])
        if "palette" in meta:
            palette = meta["palette"]
            if not isinstance(palette, dict) or not isinstance(palette.get("base_palette"), str):
                report.add("error", "mcmeta_palette", meta_path, "palette.base_palette must be a string.")


def _split_id(ref: str, default_ns: str = "minecraft") -> tuple[str, str]:
    namespace, _, path = ref.partition(":") if ":" in ref else (default_ns, "", ref)
    return namespace, path


def _resource_exists(assets: Path, ref: str, kind_dir: str, suffix: str) -> bool | None:
    """True/False when the reference lives in a pack namespace; None for vanilla ``minecraft:`` refs."""
    namespace, path = _split_id(ref)
    target = assets / namespace / kind_dir / f"{path}{suffix}"
    if target.is_file():
        return True
    return None if namespace == "minecraft" else False


def _iter_model_refs(node: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(node, dict):
        if node.get("type") in ("minecraft:model", "model") and isinstance(node.get("model"), str):
            refs.append(node["model"])
        for value in node.values():
            refs.extend(_iter_model_refs(value))
    elif isinstance(node, list):
        for value in node:
            refs.extend(_iter_model_refs(value))
    return refs


def _check_models(report: _Report, assets: Path) -> None:
    for definition in sorted(assets.glob("*/items/**/*.json")):
        report.counts["item_definitions"] += 1
        data = _load_json(report, definition)
        if data is None:
            continue
        if not isinstance(data, dict) or not isinstance(data.get("model"), dict):
            report.add("error", "item_definition", definition, "item definition needs a 'model' object.")
            continue
        for ref in _iter_model_refs(data["model"]):
            if _resource_exists(assets, ref, "models", ".json") is False:
                report.add("error", "missing_model", definition, f"model {ref!r} not found in the pack.")
    for model in sorted(assets.glob("*/models/**/*.json")):
        report.counts["models"] += 1
        data = _load_json(report, model)
        if not isinstance(data, dict):
            continue
        textures = data.get("textures", {})
        if isinstance(textures, dict):
            for slot, ref in textures.items():
                if isinstance(ref, str) and not ref.startswith("#"):
                    if _resource_exists(assets, ref, "textures", ".png") is False:
                        report.add("error", "missing_texture", model, f"texture {slot}={ref!r} not found in the pack.")


def _check_fonts(report: _Report, assets: Path) -> None:
    for font in sorted(assets.glob("*/font/**/*.json")):
        report.counts["fonts"] += 1
        data = _load_json(report, font)
        if data is None:
            continue
        providers = data.get("providers") if isinstance(data, dict) else None
        if not isinstance(providers, list):
            report.add("error", "font_definition", font, "font definition needs a 'providers' list.")
            continue
        for index, provider in enumerate(providers):
            if not isinstance(provider, dict) or provider.get("type") != "bitmap":
                continue
            where = f"providers[{index}]"
            chars, ascent = provider.get("chars"), provider.get("ascent")
            height = provider.get("height", 8)
            if not isinstance(chars, list) or not chars or not all(isinstance(row, str) for row in chars):
                report.add("error", "font_bitmap", font, f"{where}.chars must be a non-empty list of strings.")
                continue
            if not _is_int(ascent, -10_000) or not _is_int(height, 1):
                report.add("error", "font_bitmap", font, f"{where} needs integer ascent and height >= 1.")
                continue
            if ascent > height:
                report.add("error", "font_bitmap", font, f"{where}.ascent {ascent} is higher than height {height}.")
            file_ref = provider.get("file")
            if not isinstance(file_ref, str):
                report.add("error", "font_bitmap", font, f"{where}.file must be a string.")
                continue
            namespace, path = _split_id(file_ref)
            png = assets / namespace / "textures" / path
            if not png.is_file():
                if namespace != "minecraft":
                    report.add("error", "missing_texture", font, f"{where}.file {file_ref!r} not found in the pack.")
                continue
            try:
                info = read_png_info(png)
            except ValueError as error:
                report.add("error", "png_invalid", png, str(error))
                continue
            columns = max(len(row) for row in chars)
            rows = len(chars)
            if info.width % columns or info.height % rows:
                report.add(
                    "error", "font_grid", font,
                    f"{where}: {info.width}x{info.height} image does not split into a {columns}x{rows} glyph grid.",
                )
            elif info.width // columns > 256 or info.height // rows > 256:
                report.add("error", "font_glyph_size", font, f"{where}: glyphs are larger than 256x256.")


def _check_equipment(report: _Report, assets: Path) -> None:
    for equipment in sorted(assets.glob("*/equipment/**/*.json")):
        report.counts["equipment"] += 1
        data = _load_json(report, equipment)
        layers = data.get("layers") if isinstance(data, dict) else None
        if not isinstance(layers, dict):
            report.add("error", "equipment_definition", equipment, "equipment asset needs a 'layers' object.")
            continue
        for layer_type, entries in layers.items():
            if not isinstance(entries, list):
                report.add("error", "equipment_definition", equipment, f"layers.{layer_type} must be a list.")
                continue
            for entry in entries:
                ref = entry.get("texture") if isinstance(entry, dict) else None
                if not isinstance(ref, str):
                    report.add("error", "equipment_definition", equipment, f"layers.{layer_type} entry needs 'texture'.")
                    continue
                namespace, path = _split_id(ref)
                target = assets / namespace / "textures" / "entity" / "equipment" / layer_type / f"{path}.png"
                if not target.is_file() and namespace != "minecraft":
                    report.add("error", "missing_texture", equipment, f"{layer_type} texture {ref!r} not found in the pack.")


def _format_major(value: Any) -> int | None:
    if _is_int(value, 0):
        return value
    if isinstance(value, list) and value and _is_int(value[0], 0):
        return value[0]
    return None


def _check_pack_meta(report: _Report, root: Path) -> None:
    path = root / "pack.mcmeta"
    if not path.is_file():
        report.add("error", "pack_mcmeta_missing", path, "pack.mcmeta is missing; the game will not list this pack.")
        return
    data = _load_json(report, path)
    pack = data.get("pack") if isinstance(data, dict) else None
    if not isinstance(pack, dict):
        report.add("error", "pack_mcmeta", path, "pack.mcmeta needs a 'pack' object.")
        return
    min_major = _format_major(pack.get("min_format"))
    if min_major is not None and min_major >= FIRST_MINOR_VERSION_FORMAT:
        if _format_major(pack.get("max_format")) is None:
            report.add("error", "pack_mcmeta", path, "format >= 65 needs both min_format and max_format.")
        if "supported_formats" in pack:
            report.add("error", "pack_mcmeta", path, "supported_formats is rejected when min_format >= 65.")
    elif min_major is None and _format_major(pack.get("pack_format")) is None:
        report.add("error", "pack_mcmeta", path, "pack.mcmeta needs pack_format (<= 64) or min_format/max_format.")


def validate_pack(root: str | Path) -> dict[str, Any]:
    """Validate a resource pack folder and return ``{ok, counts, findings}``."""
    pack_root = Path(root)
    if not pack_root.is_dir():
        raise ValueError(f"pack folder does not exist: {pack_root}")
    report = _Report(pack_root)
    _check_pack_meta(report, pack_root)
    assets = pack_root / "assets"
    if assets.is_dir():
        _check_textures(report, assets)
        _check_models(report, assets)
        _check_fonts(report, assets)
        _check_equipment(report, assets)
    else:
        report.add("error", "assets_missing", assets, "no assets/ folder in the pack.")
    errors = sum(1 for item in report.findings if item["severity"] == "error")
    warnings = len(report.findings) - errors
    return {
        "ok": errors == 0,
        "pack": str(pack_root),
        "errors": errors,
        "warnings": warnings,
        "counts": report.counts,
        "findings": report.findings,
    }
