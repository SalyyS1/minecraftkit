"""What every mckit command shares: the project file, the folders, the theme for the kits, and errors that say what to do."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import plain_java

KIT = Path(__file__).resolve().parents[1]
MINECRAFT = "1.21.11"
PARTS = ("pack", "dialog", "quests", "shader", "map", "plugin")
SOURCES = {"pack": "pack/pack.json", "dialog": "dialog/menu.json", "quests": "quests/quests.json", "shader": "shader/effects.json", "map": "map/spawn.py", "plugin": "plugin/plugin.yml"}
PLATFORMS = ("paper", "purpur", "vanilla")
GENERATED = ("build", "look", "release", "dist", "server")                        # only these are ever cleared, and only with our mark inside
MARK = ".made-by-mckit"
NOTE = "<!-- mckit -->"                                                         # begins our lines in AGENTS.md
GAME_LANGUAGE = {"en": "en_us", "vi": "vi_vn", "de": "de_de", "fr": "fr_fr", "es": "es_es", "pt": "pt_br", "pl": "pl_pl", "ru": "ru_ru", "zh": "zh_cn", "ja": "ja_jp", "ko": "ko_kr"}


class Stop(Exception):
    """Ends a command with one sentence about the problem and one about what to do next."""

    def __init__(self, problem: str, do: str):
        super().__init__(problem)
        self.problem, self.do = problem, do


def command(rest: str = "") -> str:
    """The command as this user can type it."""
    base = os.environ.get("MCKIT_COMMAND")
    if not base:
        script = str(KIT / "scripts" / "mckit.py")
        base = f"{'python' if os.name == 'nt' else 'python3'} {json.dumps(script) if ' ' in script else script}"
    return f"{base} {rest}".rstrip()


def say(text: str = "") -> None:
    try:
        print(text, flush=True)
    except UnicodeEncodeError:                                          # an old Windows console without UTF-8
        print(text.encode(sys.stdout.encoding or "ascii", "replace").decode(sys.stdout.encoding or "ascii"), flush=True)
    except BrokenPipeError:                                             # the reader (head, a closed window) left; the work goes on
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return re.sub(r"[^a-z0-9]+", "_", "".join(c for c in plain if not unicodedata.combining(c)).lower()).strip("_")


def read_json(path: Path, what: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise Stop(f"{what} {path} is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}.", "Fix that line. A missing or extra comma just before it is the usual reason.") from None
    if not isinstance(value, dict):
        raise Stop(f"{what} {path} must be an object in curly braces.", "Compare it with the example in references/project-workflow.md.")
    return value


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def digest(*pieces) -> str:
    h = hashlib.sha256()
    for piece in pieces:
        data = piece if isinstance(piece, bytes) else str(piece).encode()
        h.update(len(data).to_bytes(8, "big") + data)
    return h.hexdigest()


def files_in(folder: Path) -> list[Path]:
    skip = {"__pycache__", ".git", ".gradle", ".idea"}
    return sorted(f for f in folder.rglob("*") if f.is_file() and not skip & set(f.relative_to(folder).parts) and f.name not in (".DS_Store", "Thumbs.db")) if folder.is_dir() else []


def tree_digest(folder: Path) -> str:
    return digest(*(x for f in files_in(folder) for x in (f.relative_to(folder).as_posix(), f.read_bytes())))


class Project:
    def __init__(self, root: Path, config: dict):
        self.root, self.config = root, config
        self.name: str = config["name"]
        self.ns: str = config["namespace"]
        self.platform: str = config.get("platform", "paper")
        self.languages: list[str] = config.get("languages", ["en"])
        self.theme: dict = config["theme"]
        # Results were called dist/ at first; such a project keeps its folder. Many tools hide that name, so new ones use release/.
        self.results = "dist" if (root / "dist" / MARK).is_file() and not (root / "release").exists() else "release"
        self.parts: list[str] = [p for p in PARTS if p in config["parts"]]

    # -- finding and reading
    @classmethod
    def find(cls, start: str | None = None) -> "Project":
        here = Path(start or ".").resolve()
        if start and not here.exists():
            raise Stop(f"There is no folder {here}.", "Check the path after --project.")
        for folder in (here, *here.parents):
            if (folder / "mckit.json").is_file():
                return cls.load(folder)
        raise Stop(f"No mckit.json in {here} or above it.", 'Go into your project folder, or start one: ' + command('new "My Server" --theme "jungle temple"'))

    @classmethod
    def load(cls, folder: Path) -> "Project":
        path = folder / "mckit.json"
        c = read_json(path, "The project file")
        example = "references/project-workflow.md shows a complete one."
        for key in ("name", "namespace", "theme", "parts"):
            if not c.get(key):
                raise Stop(f'{path} has no "{key}".', f"Add it. {example}")
        if not re.fullmatch(r"[a-z0-9_]{1,32}", str(c["namespace"])) or c["namespace"] in ("minecraft", "mck"):
            raise Stop(f'The namespace {c["namespace"]!r} in {path} does not work.', "Use a-z, 0-9 and _ only, at most 32 characters, not minecraft and not mck.")
        import mckit_version                                            # it needs this module itself
        mckit_version.check(c.get("minecraft", MINECRAFT), path)
        if c.get("platform", "paper") not in PLATFORMS:
            raise Stop(f'Unknown platform {c["platform"]!r} in {path}.', f"Use one of: {', '.join(PLATFORMS)}. For Folia, Fabric and NeoForge use mc:build or mc:core instead of a project.")
        wrong = [p for p in c["parts"] if p not in PARTS]
        if wrong or not isinstance(c["parts"], list):
            raise Stop(f"Unknown part {', '.join(wrong) or c['parts']!r} in {path}.", f"Use a list of: {', '.join(PARTS)}.")
        languages = c.get("languages", ["en"])
        if not isinstance(languages, list) or not languages or any(x not in GAME_LANGUAGE for x in languages):
            raise Stop(f'"languages" in {path} is {languages!r}.', f"Use a list of: {', '.join(GAME_LANGUAGE)}. The first one is the default.")
        project = cls(folder, c)
        project.kit_theme()
        return project

    def save(self) -> None:
        write_json(self.root / "mckit.json", self.config)

    def source(self, part: str) -> Path:
        return self.root / SOURCES[part]

    def notes(self) -> list[str]:
        """AGENTS.md and CLAUDE.md lead the next session to the kit: skill lists are long, and assistants drop what does not fit. What people wrote there stays."""
        speaks = "Vietnamese" if self.languages[0] == "vi" else "the language of the user"
        lines = [NOTE, f"# {self.name}", "", "A MCKit project: one look for a Minecraft Java server. The user only talks, you do the work.", "",
                 "- Load the skill `minecraftkit` first, for every request in this folder. Not installed? `npx minecraftkit@latest install`, after a yes.",
                 "- Then run `scripts/mckit.py status` of that skill here: it says what exists, what changed and what comes next. Kind of server, version, theme and parts stand in `mckit.json`.",
                 f"- Answer in {speaks}, without commands and file names. Look at every picture yourself before you show it.", NOTE.replace("mckit", "/mckit")]
        done = []
        for name, begin, text in (("AGENTS.md", NOTE, "\n".join(lines) + "\n"), ("CLAUDE.md", "@AGENTS.md", "@AGENTS.md\n")):
            path = self.root / name
            old = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
            if begin not in old:
                path.write_text(f"{old.rstrip()}\n\n{text}" if old.strip() else text, encoding="utf-8", newline="\n")
                done.append(name)
        return done

    # -- the one theme
    def ramps(self) -> dict[str, list[str]]:
        """theme_frame, theme_deep, theme_accent, theme_page, theme_glow: six colours each, whatever way the project names them."""
        import pack_art as art
        out = {}
        colours = self.theme.get("colors", {})
        base = art.THEMES.get(self.theme.get("base", "neutral"))
        if base is None:
            raise Stop(f'theme.base {self.theme.get("base")!r} in mckit.json is unknown.', f"Use one of: {', '.join(art.THEMES)}.")
        extra = set(colours) - {"frame", "deep", "accent", "page", "glow"}
        if extra:
            raise Stop(f"theme.colors in mckit.json has an unknown name: {', '.join(sorted(extra))}.", "The names are frame, deep, accent, page and glow.")
        for role in ("frame", "deep", "accent", "page", "glow"):
            value = colours.get(role) or getattr(base, role, base.accent)
            try:
                steps = [art.ramp("=#" + v.lstrip("#"))[0] for v in value] if isinstance(value, list) and len(value) == 6 else art.ramp(value)
            except (ValueError, TypeError, AttributeError):
                raise Stop(f"theme.colors.{role} in mckit.json is {value!r}.", f'Use "#RRGGBB", six of them from dark to light, or a name: {", ".join(sorted(k for k in art.RAMPS if not k.startswith("theme_")))}.') from None
            out[f"theme_{role}"] = ["#%02X%02X%02X" % tuple(c) for c in steps]
        return out

    def kit_theme(self) -> dict:
        """The `extend` block that pack_kit and dialog_kit both read: five ramps and a theme called "project"."""
        ramps = self.ramps()
        import pack_art as art
        base = self.theme.get("base", "neutral")
        look = {"base": base, "emblem": self.theme.get("emblem", art.THEMES[base].emblem), **{k: f"theme_{k}" for k in ("frame", "deep", "accent", "page")}}
        if ramps["theme_page"] == ["#%02X%02X%02X" % c for c in art.RAMPS["paper"]]:
            look["page"] = "paper"                                      # the kits treat their own paper with extra care
        if look["emblem"] not in art.ICON_NAMES:
            raise Stop(f'theme.emblem {look["emblem"]!r} in mckit.json is unknown.', f"Use one of: {', '.join(art.ICON_NAMES)}.")
        return {"ramps": ramps, "themes": {"project": look}}

    def colour(self, role: str, step: int = 3) -> str:
        return self.ramps()[f"theme_{role}"][step]

    def extend(self, own: dict | None) -> dict:
        """The project's theme first, then what the part adds itself."""
        shared, own = self.kit_theme(), own or {}
        return {**own, "ramps": {**shared["ramps"], **own.get("ramps", {})}, "themes": {**shared["themes"], **own.get("themes", {})}}

    def text(self, value, language: str | None = None) -> str:
        if isinstance(value, dict):
            return value.get(language or self.languages[0]) or value.get("en") or next(iter(value.values()), "")
        return str(value)

    def item_names(self) -> dict:
        """Item id -> its title in pack.json: the one place where a name is written."""
        path, out = self.source("pack"), {}
        if "pack" in self.parts and path.is_file():
            spec = read_json(path, "The pack description")
            for section in ("weapons", "animated", "cooldown_items", "icons"):
                for name, options in (spec.get(section) or {}).items():
                    out[name] = (options or {}).get("title") or name.replace("_", " ").title()
        return out

    def fill(self, value):
        """Replace {item:ID}, {npc} and {server} in all texts. A text whose names differ per language becomes one text per language."""
        names = {"npc": self.config.get("npc", ""), "server": self.name, **{f"item:{k}": v for k, v in self.item_names().items()}}

        def one(text, language):
            def look(found):
                if found[1] not in names:
                    raise Stop(f"The text {text!r} asks for {found[0]}, which does not exist.", f"Known: {', '.join('{' + n + '}' for n in names)}.")
                return self.text(names[found[1]], language)
            return re.sub(r"\{(npc|server|item:[a-z0-9_/]+)\}", look, text)

        def walk(v):
            if isinstance(v, str):
                texts = {x: one(v, x) for x in self.languages}
                return texts if len(set(texts.values())) > 1 else next(iter(texts.values()))
            if isinstance(v, dict):
                if v and set(v) <= set(GAME_LANGUAGE) and all(isinstance(q, str) for q in v.values()):
                    return {k: one(q, k) for k, q in v.items()}
                return {k: walk(q) for k, q in v.items()}
            return [walk(q) for q in v] if isinstance(v, list) else v
        return walk(value)

    # -- generated folders
    def generated(self, name: str, clear: bool = False) -> Path:
        """A folder that belongs to the tool. One that a person filled is never touched."""
        folder = self.root / name
        if folder.is_dir() and not (folder / MARK).is_file() and any(folder.iterdir()):
            raise Stop(f"{folder} exists but was not made by mckit, so nothing in it was changed.", f"Rename that folder; mckit needs the name {name}/ for its results.")
        if clear and folder.is_dir():
            for item in folder.iterdir():
                if item.name != MARK:
                    shutil.rmtree(item) if item.is_dir() and not item.is_symlink() else item.unlink()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / MARK).write_text("Results of mckit. Deleted and written again by the next command; keep your own files elsewhere.\n", encoding="utf-8", newline="\n")
        return folder

    def state(self) -> dict:
        path = self.root / "build" / "state.json"
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except ValueError:
            return {}                                                   # damaged: build everything again


