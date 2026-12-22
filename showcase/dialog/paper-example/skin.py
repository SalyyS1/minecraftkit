#!/usr/bin/env python3
"""Compile the two pages of this plugin: python3 skin.py. Writes src/main/resources/pages/ and out/garden-name-resources.zip."""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / "scripts"), str(HERE.parent)]

import dialog_kit  # noqa: E402
import portraits  # noqa: E402
import scenery  # noqa: E402

HEAD = [{"type": "image", "image": scenery.strip("spring", 236), "x": 12, "y": 14}]
FACE = portraits.portrait("mira", "happy")

SPEC = {"namespace": "garden", "quiet_chat": False, "theme": "spring", "languages": ["en"], "pack_description": "Garden name: dialog skin", "pages": {
    "form": {"title": "Your garden", "size": [260, 218], "margin": 8, "elements": [*HEAD,
        {"type": "text", "x": 16, "y": 59, "w": 228, "align": "center", "text": "What shall we write on the gate?"},
        {"type": "text", "x": 16, "y": 71, "w": 228, "align": "center", "color": "wood:2", "text": "3 to 16 letters, digits or spaces"}],
        "inputs": [{"type": "text", "key": "name", "label": "Name", "label_visible": False, "width": 200, "max_length": 16},
                   {"type": "boolean", "key": "glow", "label": "Glow for a moment"},
                   {"type": "number_range", "key": "height", "label": "Height", "width": 200, "start": 0.8, "end": 1.2, "initial": 1.0, "step": 0.1}],
        "buttons": [{"label": "Save", "icon": "check", "ramp": "leaf", "width": 100, "click": {"custom": "garden:save", "inputs": True}},
                    {"label": "Cancel", "width": 100, "click": {"custom": "garden:cancel"}}]},
    "answer": {"title": "Your garden", "size": [260, 200], "elements": [*HEAD, {"type": "image", "image": FACE, "x": 98, "y": 58},
        {"type": "live", "id": "message", "x": 130, "y": 130, "prefix": ""}, {"type": "live", "id": "name", "x": 130, "y": 144, "font": "body", "color": "petal:1"}],
        "buttons": [{"label": "Close", "width": 100, "click": {"custom": "garden:cancel"}}]}}}

result = dialog_kit.build(SPEC, HERE)
for note in result.notes:
    print("check:", note)
pages = HERE / "src/main/resources/pages"
shutil.rmtree(pages, ignore_errors=True)
pages.mkdir(parents=True)
for path, body in result.paper.items():
    (pages / Path(path).name).write_text(body, encoding="utf-8")
(HERE / "out").mkdir(exist_ok=True)
dialog_kit.write_zip(HERE / "out/garden-name-resources.zip", result.assets)
if "--preview" in sys.argv:
    dialog_kit.preview(result, HERE / "out/preview")
print("pages:", ", ".join(sorted(p.name for p in pages.iterdir())))
