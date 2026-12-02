"""Convert Aseprite ``--data`` sheet JSON into a Minecraft ``.png.mcmeta`` animation section.

Input is the JSON Aseprite writes with ``--sheet ... --data ... --format json-array``
(or ``json-hash``; both are accepted). Frame order comes from Aseprite; each frame's
``frame`` rectangle is mapped to the Minecraft frame index, which counts grid cells
row by row, top to bottom, left to right (minecraft.wiki "Resource pack" > Animation).

Durations: Aseprite stores milliseconds, Minecraft counts game ticks (50 ms). Each
frame is rounded to the nearest tick, minimum 1; any rounding is reported.
Tag directions follow Aseprite's ``frameTags[].direction`` strings:
``forward``, ``reverse``, ``pingpong``, ``pingpong_reverse``.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MS_PER_TICK = 50
TAG_DIRECTIONS = ("forward", "reverse", "pingpong", "pingpong_reverse")


@dataclass(frozen=True)
class SheetFrame:
    x: int
    y: int
    w: int
    h: int
    duration_ms: int


@dataclass
class SheetData:
    sheet_w: int
    sheet_h: int
    frames: list[SheetFrame]
    tags: list[dict[str, Any]]
    layers: list[str]


@dataclass
class AnimationResult:
    mcmeta: dict[str, Any] | None
    frame_w: int
    frame_h: int
    frame_count: int
    sequence: list[int]
    warnings: list[str] = field(default_factory=list)


def _require_int(raw: Any, where: str, *, minimum: int = 0) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < minimum:
        raise ValueError(f"{where} must be an integer >= {minimum}.")
    return raw


def parse_sheet_json(payload: Any) -> SheetData:
    """Validate Aseprite sheet JSON (json-array or json-hash) into :class:`SheetData`."""
    if not isinstance(payload, dict):
        raise ValueError("sheet JSON must be an object with 'frames' and 'meta'.")
    raw_frames = payload.get("frames")
    if isinstance(raw_frames, dict):
        frame_items = list(raw_frames.values())  # json-hash keeps frame order
    elif isinstance(raw_frames, list):
        frame_items = raw_frames
    else:
        raise ValueError("sheet JSON 'frames' must be a list (json-array) or object (json-hash).")
    if not frame_items:
        raise ValueError("sheet JSON has no frames.")
    meta = payload.get("meta")
    if not isinstance(meta, dict) or not isinstance(meta.get("size"), dict):
        raise ValueError("sheet JSON 'meta.size' is missing.")
    sheet_w = _require_int(meta["size"].get("w"), "meta.size.w", minimum=1)
    sheet_h = _require_int(meta["size"].get("h"), "meta.size.h", minimum=1)

    frames: list[SheetFrame] = []
    for index, item in enumerate(frame_items):
        where = f"frames[{index}]"
        if not isinstance(item, dict) or not isinstance(item.get("frame"), dict):
            raise ValueError(f"{where}.frame is missing.")
        if item.get("rotated"):
            raise ValueError(f"{where} is rotated; export without --sheet-pack rotation.")
        if item.get("trimmed"):
            raise ValueError(f"{where} is trimmed; export without --trim so every frame keeps the full canvas.")
        rect = item["frame"]
        frame = SheetFrame(
            x=_require_int(rect.get("x"), f"{where}.frame.x"),
            y=_require_int(rect.get("y"), f"{where}.frame.y"),
            w=_require_int(rect.get("w"), f"{where}.frame.w", minimum=1),
            h=_require_int(rect.get("h"), f"{where}.frame.h", minimum=1),
            duration_ms=_require_int(item.get("duration", 100), f"{where}.duration", minimum=1),
        )
        if frame.x + frame.w > sheet_w or frame.y + frame.h > sheet_h:
            raise ValueError(f"{where} rectangle lies outside the {sheet_w}x{sheet_h} sheet.")
        frames.append(frame)

    tags: list[dict[str, Any]] = []
    for index, tag in enumerate(meta.get("frameTags") or []):
        if not isinstance(tag, dict) or not isinstance(tag.get("name"), str):
            raise ValueError(f"meta.frameTags[{index}] must have a string 'name'.")
        start = _require_int(tag.get("from"), f"meta.frameTags[{index}].from")
        end = _require_int(tag.get("to"), f"meta.frameTags[{index}].to")
        if start > end or end >= len(frames):
            raise ValueError(f"meta.frameTags[{index}] range {start}..{end} is outside the {len(frames)} frames.")
        direction = tag.get("direction", "forward")
        if direction not in TAG_DIRECTIONS:
            raise ValueError(f"meta.frameTags[{index}].direction {direction!r} is not an Aseprite direction.")
        tags.append({"name": tag["name"], "from": start, "to": end, "direction": direction})

    layers = [layer["name"] for layer in meta.get("layers") or [] if isinstance(layer, dict) and "name" in layer]
    return SheetData(sheet_w=sheet_w, sheet_h=sheet_h, frames=frames, tags=tags, layers=layers)


def load_sheet_json(path: Path) -> SheetData:
    try:
        # strict=False: Aseprite emits raw control characters from layer/tag names unescaped.
        payload = json.loads(path.read_text(encoding="utf-8-sig"), strict=False)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read sheet JSON {path}: {error}") from error
    return parse_sheet_json(payload)


def tag_sequence(start: int, end: int, direction: str) -> list[int]:
    """Aseprite frame order for one pass of a tag (pingpong does not repeat its end frames)."""
    forward = list(range(start, end + 1))
    if direction == "forward":
        return forward
    if direction == "reverse":
        return forward[::-1]
    inner_back = forward[-2:0:-1]
    if direction == "pingpong":
        return forward + inner_back
    if direction == "pingpong_reverse":
        backward = forward[::-1]
        return backward + forward[1:-1]
    raise ValueError(f"Unknown tag direction {direction!r}.")


def build_animation(
    sheet: SheetData,
    *,
    tag: str | None = None,
    interpolate: bool = False,
) -> AnimationResult:
    """Build the ``animation`` mcmeta for a sheet; static (single frame) sheets return ``mcmeta=None``."""
    first = sheet.frames[0]
    frame_w, frame_h = first.w, first.h
    if any(frame.w != frame_w or frame.h != frame_h for frame in sheet.frames):
        raise ValueError("All frames must share one size; Minecraft animations need a uniform grid.")
    if sheet.sheet_w % frame_w or sheet.sheet_h % frame_h:
        raise ValueError(
            f"Sheet {sheet.sheet_w}x{sheet.sheet_h} is not divisible by the {frame_w}x{frame_h} frame size."
        )
    columns = sheet.sheet_w // frame_w
    grid_index: list[int] = []
    for index, frame in enumerate(sheet.frames):
        if frame.x % frame_w or frame.y % frame_h:
            raise ValueError(f"frames[{index}] is not aligned to the {frame_w}x{frame_h} grid (use no padding).")
        grid_index.append((frame.y // frame_h) * columns + frame.x // frame_w)
    cell_count = columns * (sheet.sheet_h // frame_h)

    warnings: list[str] = []
    if tag is not None:
        match = next((item for item in sheet.tags if item["name"] == tag), None)
        if match is None:
            known = ", ".join(item["name"] for item in sheet.tags) or "none"
            raise ValueError(f"Tag {tag!r} not found in the sheet (tags: {known}).")
        order = tag_sequence(match["from"], match["to"], match["direction"])
    else:
        order = list(range(len(sheet.frames)))
        if len(sheet.tags) > 1:
            warnings.append("Sheet has several tags but no tag was chosen; exporting every frame in order.")

    sequence: list[int] = []
    ticks: list[int] = []
    for frame_number in order:
        frame = sheet.frames[frame_number]
        exact = frame.duration_ms / MS_PER_TICK
        tick = max(1, round(exact))
        if abs(tick - exact) > 1e-9:
            warnings.append(
                f"Frame {frame_number}: {frame.duration_ms} ms is not a whole number of 50 ms ticks; using {tick} tick(s)."
            )
        sequence.append(grid_index[frame_number])
        ticks.append(tick)

    if cell_count == 1 and len(sequence) == 1:
        return AnimationResult(None, frame_w, frame_h, 1, sequence, warnings)

    counts = Counter(ticks)
    frametime = min(counts, key=lambda tick: (-counts[tick], tick))  # most common; ties -> shorter
    animation: dict[str, Any] = {}
    if interpolate:
        animation["interpolate"] = True
    # Minecraft's default frame is a square of the smaller image side; only spell out other sizes.
    if not (frame_w == frame_h == min(sheet.sheet_w, sheet.sheet_h)):
        animation["width"] = frame_w
        animation["height"] = frame_h
    animation["frametime"] = frametime
    natural = list(range(cell_count))
    if sequence != natural or any(tick != frametime for tick in ticks):
        animation["frames"] = [
            index if tick == frametime else {"index": index, "time": tick}
            for index, tick in zip(sequence, ticks)
        ]
    return AnimationResult({"animation": animation}, frame_w, frame_h, cell_count, sequence, warnings)