def cache() -> Path:
    """Paper is downloaded once for all projects."""
    if os.environ.get("MCKIT_CACHE"):
        return Path(os.environ["MCKIT_CACHE"]).expanduser()
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "minecraftkit"
    return (Path.home() / "Library/Caches" if sys.platform == "darwin" else Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))) / "minecraftkit"


def java_tool(name: str, need: int = 21) -> tuple[str | None, int]:
    """(path, version) of java or javac: JAVA_HOME, then the one on the PATH, then the kit's own. The first that is new enough: 21 for Minecraft 1.21.11, 25 for 26.x."""
    return plain_java.find(name, need, cache() / "java")


def private_python() -> Path | None:
    """The kit's own Python environment, made by `prepare`."""
    path = cache() / "python" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return path if path.is_file() else None


def need_pictures() -> None:
    """numpy and Pillow: the system's, or the kit's own environment, or the one command that gets them."""
    import importlib.util
    have = lambda: all(importlib.util.find_spec(m) for m in ("numpy", "PIL"))
    if have():
        return
    plain = cache() / "packages"
    if plain.is_dir():
        sys.path.insert(0, str(plain))
        importlib.invalidate_caches()
        if have():
            return
    own = private_python()
    if own and not os.environ.get("MCKIT_PRIVATE"):                     # run the same command again inside the kit's environment
        raise SystemExit(subprocess.call([str(own), "-B", *sys.argv], env={**os.environ, "MCKIT_PRIVATE": "1"}))
    raise Stop("Two free Python packages are missing (numpy and Pillow, for drawing).", f"Get them, no administrator rights needed: {command('prepare')}")
