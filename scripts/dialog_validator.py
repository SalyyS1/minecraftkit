#!/usr/bin/env python3
"""Check native Minecraft dialogs (1.21.6 and later, verified against 1.21.11 and 26.4.1).

    dialog_validator.py PATH [--pack RESOURCEPACK] [--json] [--gui 427x240] [--strict]

PATH is a datapack folder, a datapack zip or one dialog JSON file. In a datapack it checks:
  - every data/<namespace>/dialog/**.json against the game's codecs (fields, types, ranges);
  - dialog tags, and every dialog a button, list, tag or `/dialog show` line points to;
  - dialogs written inside .mcfunction files, both `/dialog show <who> {...}` and
    `data modify storage ... set value {...}`, including macro lines;
  - commands behind buttons: input names in templates, trigger objectives, functions, and
    commands that make the client ask for confirmation;
  - layout: widths that do not fit a 320 pixel wide GUI and pages that need scrolling.
A datapack with folders for several versions ("overlays") is checked the way each version sees it.
With --pack (folder or zip, needs Pillow) it also lays every page out with the fonts of the resource pack:
  - characters without a glyph, fonts the pack does not have, bitmap fonts the game refuses to load;
  - art that the scrolling part clips, skinned lines that wrap, button labels that scroll;
  - pages whose text slides off the window picture on some GUI sizes;
  - skinned text that players without the pack would see as boxes.

Levels: `error` = the game rejects it or a click cannot work; `warning` = it loads but will
surprise players; `note` = worth knowing. Exit code 1 on errors (with --strict also on warnings).
Fields the game ignores are reported, because a misspelt optional field fails silently.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

DIALOG_TYPES = {"notice", "confirmation", "multi_action", "server_links", "dialog_list"}
BUILTIN_DIALOGS = {"minecraft:server_links", "minecraft:custom_options", "minecraft:quick_actions"}
BUILTIN_TAGS = {"minecraft:pause_screen_additions", "minecraft:quick_actions"}
STATIC_ACTIONS = {"open_url": "url", "run_command": "command", "suggest_command": "command", "show_dialog": "dialog",
                  "change_page": "page", "copy_to_clipboard": "value", "custom": "id"}
AFTER_ACTIONS = {"close", "none", "wait_for_response"}
COMMON = {"type", "title", "external_title", "can_close_with_escape", "pause", "after_action", "body", "inputs"}
EXTRA = {"notice": {"action"}, "confirmation": {"yes", "no"}, "multi_action": {"actions", "exit_action", "columns"},
         "server_links": {"exit_action", "columns", "button_width"},
         "dialog_list": {"dialogs", "exit_action", "columns", "button_width"}}
# Commands every player may run and the client sends without asking.
OPEN_COMMANDS = {"trigger", "help", "list", "random"}
SIGNED_COMMANDS = {"msg", "tell", "w", "teammsg", "tm", "me", "say"}
OPERATOR_COMMANDS = {
    "advancement", "attribute", "bossbar", "clear", "clone", "compute", "damage", "data", "datapack", "dialog", "effect", "enchant",
    "execute", "experience", "fill", "fillbiome", "forceload", "function", "gamemode", "gamerule", "give", "item", "kill",
    "loot", "particle", "place", "playsound", "posteffect", "recipe", "return", "ride", "rotate", "schedule", "scoreboard", "setblock",
    "spawnpoint", "spectate", "spreadplayers", "stopsound", "summon", "swing", "tag", "team", "teleport", "tellraw", "tick", "time",
    "title", "tp", "weather", "worldborder", "xp", "op", "deop", "ban", "kick", "stop", "whitelist"}
CONTENT_KEYS = {"text", "translate", "score", "selector", "keybind", "nbt", "object", "sprite", "player"}
VARIABLE = re.compile(r"\$\(([^)]*)\)")
IDENTIFIER = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+")
MIN_GUI_WIDTH = 320


class Unknown:
    """A value filled in by a function macro: any type, so no check applies."""

    def __repr__(self) -> str:
        return "<macro value>"


UNKNOWN = Unknown()


# ---- SNBT ------------------------------------------------------------------------------------
class SnbtError(ValueError):
    pass


class Snbt:
    """Reader for the part of SNBT that dialogs use. JSON is a subset of it."""

    def __init__(self, source: str, pos: int = 0):
        self.s, self.i = source, pos

    def space(self) -> None:
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def peek(self) -> str:
        self.space()
        if self.i >= len(self.s):
            raise SnbtError("unexpected end")
        return self.s[self.i]

    def take(self, char: str) -> None:
        if self.peek() != char:
            raise SnbtError(f"expected {char!r} at column {self.i + 1}, found {self.s[self.i]!r}")
        self.i += 1

    def value(self) -> Any:
        char = self.peek()
        if char == "{":
            return self.compound()
        if char == "[":
            return self.array()
        if char in "\"'":
            return self.string()
        if self.s.startswith("$(", self.i):
            end = self.s.find(")", self.i)
            if end < 0:
                raise SnbtError("unterminated macro variable")
            self.i = end + 1
            rest = re.match(r"[A-Za-z0-9_.$()+-]*", self.s[self.i:])
            self.i += rest.end() if rest else 0
            return UNKNOWN
        match = re.compile(r"[A-Za-z0-9_.$()+-]+").match(self.s, self.i)
        if not match:
            raise SnbtError(f"unexpected {char!r} at column {self.i + 1}")
        self.i = match.end()
        return self.scalar(match.group())

    @staticmethod
    def scalar(word: str) -> Any:
        if "$(" in word:
            return UNKNOWN
        if word in ("true", "false"):
            return word == "true"
        number = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([bBsSlLfFdD]?)", word)
        if not number:
            return word
        digits, suffix = number.groups()
        if suffix in ("b", "B") and digits in ("0", "1"):
            return digits == "1"
        return float(digits) if suffix in tuple("fFdD") or re.search(r"[.eE]", digits) else int(digits)

    def string(self) -> str:
        quote, out = self.s[self.i], []
        self.i += 1
        while self.i < len(self.s):
            char = self.s[self.i]
            self.i += 1
            if char == quote:
                return "".join(out)
            if char == "\\":
                char = self.s[self.i:self.i + 1]
                self.i += 1
                size = {"x": 2, "u": 4, "U": 8}.get(char)
                if size:
                    try:
                        out.append(chr(int(self.s[self.i:self.i + size], 16)))
                    except ValueError as error:
                        raise SnbtError("bad unicode escape") from error
                    self.i += size
                    continue
                char = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "s": " "}.get(char, char)
            out.append(char)
        raise SnbtError("unterminated string")

    def compound(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        self.take("{")
        while self.peek() != "}":
            if self.s[self.i] in "\"'":
                key = self.string()
            else:
                match = re.compile(r"[A-Za-z0-9_.+-]+").match(self.s, self.i)
                if not match:
                    raise SnbtError(f"expected a key at column {self.i + 1}")
                key, self.i = match.group(), match.end()
            self.take(":")
            out[key] = self.value()
            if self.peek() == ",":
                self.i += 1
        self.take("}")
        return out

    def array(self) -> list[Any]:
        out = []
        self.take("[")
        typed = re.compile(r"[BIL];").match(self.s, self.i)
        if typed:
            self.i = typed.end()
        while self.peek() != "]":
            out.append(self.value())
            if self.peek() == ",":
                self.i += 1
        self.take("]")
        return out


def full_id(value: str) -> str:
    return value if ":" in value else f"minecraft:{value}"


def short(value: Any) -> Any:
    return value.removeprefix("minecraft:") if isinstance(value, str) else value


# ---- one dialog ------------------------------------------------------------------------------
class DialogChecker:
    """Collects findings for one dialog. References are gathered for the datapack pass."""

    def __init__(self, source: str, gui: tuple[int, int] = (427, 240)):
        self.source, self.gui = source, gui
        self.findings: list[dict[str, str]] = []
        self.dialogs: list[tuple[str, str]] = []
        self.commands: list[tuple[str, str]] = []

    def add(self, level: str, code: str, where: str, message: str) -> None:
        self.findings.append({"level": level, "code": code, "file": self.source, "where": where or "/", "message": message})

    def need(self, node: dict, key: str, where: str) -> bool:
        if key in node:
            return True
        self.add("error", "missing-field", where, f"required field `{key}` is missing")
        return False

    def known(self, node: dict, allowed: set[str], where: str) -> None:
        for key in node:
            if key not in allowed:
                self.add("warning", "unknown-field", f"{where}/{key}", "the game ignores this field; check the spelling")

    def boolean(self, node: dict, key: str, where: str) -> None:
        if key in node and not isinstance(node[key], (bool, Unknown)):
            self.add("error", "wrong-type", f"{where}/{key}", "must be true or false")

    def number(self, node: dict, key: str, where: str, low: float | None = None, high: float | None = None, whole: bool = True) -> None:
        value = node.get(key)
        if key not in node or isinstance(value, Unknown):
            return
        if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)):
            self.add("error", "wrong-type", f"{where}/{key}", f"must be a {'whole ' if whole else ''}number")
        elif (low is not None and value < low) or (high is not None and value > high):
            self.add("error", "out-of-range", f"{where}/{key}", f"{value} is outside {low}..{'' if high is None else high}")

    def string(self, node: dict, key: str, where: str) -> None:
        if key in node and not isinstance(node[key], (str, Unknown)):
            self.add("error", "wrong-type", f"{where}/{key}", "must be a string")

    def wide(self, width: Any, where: str) -> None:
        if isinstance(width, int) and not isinstance(width, bool) and width > MIN_GUI_WIDTH - 10:
            self.add("warning", "too-wide", where, f"{width} px does not fit the smallest GUI ({MIN_GUI_WIDTH} px); use 310 or less")

    # text ------------------------------------------------------------------------------------
    def component(self, value: Any, where: str) -> None:
        if isinstance(value, (str, Unknown)):
            return
        if isinstance(value, list):
            if not value:
                self.add("error", "bad-text", where, "a text component list must not be empty")
            for i, part in enumerate(value):
                self.component(part, f"{where}/{i}")
            return
        if not isinstance(value, dict):
            self.add("error", "bad-text", where, "must be a text component (string, list or object)")
            return
        if not CONTENT_KEYS & set(value):
            self.add("error", "bad-text", where, "no content field such as `text` or `translate`")
        if "text" in value and not isinstance(value["text"], (str, Unknown)):
            self.add("error", "bad-text", f"{where}/text", "must be a string, also for numbers")
        for old, new in (("clickEvent", "click_event"), ("hoverEvent", "hover_event")):
            if old in value:
                self.add("error", "old-field", f"{where}/{old}", f"renamed to `{new}` in 1.21.5; the old name is ignored")
        for kind in ("score", "selector", "nbt"):
            if kind in value and not isinstance(value.get("object"), str):
                self.add("warning", "unresolved-text", f"{where}/{kind}",
                         "dialogs are sent as written, the server does not fill in this component; insert the value with a macro")
        event = value.get("click_event")
        if isinstance(event, dict):
            self.click(event, event.get("action"), f"{where}/click_event", {"action"}, {})
        for i, part in enumerate(value.get("extra", []) if isinstance(value.get("extra"), list) else []):
            self.component(part, f"{where}/extra/{i}")
        for i, part in enumerate(value.get("with", []) if isinstance(value.get("with"), list) else []):
            if isinstance(part, (dict, list)):
                self.component(part, f"{where}/with/{i}")

    @classmethod
    def plain(cls, value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "".join(cls.plain(v) for v in value)
        if isinstance(value, dict):
            own = value.get("text") if isinstance(value.get("text"), str) else "o" if "object" in value else "some words" if "translate" in value else ""
            return own + "".join(cls.plain(v) for v in value.get("extra", []) if not isinstance(v, Unknown))
        return "00"

    def lines(self, value: Any, width: int) -> int:
        """Rough line count with the default font, about 5.6 px a character."""
        return sum(max(1, math.ceil(len(line) * 5.6 / max(8, width - 8))) for line in self.plain(value).split("\n"))

    # actions ---------------------------------------------------------------------------------
    def click(self, node: dict, kind: Any, where: str, allowed: set[str], inputs: dict[str, str]) -> None:
        if isinstance(kind, Unknown):
            return
        kind = short(kind)
        if kind == "open_file":
            self.add("error", "bad-action", where, "`open_file` is not allowed from a server")
            return
        field = STATIC_ACTIONS.get(kind)
        if field is None:
            self.add("error", "bad-action", where, f"unknown action type {kind!r}")
            return
        self.known(node, allowed | {field} | ({"payload"} if kind == "custom" else set()), where)
        if not self.need(node, field, where):
            return
        value, at = node[field], f"{where}/{field}"
        if isinstance(value, Unknown):
            return
        if kind == "change_page":
            self.number(node, field, where, 1)
            self.add("note", "no-effect", where, "`change_page` does nothing in a dialog")
        elif kind == "show_dialog":
            if isinstance(value, dict):
                self.dialog(value, at)
            elif isinstance(value, str):
                self.dialogs.append((value, at))
            else:
                self.add("error", "wrong-type", at, "must be a dialog id or an inline dialog")
        elif not isinstance(value, str):
            self.add("error", "wrong-type", at, "must be a string")
        elif kind == "open_url" and not re.match(r"https?://", value):
            self.add("error", "bad-url", at, "only http and https links open")
        elif kind in ("run_command", "suggest_command"):
            if any(c == "\u00a7" or ord(c) < 32 or ord(c) == 127 for c in value):
                self.add("error", "bad-command", at, "contains a character that chat does not allow")
            if kind == "suggest_command":
                self.add("note", "no-effect", where, "`suggest_command` needs a chat screen; from a dialog it inserts nothing")
            else:
                self.command(value, at)
        elif kind == "custom" and not IDENTIFIER.fullmatch(value):
            self.add("error", "bad-id", at, f"{value!r} is not a valid id")

    def command(self, command: str, where: str) -> None:
        self.commands.append((command, where))
        word = short(command.strip().removeprefix("/").split(" ")[0])
        if word in SIGNED_COMMANDS:
            self.add("warning", "signed-command", where, f"`/{word}` sends chat in the player's name; the client refuses to run it from a button")
        elif word in OPERATOR_COMMANDS:
            self.add("warning", "operator-command", where,
                     f"`/{word}` needs operator rights: normal players get an error and operators see a confirmation screen; use `trigger`")

    def action(self, node: Any, where: str, inputs: dict[str, str]) -> None:
        if isinstance(node, Unknown):
            return
        if not isinstance(node, dict):
            self.add("error", "wrong-type", where, "must be an object")
            return
        if not self.need(node, "type", where):
            return
        kind = short(node["type"])
        if kind == "dynamic/run_command":
            self.known(node, {"type", "template"}, where)
            if self.need(node, "template", where) and isinstance(node["template"], str):
                self.template(node["template"], f"{where}/template", inputs)
        elif kind == "dynamic/custom":
            self.known(node, {"type", "id", "additions"}, where)
            if self.need(node, "id", where) and isinstance(node["id"], str) and not IDENTIFIER.fullmatch(node["id"]):
                self.add("error", "bad-id", f"{where}/id", f"{node['id']!r} is not a valid id")
            for key in node.get("additions", {}) if isinstance(node.get("additions"), dict) else {}:
                if key in inputs:
                    self.add("warning", "overwritten", f"{where}/additions/{key}", "an input with the same key replaces this value")
        else:
            self.click(node, kind, where, {"type"}, inputs)

    def template(self, template: str, where: str, inputs: dict[str, str]) -> None:
        names = VARIABLE.findall(template)
        if template.count("$(") != len(names):
            self.add("error", "bad-template", where, "unterminated `$(`")
            return
        if not names:
            self.add("error", "bad-template", where, "a template needs at least one `$(input)`; use run_command for a fixed command")
            return
        for name in names:
            if not re.fullmatch(r"\w+", name):
                self.add("error", "bad-template", where, f"`$({name})`: names may only use letters, digits and _")
            elif name not in inputs:
                self.add("warning", "unknown-input", where, f"`$({name})` matches no input key and becomes empty")
        for name, kind in inputs.items():
            if name not in names:
                self.add("note", "unused-input", where, f"input `{name}` is not sent by this button")
            elif kind == "text":
                before = template.split(f"$({name})")[0]
                quoted = len(re.findall(r'(?<!\\)"', before)) % 2 or len(re.findall(r"(?<!\\)'", before)) % 2
                if not quoted:
                    self.add("note", "bare-text", where, f"text input `{name}` is outside quotes: spaces or letters may break the command")
                if quoted and re.match(r"/?(minecraft:)?function\b", template):
                    self.add("warning", "macro-injection", where,
                             f"text input `{name}` becomes a macro argument; macros insert it raw, so quotes can change the command. Store it with /data modify instead")
        self.command(template, where)

    def button(self, node: Any, where: str, inputs: dict[str, str], after: Any, extra: frozenset[str] = frozenset()) -> None:
        if isinstance(node, Unknown):
            return
        if not isinstance(node, dict):
            self.add("error", "wrong-type", where, "a button must be an object")
            return
        self.known(node, {"label", "tooltip", "width", "action"} | extra, where)
        if self.need(node, "label", where):
            self.component(node["label"], f"{where}/label")
        if "tooltip" in node:
            self.component(node["tooltip"], f"{where}/tooltip")
        self.number(node, "width", where, 1, 1024)
        self.wide(node.get("width"), f"{where}/width")
        if "action" in node:
            self.action(node["action"], f"{where}/action", inputs)
        elif after == "none":
            label = node.get("label")
            tile = isinstance(label, dict) and "font" in label and isinstance(label.get("text"), str) and set(label) <= {"text", "font", "color", "shadow_color"}
            if not (tile and "tooltip" not in node and all(private(c) or c.isspace() for c in VARIABLE.sub("", label["text"]))):                     # a picture without words that fills a gap in a grid of tiles
                self.add("warning", "dead-button", where, "no action and after_action `none`: clicking does nothing")
        elif after == "wait_for_response":
            self.add("warning", "stuck-button", where, "no action and after_action `wait_for_response`: the player waits for an answer that never comes")

    # body and inputs -------------------------------------------------------------------------
    def body(self, node: Any, where: str) -> int:
        """Returns the estimated height."""
        if isinstance(node, Unknown):
            return 0
        if not isinstance(node, dict):
            self.add("error", "wrong-type", where, "a body element must be an object")
            return 0
        kind = short(node.get("type"))
        if kind == "plain_message":
            self.known(node, {"type", "contents", "width"}, where)
            if not self.need(node, "contents", where):
                return 0
            self.component(node["contents"], f"{where}/contents")
            self.number(node, "width", where, 1, 1024)
            self.wide(node.get("width"), f"{where}/width")
            width = node.get("width", 200)
            return self.lines(node["contents"], width if isinstance(width, int) else 200) * 9 + 8
        if kind == "item":
            self.known(node, {"type", "item", "description", "show_decorations", "show_tooltip", "width", "height"}, where)
            if self.need(node, "item", where) and isinstance(node["item"], dict):
                stack = node["item"]
                self.known(stack, {"id", "count", "components"}, f"{where}/item")
                self.need(stack, "id", f"{where}/item")
                self.number(stack, "count", f"{where}/item", 1, 99)
            elif "item" in node and not isinstance(node["item"], Unknown):
                self.add("error", "wrong-type", f"{where}/item", "must be an item stack object such as {\"id\": \"minecraft:apple\"}")
            for key in ("show_decorations", "show_tooltip"):
                self.boolean(node, key, where)
            for key in ("width", "height"):
                self.number(node, key, where, 1, 256)
                if isinstance(node.get(key), int) and node[key] > 16:
                    self.add("note", "item-size", f"{where}/{key}", "only reserves space; the item is always drawn at 16x16 in the top left corner")
            height = node.get("height", 16)
            text = node.get("description")
            if text is None:
                return height if isinstance(height, int) else 16
            compact = isinstance(text, dict) and "contents" in text
            contents, width = (text["contents"], text.get("width", 200)) if compact else (text, 200)
            self.component(contents, f"{where}/description")
            if compact:
                self.known(text, {"contents", "width"}, f"{where}/description")
                self.number(text, "width", f"{where}/description", 1, 1024)
                self.wide(width + 18 if isinstance(width, int) else None, f"{where}/description/width")
            return max(height if isinstance(height, int) else 16, self.lines(contents, width if isinstance(width, int) else 200) * 9 + 8)
        if not isinstance(node.get("type"), Unknown):
            self.add("error", "bad-type", where, f"unknown body type {kind!r}; use plain_message or item")
        return 0

    def input(self, node: Any, where: str, seen: dict[str, str]) -> int:
        if isinstance(node, Unknown):
            return 0
        if not isinstance(node, dict):
            self.add("error", "wrong-type", where, "an input must be an object")
            return 0
        kind = short(node.get("type"))
        if self.need(node, "key", where) and isinstance(node["key"], str):
            if not re.fullmatch(r"\w*", node["key"]):
                self.add("error", "bad-key", f"{where}/key", f"{node['key']!r}: only letters, digits and _ are allowed")
            if node["key"] in seen:
                self.add("warning", "duplicate-key", f"{where}/key", f"key {node['key']!r} is used twice; the last input wins")
            seen[node["key"]] = str(kind)
        if self.need(node, "label", where):
            self.component(node["label"], f"{where}/label")
        fields = {"type", "key", "label"}
        if kind != "boolean":
            self.number(node, "width", where, 1, 1024)
            self.wide(node.get("width"), f"{where}/width")
            fields.add("width")
        if kind == "text":
            self.known(node, fields | {"label_visible", "initial", "max_length", "multiline"}, where)
            self.boolean(node, "label_visible", where)
            self.string(node, "initial", where)
            self.number(node, "max_length", where, 1)
            limit = node.get("max_length", 32)
            if isinstance(node.get("initial"), str) and isinstance(limit, int) and len(node["initial"]) > limit:
                self.add("error", "too-long", f"{where}/initial", f"longer than max_length {limit}")
            height = 20
            if "multiline" in node and isinstance(node["multiline"], dict):
                multi = node["multiline"]
                self.known(multi, {"max_lines", "height"}, f"{where}/multiline")
                self.number(multi, "max_lines", f"{where}/multiline", 1)
                self.number(multi, "height", f"{where}/multiline", 1, 512)
                rows = multi.get("max_lines", 4)
                height = multi.get("height", min(9 * rows + 8, 512) if isinstance(rows, int) else 44)
                height = height if isinstance(height, int) else 44
            return height + (13 if node.get("label_visible", True) else 0)
        if kind == "boolean":
            self.known(node, fields | {"initial", "on_true", "on_false"}, where)
            self.boolean(node, "initial", where)
            self.string(node, "on_true", where)
            self.string(node, "on_false", where)
            return 17
        if kind == "single_option":
            self.known(node, fields | {"label_visible", "options"}, where)
            self.boolean(node, "label_visible", where)
            if self.need(node, "options", where) and not isinstance(node["options"], Unknown):
                options = node["options"]
                if not isinstance(options, list) or not options:
                    self.add("error", "wrong-type", f"{where}/options", "must be a list with at least one option")
                    options = []
                for i, option in enumerate(options):
                    if isinstance(option, dict):
                        self.known(option, {"id", "display", "initial"}, f"{where}/options/{i}")
                        self.need(option, "id", f"{where}/options/{i}")
                        self.string(option, "id", f"{where}/options/{i}")
                        self.boolean(option, "initial", f"{where}/options/{i}")
                        if "display" in option:
                            self.component(option["display"], f"{where}/options/{i}/display")
                    elif not isinstance(option, (str, Unknown)):
                        self.add("error", "wrong-type", f"{where}/options/{i}", "must be a string or an object with `id`")
                if sum(isinstance(o, dict) and o.get("initial") is True for o in options) > 1:
                    self.add("error", "multiple-initial", f"{where}/options", "only one option may be initial")
            return 20
        if kind == "number_range":
            self.known(node, fields | {"label_format", "start", "end", "initial", "step"}, where)
            self.string(node, "label_format", where)
            for key in ("start", "end"):
                self.need(node, key, where)
            for key in ("start", "end", "initial", "step"):
                self.number(node, key, where, whole=False)
            values = [node.get(k) for k in ("start", "end", "initial", "step")]
            plain = [v if isinstance(v, (int, float)) and not isinstance(v, bool) else None for v in values]
            start, end, initial, step = plain
            if start is not None and end is not None and initial is not None and not min(start, end) <= initial <= max(start, end):
                self.add("error", "out-of-range", f"{where}/initial", f"{initial} is outside {start}..{end}")
            if step is not None and step <= 0:
                self.add("error", "out-of-range", f"{where}/step", "must be greater than 0")
            if start is not None and end is not None and step and values[2] is None and ((start + end) / 2 - start) % step:
                self.add("warning", "odd-steps", where, "without `initial`, steps count from the middle of the range; set `initial` to a value on your grid")
            return 20
        if not isinstance(node.get("type"), Unknown):
            self.add("error", "bad-type", where, f"unknown input type {kind!r}; use text, boolean, single_option or number_range")
        return 0

    # dialog ----------------------------------------------------------------------------------
    def dialog(self, node: Any, where: str = "") -> None:
        if not isinstance(node, dict):
            self.add("error", "wrong-type", where, "a dialog must be an object")
            return
        if not self.need(node, "type", where) or isinstance(node["type"], Unknown):
            return
        kind = short(node["type"])
        if kind not in DIALOG_TYPES:
            self.add("error", "bad-type", f"{where}/type", f"unknown dialog type {kind!r}; use one of {', '.join(sorted(DIALOG_TYPES))}")
            return
        self.known(node, COMMON | EXTRA[kind], where)
        if self.need(node, "title", where):
            self.component(node["title"], f"{where}/title")
        if "external_title" in node:
            self.component(node["external_title"], f"{where}/external_title")
        self.boolean(node, "pause", where)
        self.boolean(node, "can_close_with_escape", where)
        after = node.get("after_action", "close")
        if isinstance(after, str) and after not in AFTER_ACTIONS:
            self.add("error", "bad-value", f"{where}/after_action", f"{after!r}: use close, none or wait_for_response")
        if after == "none" and node.get("pause", True) is True:
            self.add("error", "pause-none", f"{where}/after_action", "after_action `none` needs `pause`: false (pause is true by default)")

        heights = []
        body = node.get("body", [])
        for i, part in enumerate(body if isinstance(body, list) else [body]):
            heights.append(self.body(part, f"{where}/body/{i}" if isinstance(body, list) else f"{where}/body"))
        inputs: dict[str, str] = {}
        if not isinstance(node.get("inputs", []), (list, Unknown)):
            self.add("error", "wrong-type", f"{where}/inputs", "must be a list")
        for i, part in enumerate(node["inputs"] if isinstance(node.get("inputs"), list) else []):
            heights.append(self.input(part, f"{where}/inputs/{i}", inputs))

        footer = 33
        if kind == "notice":
            if "action" in node:
                self.button(node["action"], f"{where}/action", inputs, after)
        elif kind == "confirmation":
            for key in ("yes", "no"):
                if self.need(node, key, where):
                    self.button(node[key], f"{where}/{key}", inputs, after)
        else:
            self.number(node, "columns", where, 1)
            columns = node.get("columns", 2) if isinstance(node.get("columns", 2), int) else 2
            if "exit_action" in node:
                self.button(node["exit_action"], f"{where}/exit_action", inputs, after)
            else:
                footer = 5
            if kind == "multi_action":
                actions = node.get("actions")
                if self.need(node, "actions", where) and not isinstance(actions, Unknown):
                    if not isinstance(actions, list) or not actions:
                        self.add("error", "wrong-type", f"{where}/actions", "must be a list with at least one button")
                        actions = []
                    widths = []
                    for i, part in enumerate(actions):
                        self.button(part, f"{where}/actions/{i}", inputs, after)
                        width = part.get("width", 150) if isinstance(part, dict) else 150
                        widths.append(width if isinstance(width, int) else 150)
                    if widths and columns > 0:
                        row = max(sum(widths[i:i + columns]) + 2 * (len(widths[i:i + columns]) - 1) for i in range(0, len(widths), columns))
                        if row > MIN_GUI_WIDTH and max(widths) <= MIN_GUI_WIDTH - 10:
                            self.add("warning", "too-wide", f"{where}/actions", f"a row of buttons is {row} px wide; the smallest GUI has {MIN_GUI_WIDTH} px")
                        heights.append(22 * math.ceil(len(widths) / columns) - 2)
            else:
                self.number(node, "button_width", where, 1, 1024)
                self.wide(node.get("button_width"), f"{where}/button_width")
                if kind == "dialog_list" and self.need(node, "dialogs", where):
                    dialogs = node["dialogs"]
                    for i, part in enumerate(dialogs if isinstance(dialogs, list) else [dialogs]):
                        if isinstance(part, str):
                            self.dialogs.append((part, f"{where}/dialogs/{i}"))
                        elif isinstance(part, dict):
                            self.dialog(part, f"{where}/dialogs/{i}")
        content = sum(heights) + 10 * max(0, len(heights) - 1)
        room = self.gui[1] - 33 - footer
        if content > room:
            self.add("note", "scrolls", where, f"about {content} px of content for {room} px of room at a {self.gui[0]}x{self.gui[1]} GUI: players must scroll")


# ---- skins ------------------------------------------------------------------------------------
def private(char: str) -> bool:
    return 0xE000 <= ord(char) <= 0xF8FF or ord(char) >= 0xF0000


def check_fonts(pack: Any) -> list[dict[str, str]]:
    """Bitmap providers that make the game drop the whole font file."""
    out = []
    for name in sorted(pack.names):
        if not re.fullmatch(r"assets/[^/]+/font/.+\.json", name):
            continue
        try:
            providers = pack.json(name).get("providers", [])
        except (json.JSONDecodeError, AttributeError) as error:
            out.append({"level": "error", "code": "bad-font", "file": name, "where": "/", "message": f"not a font file: {error}"})
            continue
        seen: dict[str, int] = {}
        for i, provider in enumerate(providers):
            where = f"/providers/{i}"
            if short(provider.get("type")) != "bitmap":
                continue
            height, ascent, rows = provider.get("height", 8), provider.get("ascent"), provider.get("chars", [])
            problem = None
            if not isinstance(ascent, int):
                problem = "`ascent` is missing"
            elif ascent > height:
                problem = f"ascent {ascent} is higher than height {height}; add empty pixels below the picture"
            elif not rows or len({len(r) for r in rows}) != 1:
                problem = "all rows of `chars` need the same length; pad with \\u0000"
            if problem:
                out.append({"level": "error", "code": "bad-font", "file": name, "where": where, "message": f"{problem}. The game drops the whole font"})
            for char in "".join(rows).replace("\0", ""):
                if char in seen:
                    out.append({"level": "warning", "code": "double-glyph", "file": name, "where": where, "message": f"U+{ord(char):04X} is already defined by provider {seen[char]}; the first one wins"})
                seen.setdefault(char, i)
    return out


def check_skin(dialog: dict, source: str, where: str, fonts: Any, bare: Any) -> list[dict[str, str]]:
    """Lay the page out like the client and report what would look broken. `bare` = no resource pack."""
    from dialog_render import DEFAULT_FONT, arrange, flatten, lay_out, message_lines, text_lines
    found: dict[tuple[str, str], str] = {}
    levels = {"missing-glyph": "error", "missing-font": "error", "no-fallback": "warning"}

    def add(code: str, at: str, message: str) -> None:
        found.setdefault((code, at), message)

    def walk(node: Any, at: str) -> None:
        """Every text component on the page, also in tooltips."""
        for text, style in flatten(node, fonts):
            font = style.get("font", DEFAULT_FONT)
            for char in text:
                if char in "\n\ufffc" or fonts.glyph(char, font):
                    continue
                if fonts.font(font) is None and font != DEFAULT_FONT:
                    add("missing-font", at, f"the resource pack has no font `{font}`")
                else:
                    add("missing-glyph", at, f"font `{font}` has no glyph for U+{ord(char):04X} {char if char.isprintable() and not private(char) else ''}".strip())
        for text, style in flatten(node, bare):
            if any(private(c) for c in text) or text.strip() and style.get("font", DEFAULT_FONT).split(":")[0] != "minecraft" and ":" in style.get("font", ""):
                add("no-fallback", at, 'players without the pack see boxes; wrap it as {"translate": KEY, "fallback": "%2$s", "with": [skinned, plain]}')
                break

    for key in ("title", "external_title"):
        if key in dialog:
            walk(dialog[key], f"/{key}")
    try:
        screens = [arrange(dialog, fonts, size) for size in ((427, 240), (640, 360))]
    except (KeyError, TypeError, ValueError, AttributeError):
        return []                                                               # broken structure is reported elsewhere
    screen, tall = screens
    window = 0
    for widget in screen.widgets:
        if widget.kind in ("text", "button", "input", "item"):
            node = widget.data.get("label", "") if widget.kind in ("button", "input") else widget.data if widget.kind == "text" else None
            if node is not None:
                walk(node, widget.where)
            if widget.kind == "button" and "tooltip" in widget.data:
                walk(widget.data["tooltip"], f"{widget.where}/tooltip")
        if widget.kind not in ("title", "text", "button"):
            continue
        for line, x, y in text_lines(widget, fonts):
            art = [g for g in line.glyphs if g.glyph and g.glyph.image and g.style.get("font", DEFAULT_FONT) != DEFAULT_FONT]
            if widget.kind == "title":
                window = max([window, *(g.glyph.image.height for g in art)])
            if widget.kind == "text" and art:
                shown, reserved = len(lay_out(widget.data, fonts, widget.w - 8)), message_lines(widget.data, fonts, widget.w - 8)
                if reserved > shown:
                    add("inflated-height", widget.where, f"the client reserves {reserved} lines for {shown}: it wraps the text again at the width of the widest line. Add one line of {widget.w - 8} px of spaces")
            if widget.kind == "text" and line.wrapped and art:
                add("skin-wraps", widget.where, f"a skinned line is wider than the text box ({widget.w} - 8 px) and wraps; the rest of the page moves down")
            if widget.kind == "button" and line.width > widget.w - 4:
                add("label-overflow", widget.where, f"the label is {line.width:.0f} px wide, the button shows {widget.w - 4}; it will scroll sideways")
            if widget.kind == "text" and art:
                left, top, w, h = screen.area
                for g in art:
                    box = g.glyph.image.getchannel("A").point(lambda a: 255 if a > 25 else 0).getbbox()
                    if not box:
                        continue
                    a, b, c, d = x + g.x + box[0], y + g.glyph.top + box[1], x + g.x + box[2], y + g.glyph.top + box[3]
                    over = max(left - a, top - b, c - left - w, d - top - h)
                    if over > 0:
                        add("art-clipped", widget.where, f"U+{ord(g.char):04X} sticks {over:.0f} px out of the scrolling part and is cut off; put large art into the title or use a wider body")
    if window > 40 and (screen.area[1] != tall.area[1] or screen.content > screen.room):
        add("window-slides", "/", f"the page has {screen.content} px of content; above {240 - 63 - (240 - 33 - screen.room)} px its text moves up on small GUIs while the window picture in the title stays")
    return [{"level": levels.get(code, "warning"), "code": code, "file": source, "where": f"{where}{at}" if where else at, "message": message} for (code, at), message in found.items()]


# ---- datapack --------------------------------------------------------------------------------
def read_tree(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.is_dir():
        for file in sorted(path.rglob("*")):
            if file.is_file() and file.suffix in (".json", ".mcfunction", ".mcmeta"):
                out[file.relative_to(path).as_posix()] = file.read_text(encoding="utf-8")
    else:
        with zipfile.ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if name.endswith((".json", ".mcfunction", ".mcmeta")):
                    out[name] = archive.read(name).decode("utf-8")
    return out


def seen_by_versions(files: dict[str, str]) -> list[tuple[str, dict[str, str]]]:
    """[(version, files that it reads)], newest last; [("", files)] for a pack without folders for versions."""
    try:
        entries = json.loads(files["pack.mcmeta"].lstrip("\ufeff"))["overlays"]["entries"]
    except (KeyError, TypeError, ValueError):
        entries = None
    if not entries:
        return [("", files)]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mc_versions
    import pack_port
    low, high = mc_versions.formats(json.loads(files["pack.mcmeta"].lstrip("\ufeff")))
    raw = {name: body.encode("utf-8") for name, body in files.items()}
    return [(v, {name: body.decode("utf-8") for name, body in pack_port.view(raw, "data", v).items()}) for v in map(mc_versions.last_of, mc_versions.forms())
            if low <= mc_versions.release(v)["data"] <= high] or [("", files)]


def inline_dialogs(line: str) -> list[tuple[Any, int]]:
    """Dialogs written inside a command: (value or SnbtError, column)."""
    found = []
    for match in re.finditer(r"\bdialog show \S*?(?:\[[^\]]*\])? (?=\{)|\bset value (?=\{)", line):
        shown = match.group().startswith("dialog")
        try:
            value: Any = Snbt(line, match.end()).value()
        except SnbtError as error:
            if shown:
                found.append((error, match.end()))
            continue
        if shown or short(value.get("type")) in DIALOG_TYPES and "title" in value:
            found.append((value, match.end()))
    return found


def without_macros(node: Any) -> Any:
    """A dialog of a macro line as far as its text is known. $(name) is replaced before the player sees it: it is no text to measure."""
    if isinstance(node, dict):
        return {k: without_macros(v) for k, v in node.items() if not (k in ("color", "shadow_color", "font") and isinstance(v, str) and "$(" in v)}
    if isinstance(node, list):
        return [without_macros(v) for v in node]
    return VARIABLE.sub("", node) if isinstance(node, str) else node


def validate_datapack(files: dict[str, str], gui: tuple[int, int] = (427, 240), pages: list | None = None) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    checkers: list[DialogChecker] = []
    dialogs, functions, triggers, tags = set(), set(), set(), {}
    shown: list[tuple[str, str, str]] = []

    def add(level: str, code: str, file: str, where: str, message: str) -> None:
        findings.append({"level": level, "code": code, "file": file, "where": where, "message": message})

    for name, body in files.items():
        parts = re.fullmatch(r"data/([^/]+)/(dialog|dialogs|function|tags/dialog)/(.+)\.(json|mcfunction)", name)
        if not parts:
            continue
        namespace, folder, path, _ = parts.groups()
        key = f"{namespace}:{path}"
        if folder == "dialogs":
            add("error", "wrong-folder", name, "/", "the folder is called `dialog`, not `dialogs`")
        elif folder == "function":
            functions.add(key)
            for number, line in enumerate(body.splitlines(), 1):
                text = line.strip()
                if not text or text.startswith("#"):
                    continue
                objective = re.search(r"\bscoreboard objectives add (\S+) trigger\b", text)
                if objective:
                    triggers.add(objective.group(1))
                for value, column in inline_dialogs(text):
                    where = f"line {number}"
                    if isinstance(value, SnbtError):
                        add("error", "bad-snbt", name, where, str(value))
                        continue
                    checker = DialogChecker(name, gui)
                    checker.dialog(value, where)
                    checkers.append(checker)
                    if pages is not None and isinstance(value, dict):
                        pages.append((name, where, without_macros(value) if text.startswith("$") else value))
                    if text.startswith("$"):
                        keys = {i.get("key") for i in value.get("inputs", []) if isinstance(i, dict)} if isinstance(value.get("inputs"), list) else set()
                        eaten = sorted(k for k in keys if isinstance(k, str) and f"$({k})" in text)
                        if eaten:
                            add("error", "macro-eats-template", name, where,
                                f"this is a macro line, so `$({eaten[0]})` is replaced before the dialog exists; keep the dialog in storage and pass it as one macro value")
                for target in re.finditer(r"\bdialog show \S*?(?:\[[^\]]*\])? ([a-z0-9_.:/$()-]+)", text):
                    shown.append((name, f"line {number}", target.group(1)))
        else:
            try:
                value = json.loads(body)
            except json.JSONDecodeError as error:
                add("error", "bad-json", name, f"line {error.lineno}", error.msg)
                if folder == "dialog":
                    dialogs.add(key)
                continue
            if folder == "dialog":
                dialogs.add(key)
                checker = DialogChecker(name, gui)
                checker.dialog(value)
                checkers.append(checker)
                if pages is not None and isinstance(value, dict):
                    pages.append((name, "", value))
            else:
                tags[key] = (name, value)

    def exists(target: str) -> bool | None:
        """None when the target belongs to another pack."""
        if target.startswith("#"):
            target = full_id(target[1:])
            known, pool = target in tags or target in BUILTIN_TAGS, {t.split(":")[0] for t in tags}
        else:
            target = full_id(target)
            known, pool = target in dialogs or target in BUILTIN_DIALOGS, {d.split(":")[0] for d in dialogs}
        return True if known else False if target.split(":")[0] in pool | {"minecraft"} else None

    def refer(target: str, file: str, where: str) -> None:
        if "$(" in target:
            pattern = re.compile("".join(".+" if i % 2 else re.escape(p) for i, p in enumerate(re.split(r"\$\(([^)]*)\)", full_id(target)))))
            if target.strip("$()").isidentifier() or any(pattern.fullmatch(d) for d in dialogs):
                return
            add("error", "missing-dialog", file, where, f"no dialog in this pack matches `{target}`")
        elif exists(target) is False:
            add("error", "missing-dialog", file, where, f"dialog `{target}` does not exist")
        elif exists(target) is None:
            add("note", "foreign-dialog", file, where, f"dialog `{target}` must come from another pack")

    for file, where, target in shown:
        refer(target, file, where)
    for key, (file, value) in tags.items():
        values = value.get("values") if isinstance(value, dict) else None
        if not isinstance(values, list):
            add("error", "bad-tag", file, "/values", "must be a list")
            continue
        for i, entry in enumerate(values):
            optional = isinstance(entry, dict) and entry.get("required") is False
            target = entry.get("id") if isinstance(entry, dict) else entry
            if isinstance(target, str) and not optional:
                refer(target, file, f"/values/{i}")
    for checker in checkers:
        findings.extend(checker.findings)
        for target, where in checker.dialogs:
            refer(target, checker.source, where)
        for command, where in checker.commands:
            words = command.strip().removeprefix("/").split()
            if len(words) > 1 and short(words[0]) == "trigger" and "$(" not in words[1] and words[1] not in triggers:
                add("error" if functions else "note", "missing-trigger", checker.source, where,
                    f"no function runs `scoreboard objectives add {words[1]} trigger`")
            if len(words) > 1 and short(words[0]) == "function" and "$(" not in words[1] and full_id(words[1].lstrip("#")) not in functions:
                if words[1].split(":")[0] in {f.split(":")[0] for f in functions}:
                    add("error", "missing-function", checker.source, where, f"function `{words[1]}` does not exist")
    if triggers and not any(re.search(r"\bscoreboard players enable \S+ " + re.escape(t) + r"\b", b) for t in triggers for b in files.values()):
        add("warning", "trigger-not-enabled", "/", "/", "no function runs `scoreboard players enable`; players cannot use the triggers")
    return findings


def validate_path(path: str | Path, gui: tuple[int, int] = (427, 240), pack: str | Path | None = None) -> list[dict[str, str]]:
    path = Path(path)
    pages: list[tuple[str, str, dict]] = []
    if path.is_file() and path.suffix == ".json":
        checker = DialogChecker(path.name, gui)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            checker.dialog(value)
            pages.append((path.name, "", value))
        except json.JSONDecodeError as error:
            checker.add("error", "bad-json", f"line {error.lineno}", error.msg)
        findings = checker.findings
    else:
        if not path.is_dir() and not (path.is_file() and zipfile.is_zipfile(path)):
            raise FileNotFoundError(f"{path} is not a datapack folder, zip or dialog JSON file")
        files = read_tree(path)
        if not any(name.startswith("data/") for name in files):
            raise FileNotFoundError(f"{path} has no data/ folder at its top level")
        findings, views, found = [], seen_by_versions(files), []
        for version, seen in views:
            sheets: list[tuple[str, str, dict]] = []
            new = [f for f in validate_datapack(seen, gui, sheets) if f not in found]
            found += new
            findings += [{**f, "message": f"{f['message']} (Minecraft {version})"} if version and version != views[0][0] else f for f in new]
            pages += [page for page in sheets if page not in pages]
    if pack is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dialog_render import Files, Fonts
        source = Files(pack)
        findings = [*findings, *check_fonts(source)]
        fonts, bare = Fonts(source), Fonts()
        for name, where, value in pages:
            findings += check_skin(value, name, where, fonts, bare)
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="datapack folder, datapack zip or dialog .json")
    parser.add_argument("--pack", help="resource pack folder or zip that skins these dialogs")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    parser.add_argument("--gui", default="427x240", help="GUI size for the scroll estimate (window size / GUI scale)")
    args = parser.parse_args(argv)
    try:
        width, height = (int(v) for v in args.gui.split("x"))
        findings = validate_path(args.path, (width, height), args.pack)
    except (FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    count = {level: sum(f["level"] == level for f in findings) for level in ("error", "warning", "note")}
    if args.json:
        print(json.dumps({"counts": count, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        for f in sorted(findings, key=lambda f: ("error", "warning", "note").index(f["level"])):
            print(f"{f['level']:7} {f['code']:20} {f['file']} {f['where']}: {f['message']}")
        print(f"{count['error']} errors, {count['warning']} warnings, {count['note']} notes")
    return 1 if count["error"] or args.strict and count["warning"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
