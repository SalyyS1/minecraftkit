"""What a visitor would trip over, found before he comes. Part of mckit check.

    a button whose function is missing or does nothing         he clicks, and nothing happens
    a purchase that takes coins and gives nothing              the coins are gone, the bag is empty
    a card with another price than the one that is taken
    raw words in a text: null, ${name}, {player}, %player%, &6, <gold>

The finished data pack is read as the game runs it: from every button to its function, and on through all that this one calls.
Everything here loads without an error, so no server log says a word about it.
"""
from __future__ import annotations

import ast
import json
import re

import mckit_version
from mckit_project import SOURCES, Project, Stop, files_in

QUOTED = r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
RUN = re.compile(rf"(?:{QUOTED}|[^\"'])*? run (.+)", re.S)                # the first " run " outside of a text
TALK = ("tellraw", "title", "playsound", "stopsound", "particle", "dialog", "say", "me", "msg", "tell", "w", "teammsg", "tm")
NOTES = re.compile(r"[.:_](?:tmp|temp|bought|ui\w*|hud_pause|menu|page|answer|track)$")      # scores that only the functions themselves look at
COST = re.compile(r"scoreboard players (?:remove @s \S*coins\b|operation @s \S*coins\b\s*-=)|(?:xp|experience) (?:add @s -|set )|clear @s ")


# ---------------------------------------------------------------- what a function does
class Pack:
    """All functions of a finished data pack."""

    def __init__(self, files: dict[str, bytes]):
        self.lines: dict[str, list[str]] = {}
        self.idle: list[str] = []                                       # functions without any effect that the last look came through
        for name, body in files.items():
            if found := re.fullmatch(r"data/([^/]+)/function/(.+)\.mcfunction", name):
                text = re.sub(r"\\\r?\n\s*", "", body.decode("utf-8", "replace"))      # a line may go on in the next one
                self.lines[f"{found[1]}:{found[2]}"] = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]

    def buttons(self) -> list[str]:
        """What the buttons and cards of the menus run: the targets behind the numbers of ui/do."""
        found = (re.search(r"run return run function (.+)$", line) for name, lines in self.lines.items() if name.endswith(":ui/do") for line in lines)
        return list(dict.fromkeys(m[1] for m in found if m))

    def does(self, target: str, seen: set[str] | None = None) -> tuple[set[str], list[str]]:
        """({"acts", "talks", "pays"} as far as they happen, functions that do not exist). An empty set: nothing happens."""
        name, _, rest = target.partition(" ")
        name = name if ":" in name else f"minecraft:{name}"
        if seen is None:
            seen, self.idle = set(), []
        if name.startswith("#") or "$(" in name:                         # a tag, or a name that is known only in the game
            return {"acts"}, []
        if name not in self.lines:
            return set(), [name]
        if name.split(":")[1].startswith("ui/"):                         # pages of the dialog kit, which checks them itself
            return {"talks"}, []
        if target in seen:
            return set(), []
        seen.add(target)
        given = {k: v.strip("\"'") for k, v in re.findall(rf"(\w+)\s*:\s*({QUOTED}|[^,}}]+)", rest)} if rest.startswith("{") else {}
        kinds, missing = set(), []
        for line in self.lines[name]:
            what = command_of(re.sub(r"\$\((\w+)\)", lambda m: given.get(m[1], m[0]), line.removeprefix("$")) if line.startswith("$") else line)
            word, _, more = what.partition(" ")
            if word == "function" or word == "schedule" and more.startswith("function "):
                inner, gone = self.does(more if word == "function" else more.split(" ")[1], seen)
                kinds |= inner
                missing += gone
            elif COST.match(what):
                kinds.add("pays")
            elif word in TALK:
                kinds.add("talks")
            elif word not in ("return", "schedule") and not is_note(what):
                kinds.add("acts")
        if not kinds and not missing:
            self.idle.append(name)
        return kinds, missing


