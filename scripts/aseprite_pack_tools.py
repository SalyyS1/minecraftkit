"""Aseprite -> Minecraft resource-pack pipeline: drawing runner, MCP tool definitions and CLI.

  python scripts/aseprite_pack_tools.py status
  python scripts/aseprite_pack_tools.py draw --spec spec.json --output art/ruby.aseprite [--script-only]
  python scripts/aseprite_pack_tools.py export --kind item --pack out/pack --namespace demo --name ruby \
      --source art/ruby.aseprite
  python scripts/aseprite_pack_tools.py validate --pack out/pack

The MCP server registers :data:`TOOL_DEFINITIONS` and dispatches to :func:`call_tool`.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import aseprite_cli
import aseprite_pack_exporter
from aseprite_lua_script_builder import OK_SENTINEL, build_lua_script, validate_spec
from aseprite_sheet_animation import load_sheet_json
from pack_texture_validator import validate_pack

MAX_PREVIEW_SCALE = 16


def aseprite_status(aseprite_binary: str | None = None) -> dict[str, Any]:
    """Report whether a usable Aseprite is installed, without raising."""
    try:
        binary = aseprite_cli.locate_aseprite(aseprite_binary)
    except aseprite_cli.AsepriteNotFoundError as error:
        return {"available": False, "reason": str(error)}
    return {"available": True, **binary.as_dict()}


def draw_sprite(
    spec: Any,
    output: str,
    *,
    emit_script_only: bool = False,
    preview_scale: int = 8,
    aseprite_binary: str | None = None,
) -> dict[str, Any]:
    """Validate ``spec``, generate the Lua script, and (unless ``emit_script_only``) run it headless.

    On success the .aseprite file is saved at ``output`` and a vertical sheet PNG + JSON are written
    next to it as ``<stem>.sheet.png`` / ``<stem>.sheet.json`` (ready for the pack exporter).
    """
    if not isinstance(preview_scale, int) or isinstance(preview_scale, bool) or not 0 <= preview_scale <= MAX_PREVIEW_SCALE:
        raise ValueError(f"preview_scale must be an integer between 0 and {MAX_PREVIEW_SCALE} (0 = no preview).")
    output_path = Path(output).resolve()
    drawing = validate_spec(spec, output=output_path)
    if drawing.source is not None:
        drawing.source = drawing.source.resolve()
        if not drawing.source.is_file():
            raise FileNotFoundError(f"spec.source not found: {drawing.source}")
    script = build_lua_script(drawing)
    if emit_script_only:
        return {"ok": True, "ran": False, "script": script, "warnings": drawing.warnings}

    binary = aseprite_cli.locate_aseprite(aseprite_binary)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mckit-aseprite-") as tmp:
        script_path = Path(tmp) / "draw.lua"
        script_path.write_text(script, encoding="ascii")
        run = aseprite_cli.run_batch(binary, ["--script", str(script_path)])
        if OK_SENTINEL not in run.stdout:
            raise aseprite_cli.AsepriteRunError(
                f"Aseprite finished without the success marker; output: {(run.stdout + run.stderr).strip()[:1000]}"
            )
        if not output_path.is_file():
            raise aseprite_cli.AsepriteRunError(f"Aseprite did not write {output_path}.")
        stem = output_path.stem
        sheet_png, sheet_json = aseprite_pack_exporter.export_sheet(
            binary, output_path, output_path.parent, f"{stem}.sheet"
        )
        preview_b64: str | None = None
        if preview_scale > 1:
            preview_png, _ = aseprite_pack_exporter.export_sheet(
                binary, output_path, Path(tmp), "preview", scale=preview_scale
            )
            preview_b64 = base64.b64encode(preview_png.read_bytes()).decode("ascii")
        elif preview_scale == 1:
            preview_b64 = base64.b64encode(sheet_png.read_bytes()).decode("ascii")

    sheet = load_sheet_json(sheet_json)
    result: dict[str, Any] = {
        "ok": True,
        "ran": True,
        "aseprite": binary.as_dict(),
        "aseprite_file": str(output_path),
        "sheet_png": str(sheet_png),
        "sheet_json": str(sheet_json),
        "size": {"w": sheet.frames[0].w, "h": sheet.frames[0].h},
        "frames": len(sheet.frames),
        "layers": sheet.layers,
        "tags": sheet.tags,
        "stdout": run.stdout.strip()[-500:],
        "warnings": drawing.warnings,
    }
    if preview_b64 is not None:
        result["preview_png_base64"] = preview_b64
    return result


TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "mc_aseprite_status",
        "title": "Check for Aseprite",
        "description": (
            "Look for an installed Aseprite that can run scripts. Use it before the other Aseprite tools; "
            "returns path and version, or why none was found."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"aseprite_binary": {"type": "string", "description": "Path of the Aseprite program, if it is not found by itself."}},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "mc_aseprite_draw_sprite",
        "title": "Draw pixel art with Aseprite",
        "description": (
            "Draw or edit a pixel-art sprite from a JSON description by running Aseprite. Writes the .aseprite "
            "file, a sheet PNG and its JSON, and returns a preview. emit_script_only=true returns the Lua script "
            "and needs no Aseprite."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object", "description": (
                    "Drawing: width, height, palette {character: #RRGGBB}, layers, durations_ms, tags and draw "
                    "[{layer, frame, x, y, rows}]. A space in a row leaves the pixel unchanged; 'source' edits "
                    "an existing file."
                )},
                "output": {"type": "string", "description": "Path of the .aseprite file to write."},
                "emit_script_only": {"type": "boolean", "default": False, "description": "Return the script without running Aseprite."},
                "preview_scale": {"type": "integer", "default": 8, "minimum": 0, "maximum": MAX_PREVIEW_SCALE, "description": "Enlargement of the preview; 0 for none."},
                "aseprite_binary": {"type": "string", "description": "Path of the Aseprite program, if it is not found by itself."},
            },
            "required": ["spec", "output"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_aseprite_export_pack_asset",
        "title": "Export sprites into a resource pack",
        "description": (
            "Put a sprite into a resource pack folder as an item, texture, GUI sprite, font glyph, equipment or "
            "armor trim, with the matching JSON files. Takes an .aseprite file (needs Aseprite) or a sheet PNG "
            "with its JSON. Returns the files written."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(aseprite_pack_exporter.KINDS), "description": "What the sprite becomes in the pack."},
                "pack_dir": {"type": "string", "description": "Resource pack folder to write into; created if missing."},
                "namespace": {"type": "string", "description": "Resource namespace, e.g. myserver."},
                "name": {"type": "string", "description": "Resource name without ending; may contain folders."},
                "source": {"type": "string", "description": "Input .aseprite file."},
                "sheet_png": {"type": "string", "description": "Exported sheet, used with sheet_json instead of 'source'."},
                "sheet_json": {"type": "string", "description": "Aseprite data file that belongs to sheet_png."},
                "layer_pngs": {"type": "object", "description": "For equipment and trims: PNG path by layer type, e.g. {humanoid: path}."},
                "tag": {"type": "string", "description": "Aseprite tag that sets the order of the frames."},
                "interpolate": {"type": "boolean", "default": False, "description": "Blend between animation frames."},
                "item_parent": {"type": "string", "enum": ["generated", "handheld"], "default": "generated", "description": "Parent model: generated for flat items, handheld for tools."},
                "gui_scaling": {"type": "object", "description": "Scaling for gui_sprite: {type: stretch, tile or nine_slice, width, height, border}."},
                "font": {"type": "string", "default": "default", "description": "Font id for font_glyph."},
                "glyph_chars": {"type": "array", "items": {"type": "string"}, "description": "Characters for font_glyph, one string per glyph row."},
                "glyph_ascent": {"type": "integer", "description": "Glyph ascent; not higher than the height."},
                "glyph_height": {"type": "integer", "description": "Glyph height in pixels."},
                "equipment_layers": {"type": "object", "description": "Aseprite layer name to equipment layer type, when the names differ."},
                "mc_version": {"type": "string", "default": aseprite_pack_exporter.DEFAULT_MC_VERSION, "description": "Minecraft version the pack is for."},
                "description": {"type": "string", "description": "Text for a new pack.mcmeta."},
                "overwrite": {"type": "boolean", "default": False, "description": "Replace existing files."},
                "aseprite_binary": {"type": "string", "description": "Path of the Aseprite program, if it is not found by itself."},
                "validate": {"type": "boolean", "default": True, "description": "Check the pack afterwards."},
            },
            "required": ["kind", "pack_dir", "namespace", "name"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_pack_validate_textures",
        "title": "Check a resource pack folder",
        "description": (
            "Check a resource pack folder: PNG files, animations, GUI scaling, item definitions, models, fonts, "
            "equipment and pack.mcmeta. Returns errors and warnings with file paths."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"pack_dir": {"type": "string", "description": "Resource pack folder that contains pack.mcmeta."}},
            "required": ["pack_dir"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
)

TOOL_NAMES = frozenset(tool["name"] for tool in TOOL_DEFINITIONS)

_EXPORT_KEYS = (
    "kind", "pack_dir", "namespace", "name", "source", "sheet_png", "sheet_json", "layer_pngs", "tag",
    "interpolate", "item_parent", "gui_scaling", "font", "glyph_chars", "glyph_ascent", "glyph_height",
    "equipment_layers", "mc_version", "description", "overwrite", "aseprite_binary",
)


def _optional_str(args: dict[str, Any], key: str) -> str | None:
    value = args.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"'{key}' must be a string.")
    return value


def call_tool(name: str, args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    """Run one tool. Returns ``(payload, images, is_error)``; images are ``(base64, mime)`` pairs."""
    if name == "mc_aseprite_status":
        payload = aseprite_status(_optional_str(args, "aseprite_binary"))
        return payload, [], False
    if name == "mc_pack_validate_textures":
        pack_dir = _optional_str(args, "pack_dir")
        if not pack_dir:
            raise ValueError("'pack_dir' is required.")
        payload = validate_pack(pack_dir)
        return payload, [], False
    if name == "mc_aseprite_draw_sprite":
        output = _optional_str(args, "output")
        if not output:
            raise ValueError("'output' is required.")
        try:
            payload = draw_sprite(
                args.get("spec"),
                output,
                emit_script_only=bool(args.get("emit_script_only", False)),
                preview_scale=args.get("preview_scale", 8),
                aseprite_binary=_optional_str(args, "aseprite_binary"),
            )
        except aseprite_cli.AsepriteNotFoundError as error:
            return {"ok": False, "aseprite_available": False, "error": str(error)}, [], True
        images: list[tuple[str, str]] = []
        preview = payload.pop("preview_png_base64", None)
        if preview:
            images.append((preview, "image/png"))
        return payload, images, False
    if name == "mc_aseprite_export_pack_asset":
        unknown = set(args) - set(_EXPORT_KEYS) - {"validate"}
        if unknown:
            raise ValueError(f"Unknown arguments: {sorted(unknown)}")
        kwargs = {key: args[key] for key in _EXPORT_KEYS if key in args}
        try:
            payload = aseprite_pack_exporter.export_to_pack(**kwargs)
        except aseprite_cli.AsepriteNotFoundError as error:
            return {"ok": False, "aseprite_available": False, "error": str(error)}, [], True
        if args.get("validate", True):
            payload["validation"] = validate_pack(payload["pack"])
            payload["ok"] = payload["validation"]["ok"]
        return payload, [], not payload["ok"]
    raise ValueError(f"Unknown Aseprite pack tool: {name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aseprite -> Minecraft resource pack pipeline.")
    sub = parser.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status", help="Locate Aseprite and print its version.")
    status.add_argument("--aseprite")
    draw = sub.add_parser("draw", help="Draw or edit a sprite from a JSON spec.")
    draw.add_argument("--spec", required=True, type=Path)
    draw.add_argument("--output", required=True)
    draw.add_argument("--script-only", action="store_true", help="Print the Lua script; do not run Aseprite.")
    draw.add_argument("--aseprite")
    export = sub.add_parser("export", help="Export art into a pack folder.")
    export.add_argument("--kind", required=True, choices=aseprite_pack_exporter.KINDS)
    export.add_argument("--pack", required=True)
    export.add_argument("--namespace", required=True)
    export.add_argument("--name", required=True)
    export.add_argument("--source")
    export.add_argument("--sheet-png")
    export.add_argument("--sheet-json")
    export.add_argument("--tag")
    export.add_argument("--mc-version", default=aseprite_pack_exporter.DEFAULT_MC_VERSION)
    export.add_argument("--options", type=Path, help="JSON file with extra exporter options (gui_scaling, glyph_chars...).")
    export.add_argument("--overwrite", action="store_true")
    export.add_argument("--aseprite")
    validate = sub.add_parser("validate", help="Validate a pack folder.")
    validate.add_argument("--pack", required=True)
    ns = parser.parse_args(argv)

    try:
        if ns.command == "status":
            payload = aseprite_status(ns.aseprite)
            print(json.dumps(payload, indent=2))
            return 0 if payload["available"] else 1
        if ns.command == "draw":
            spec = json.loads(ns.spec.read_text(encoding="utf-8"))
            payload = draw_sprite(spec, ns.output, emit_script_only=ns.script_only, preview_scale=0,
                                  aseprite_binary=ns.aseprite)
            if ns.script_only:
                print(payload["script"], end="")
            else:
                print(json.dumps(payload, indent=2))
            return 0
        if ns.command == "export":
            options: dict[str, Any] = {}
            if ns.options is not None:
                options = json.loads(ns.options.read_text(encoding="utf-8"))
                if not isinstance(options, dict):
                    raise ValueError("--options must contain a JSON object.")
            payload = aseprite_pack_exporter.export_to_pack(
                kind=ns.kind, pack_dir=ns.pack, namespace=ns.namespace, name=ns.name, source=ns.source,
                sheet_png=ns.sheet_png, sheet_json=ns.sheet_json, tag=ns.tag, mc_version=ns.mc_version,
                overwrite=ns.overwrite, aseprite_binary=ns.aseprite, **options,
            )
            payload["validation"] = validate_pack(payload["pack"])
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return 0 if payload["validation"]["ok"] else 1
        payload = validate_pack(ns.pack)
        print(json.dumps(payload, indent=2))
        return 0 if payload["ok"] else 1
    except (ValueError, FileNotFoundError, FileExistsError, aseprite_cli.AsepriteNotFoundError,
            aseprite_cli.AsepriteRunError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
