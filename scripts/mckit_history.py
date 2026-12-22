"""Undo for a whole project. Every build keeps the source files it was made from in history/, so "go back" always works.

history/NUMBER.json lists path -> content hash, history/files/ holds every content once. Generated folders are not kept:
build makes them again from the sources.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from mckit_project import GENERATED, MARK, PARTS, Project, Stop, command, digest, files_in, say, write_json

KEEP = 60                                                              # steps back


def sources(root: Path) -> dict[str, Path]:
    out = {}
    for f in files_in(root):
        rel = f.relative_to(root)
        if rel.parts[0] in (*GENERATED, "history") or rel.suffix in (".pyc",) or rel.parts[:2] == ("plugin", "build"):
            continue
        out[rel.as_posix()] = f
    return out


def steps(project: Project) -> list[tuple[int, dict]]:
    folder = project.root / "history"
    out = []
    for f in folder.glob("*.json") if folder.is_dir() else []:
        if f.stem.isdigit():
            try:
                out.append((int(f.stem), json.loads(f.read_text(encoding="utf-8"))))
            except ValueError:
                continue
    return sorted(out)


def keep(project: Project, what: str) -> int:
    """Remember the sources as they are now. The same state twice in a row is one step."""
    now = {rel: f.read_bytes() for rel, f in sources(project.root).items()}
    listing = {rel: digest(body)[:40] for rel, body in now.items()}
    old = steps(project)
    if old and old[-1][1]["files"] == listing:
        return old[-1][0]
    folder = project.root / "history"
    project.generated("history")
    (folder / "files").mkdir(parents=True, exist_ok=True)
    (folder / MARK).write_text("Earlier versions of this project, for undo.\n", encoding="utf-8", newline="\n")
    for rel, name in listing.items():
        if not (folder / "files" / name).exists():
            (folder / "files" / name).write_bytes(now[rel])
    number = old[-1][0] + 1 if old else 1
    last = old[-1][1]["files"] if old else {}
    changed = sorted(k for k in {*listing, *last} if listing.get(k) != last.get(k))
    write_json(folder / f"{number}.json", {"when": time.strftime("%Y-%m-%d %H:%M"), "what": what, "changed": changed, "files": listing})
    for n, _ in old[:max(0, len(old) + 1 - KEEP)]:
        (folder / f"{n}.json").unlink()
    if len(old) >= KEEP:
        used = {h for _, s in steps(project) for h in s["files"].values()}
        for f in (folder / "files").iterdir():
            if f.name not in used:
                f.unlink()
    return number


def piece(project: Project, kind: str, files: dict) -> object:
    """What a kind of undo compares and brings back: a value out of mckit.json, or the files of one part."""
    if kind in ("colors", "theme"):
        theme = json.loads(files["mckit.json"]).get("theme", {}) if "mckit.json" in files else {}
        return theme.get("colors") if kind == "colors" else theme
    return {k: v for k, v in files.items() if k.startswith(f"{kind}/")}


def undo_only(project: Project, kind: str) -> int:
    """Bring back one thing from the last version in which it was different. Everything else stays as it is now."""
    if kind not in ("colors", "theme", "extra", *PARTS):
        raise Stop(f"{kind!r} cannot be brought back alone.", f"Use one of: colors, theme, {', '.join(PARTS)}, extra; or leave --only out for everything.")
    now = keep(project, "before undo")
    folder, known = project.root / "history" / "files", steps(project)
    content = lambda state: {k: (folder / h).read_text(encoding="utf-8") if k == "mckit.json" else h for k, h in state["files"].items() if k == "mckit.json" or k.startswith(f"{kind}/")}
    here = next(s for n, s in known if n == now)
    current, limit = piece(project, kind, content(here)), here.get("only", {}).get(kind, now)
    found = next(((n, s) for n, s in reversed(known) if n < limit and piece(project, kind, content(s)) not in (current, None, {})), None)
    if not found:
        raise Stop(f"There is no earlier version with a different {kind}.", f"See all versions: {command('undo --list')}")
    number, state = found
    if kind in ("colors", "theme"):
        old = piece(project, kind, content(state))
        if kind == "colors":
            project.config["theme"]["colors"] = old
        else:
            project.config["theme"] = old
        project.save()
    else:
        for rel, f in sources(project.root).items():
            if rel.startswith(f"{kind}/") and rel not in state["files"]:
                f.unlink()
        for rel, name in state["files"].items():
            if rel.startswith(f"{kind}/"):
                (project.root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / name, project.root / rel)
    after = keep(project, f"{kind} from version {number}")
    file = project.root / "history" / f"{after}.json"
    record = json.loads(file.read_text(encoding="utf-8"))
    record["only"] = {**here.get("only", {}), kind: number}              # asked again, it goes one further back
    write_json(file, record)
    changed = "" if kind != "colors" else " Colours written directly into map/spawn.py or a part are not touched."
    say(f"Only {kind} came back, from version {number} ({state['when']}). Everything else stayed.{changed} The version from before is number {now}: {command(f'undo --to {now}')} brings it back.")
    return 0


def undo(project: Project, to: int | None = None, show: bool = False) -> int:
    known = steps(project)
    if show:
        say(f"Earlier versions of {project.name}:")
        for n, s in known:
            say(f"  {n:3}  {s['when']}  {s['what']}: {', '.join(s['changed'][:4])}{' ...' if len(s['changed']) > 4 else ''}")
        say(f"\nGo to one: {command('undo --to NUMBER')}")
        return 0
    now = keep(project, "before undo")                                  # so that undo itself can be undone
    known = steps(project)
    here = next(s for n, s in known if n == now)
    before = [(n, s) for n, s in known if n < here.get("back_to", now)]
    if to is not None:
        target = next(((n, s) for n, s in known if n == to), None)
        if target is None:
            raise Stop(f"There is no version {to}.", f"See them with: {command('undo --list')}")
    elif before:
        target = before[-1]
    else:
        raise Stop("This is the oldest version; there is nothing to go back to.", f"See all versions: {command('undo --list')}")
    number, state = target
    folder = project.root / "history" / "files"
    lost = [h for h in state["files"].values() if not (folder / h).is_file()]
    if lost:
        raise Stop(f"Version {number} is incomplete ({len(lost)} files are missing in history/files).", f"Choose another one: {command('undo --list')}")
    current = sources(project.root)
    for rel in current:
        if rel not in state["files"]:
            current[rel].unlink()                                        # its content is in history, see keep() above
    for rel, name in state["files"].items():
        path = project.root / rel
        if not path.is_file() or digest(path.read_bytes())[:40] != name:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / name, path)
    after = keep(project, f"back to version {number}")
    file = project.root / "history" / f"{after}.json"
    record = json.loads(file.read_text(encoding="utf-8"))
    record["back_to"] = state.get("back_to", number)                     # another undo goes one further back, not forth again
    write_json(file, record)
    say(f"Back to version {number} from {state['when']} ({state['what']}). The version from before is number {now}: {command(f'undo --to {now}')} brings it back.")
    return 0