def command_of(line: str) -> str:
    """The command at the end of  execute ... run  and  return run."""
    while True:
        if line.startswith("return run "):
            line = line[11:]
        elif line.startswith("execute "):
            found = RUN.match(line)
            if not found:
                return "return"                                          # a bare test, or  execute store  of a test
            line = found[1]
        else:
            return line


def is_note(command: str) -> bool:
    """Something only the functions themselves remember: a storage, the score of a made-up player, a counter behind the menu."""
    if re.match(r"data (?:modify|merge|remove|get) storage |data get |scoreboard objectives |scoreboard players get ", command):
        return True
    found = re.match(r"scoreboard players \w+ (\S+) (\S+)", command)
    return bool(found) and (found[1].startswith("#") or bool(NOTES.search(found[2])))


# ---------------------------------------------------------------- the texts
def raw_words(language: str = "") -> list[tuple[re.Pattern, str]]:
    return [(re.compile(p), why) for p, why in (
        (r"\$\{[^}]*\}|\{\{[^}]*\}\}|\[object Object\]", "a placeholder that nothing fills in"),
        (r"\bundefined\b|\bNaN\b" + ("" if language == "de" else r"|\bnull\b"), "a word of a program where a name or a number should be"),      # in German null is a number
        (r"\{(?!npc\}|server\}|item:)[A-Za-z_]\w*\}|\{\d\}", "a placeholder that nothing fills in; the kit knows {npc}, {server} and {item:ID}"),
        (r"%[a-z]\w*%", "a placeholder of a plugin (PlaceholderAPI); texts of the kit do not pass through it"),
        (r"(?:^|\s)&[0-9a-fk-or](?=\S)|</?(?:red|gold|yellow|green|aqua|blue|white|gray|black|bold|italic|gradient|rainbow|#[0-9A-Fa-f]{6})\b[^>]*>", "a colour code of plugins; here it is read out as it stands. Colour belongs into the field color"))]


PLAIN = {lang: raw_words(lang) for lang in ("", "de")}


def raw(text: str, language: str = "") -> tuple[str, str] | None:
    """(what is wrong in a visible text, why), or None."""
    return next(((found[0].strip(), why) for pattern, why in PLAIN["de" if language == "de" else ""] if (found := pattern.search(text))), None)


def strings(value, where: str = "", language: str = ""):
    """(place, text, language) of every string that may be read by somebody. What a click runs is no text."""
    if isinstance(value, str):
        yield where, value, language
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in ("click", "run", "command", "template", "id", "font", "image", "storage", "score", "source"):
                yield from strings(v, f"{where}.{k}" if where else str(k), k if len(k) == 2 else language)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from strings(v, f"{where}[{i}]", language)


def texts(project: Project):
    """(file, place, text, language) of all texts of the project, where a person or an assistant wrote them."""
    show = lambda path: path.relative_to(project.root).as_posix()
    described = [project.root / "mckit.json", *(project.source(p) for p in ("pack", "dialog", "quests") if p in project.parts)]
    extra = [f for f in files_in(project.root / "extra") if "plugins" not in f.relative_to(project.root / "extra").parts[:1]]
    described += [f for f in extra if f.suffix == ".json" and (f.parent.name == "lang" or f.parent.parent == project.root / "extra")]
    for path in described:
        try:
            spec = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue                                                    # the build has said so
        for place, text, language in strings(spec):
            yield show(path), place, text, "de" if path.name == "de_de.json" else language
    for path in extra:
        if path.suffix == ".mcfunction" and not path.read_text(encoding="utf-8", errors="replace").startswith("# Made from "):
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if not line.lstrip().startswith("#") and command_of(line.strip().removeprefix("$")).split(" ")[0] in (*TALK, "summon", "give", "item", "data", "bossbar", "team"):
                    for found in re.findall(QUOTED, line):
                        yield show(path), f"line {number}", found[1:-1], ""
    if "map" in project.parts and project.source("map").is_file():
        try:
            code = ast.parse(project.source("map").read_text(encoding="utf-8"))
        except SyntaxError:
            return
        for node in ast.walk(code):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and " " in node.value:      # names of blocks and places are no texts
                yield SOURCES["map"], f"line {node.lineno}", node.value, ""


# ---------------------------------------------------------------- what check asks
def clicks(project: Project) -> list[tuple[str, str, dict]]:
    """(page, what stands on it, the element) of every button and card in dialog/menu.json that runs a function."""
    out = []

    def words(node) -> str:
        name = node.get("label") or node.get("plain") or " ".join(project.text(e["text"]) for e in walk(node) if isinstance(e.get("text"), (str, dict)))
        try:
            return project.text(project.fill(name)).lstrip("» ") if isinstance(name, (str, dict)) and name else node.get("type", "button")
        except Stop:
            return project.text(name)                                   # it names an item that does not exist; the build says so

    def walk(node):
        if isinstance(node, dict):
            yield node
            for v in node.values():
                yield from walk(v)
        elif isinstance(node, list):
            for v in node:
                yield from walk(v)
    try:
        pages = json.loads(project.source("dialog").read_text(encoding="utf-8-sig")).get("pages", {})
    except (OSError, ValueError, AttributeError):
        return out
    for page, spec in pages.items():
        for node in walk(spec):
            if isinstance(node.get("click"), dict) and isinstance(node["click"].get("run"), str):
                out.append((page, words(node), node))
    return out


def findings(project: Project) -> list[tuple[str, str, str, str, str]]:
    """(level, part, file, problem, what to do)."""
    pack, out, menu = Pack(mckit_version.finished(project, "data")), [], SOURCES["dialog"]
    shown = clicks(project) if "dialog" in project.parts else []
    mine = lambda name: next((p.relative_to(project.root).as_posix() for p in sorted((project.root / "extra").glob(f"*/data/{name.replace(':', '/function/', 1)}.mcfunction"))), "")
    for target in pack.buttons():
        kinds, missing = pack.does(target)
        places = [(page, words) for page, words, node in shown if node["click"]["run"] == target]
        who = f"The button {places[0][1]!r} on the page {places[0][0]}" if places else "A button of the menu"
        own, idle = mine(target.partition(" ")[0]), pack.idle[:1]
        gone = f"the function {missing[0]} does not exist" if missing else ""
        if "pays" in kinds and "acts" not in kinds:
            out.append(("error", "dialog", mine(next(iter(missing + idle), "")) or own or menu, f"{who} takes coins and gives nothing: {gone or (f'the function {idle[0]} is empty' if idle else 'nothing that it runs hands anything over')}.",
                        "Correct the name of the item in the click, or write the function that gives it." if missing else f"Put the gift into the function: {target.partition(' ')[0]}, or one that it calls."))
        elif not kinds:
            out.append(("error", "dialog", own or menu, f"{who} does nothing: {gone or 'its function ' + target.partition(' ')[0] + ' has no command that anybody would notice'}.",
                        "Correct the name in the click, or write the function. Everything the kit made is listed in COMMANDS.md of the results." if missing else "Write what it should do, or take the button away."))
        elif missing:
            out.append(("warning", "dialog", own or menu, f"{who} runs something that does not exist: {missing[0]}.", "Correct the name, or write that function."))
    for page, words, node in shown:
        price = re.search(r"\bprice\s*:\s*(\d+)", node["click"]["run"])
        numbers = {n for place, text, _ in strings({k: v for k, v in node.items() if k in ("label", "plain", "elements", "text", "tooltip")}) if place.rsplit(".", 1)[-1] in ("label", "plain", "text", "tooltip") or len(place.rsplit(".", 1)[-1]) == 2
                   for n in re.findall(r"\d+", text.replace(".", "").replace(",", ""))}
        if price and numbers and price[1] not in numbers:
            out.append(("warning", "dialog", menu, f"On the page {page} the card {words!r} takes {price[1]} coins, but that number does not stand on it.", "Write the same price twice: as price in the click and as the text on the card."))
    for file, place, text, language in texts(project):
        if found := raw(text, language):
            out.append(("warning", "texts", file, f"Players read {found[0]!r} in: {text[:80]!r} ({place}). It is {found[1]}.", f"Write in {file} what should stand there."))
    return out
