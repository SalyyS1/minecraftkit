"""Finished pieces of MCKit's website that a project can take as they are: `mckit get NAME`.

Names, addresses and SHA-1 stand once, in the table of references/project-workflow.md. A download with another SHA-1 is thrown away.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from mckit_project import KIT, MINECRAFT, Project, Stop, command, say

SITE = "https://salyys1.github.io/minecraftkit/downloads/"
# The website moves on, a released kit does not: it takes the files that were in the repository when this version was made.
RELEASED = "https://raw.githubusercontent.com/SalyyS1/minecraftkit/v{}/site/downloads/"
GUIDE = KIT / "references" / "project-workflow.md"
SKIP = {"moc-font.zip": ("moc-everywhere.zip",), "sky.zip": ("fields-datapack.zip",)}      # second choices of a download, not for the same project
LIMIT = 40 * 2**20


JOINS = ("joins", "Blockbench", "extra/plugins")                        # how the third column begins when a project can take the piece


def table() -> dict[str, tuple[str, str, str]]:
    """File name -> (SHA-1, what it is, what it does in a project), read from the guide."""
    out = {}
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip("|").split(" | ")]
        if line.startswith("|") and len(cells) == 4 and re.fullmatch("`[0-9a-f]{40}`", cells[3]):
            out[cells[0].strip("`")] = (cells[3].strip("`"), cells[1], cells[2])
    return out


def sources(name: str) -> list[str]:
    version = json.loads((KIT / "manifest.json").read_text(encoding="utf-8"))["version"]
    return [RELEASED.format(version) + name, SITE + name]


def fetch(name: str, folder: str | None, sha1: str = "") -> bytes:
    """The file of this version of the kit; the website is the second choice, for a kit that was never released."""
    if folder:
        path = Path(folder).expanduser() / name
        if not path.is_file():
            raise Stop(f"There is no file {path}.", f"Download {SITE}{name} into that folder.")
        return path.read_bytes()
    body, trouble = None, None
    for address in sources(name):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "mckit"}), timeout=60) as answer:
                body = answer.read(LIMIT + 1)
        except (urllib.error.URLError, OSError) as error:
            trouble = error
            continue
        if not sha1 or hashlib.sha1(body).hexdigest() == sha1:
            return body
    if body is None:
        raise Stop(f"{name} could not be downloaded: {trouble}", f"Try again later, or download {sources(name)[0]} in a browser and use --from FOLDER.")
    return body


def sorted_out(name: str, body: bytes) -> dict[str, bytes]:
    """Where the files of a download belong in the project: packs into extra/, plugins into extra/plugins/, Blockbench models into models/."""
    if name.endswith(".jar"):
        return {f"extra/plugins/{name}": body}
    out = {}
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        for path in z.namelist():
            file = path.rsplit("/", 1)[-1]
            if file.endswith(".zip") and file not in SKIP.get(name, ()):
                with zipfile.ZipFile(io.BytesIO(z.read(path))) as inner:
                    if any(n.startswith(("assets/", "data/")) for n in inner.namelist()):
                        out[f"extra/{file}"] = z.read(path)
            elif file.endswith(".bbmodel"):
                out[f"models/{file}"] = z.read(path)
            elif file == "README.md":
                out[f"models/{name.removesuffix('.zip')}-README.md"] = z.read(path)
    return out


def get(project: Project, wish: str, folder: str | None = None) -> int:
    known = table()
    name = next((n for n in known if wish.lower() in (n.lower(), n.lower().rsplit(".", 1)[0], n.lower().split("-1.")[0])), None)
    if name is None:
        raise Stop(f"There is no finished piece {wish!r}.", f"Choose from: {', '.join(n.rsplit('.', 1)[0] for n, row in known.items() if row[2].startswith(JOINS))}.")
    if not known[name][2].startswith(JOINS):
        raise Stop(f"{name} does not go into a project: {known[name][2]}.", f"For use outside a project: {SITE}{name}")
    body = fetch(name, folder, known[name][0])
    if hashlib.sha1(body).hexdigest() != known[name][0]:
        raise Stop(f"{name} is not the file this kit knows: its SHA-1 is different. Nothing was kept.", f"Update the kit (npx minecraftkit@latest update) and run {command('get ' + wish)} again.")
    files = sorted_out(name, body)
    for path, data in files.items():
        target = project.root / path
        if target.exists() and target.read_bytes() != data:
            raise Stop(f"{target} exists with other content, so nothing was changed.", "Rename or remove it first, when it is an older version of the same piece.")
    for path, data in files.items():
        target = project.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        say(f"  {path}   {len(data) / 1024:.0f} KB")
    guide = next((p for p in files if p.endswith("README.md")), None)
    say(f"{name}: {known[name][1]}" + (f"\nIts commands: {guide}" if guide else ""))
    if name.endswith(".jar") and project.config.get("minecraft", MINECRAFT) != MINECRAFT:      # packs are translated by the build, a plugin has to bear the version itself
        say(f"The plugin was made for {MINECRAFT}; the project is for {project.config['minecraft']}. Let it start once before you promise it: {command('try --smoke')}")
    say(f"\nNext: {command('build')}")
    return 0


def update(folder: Path = KIT / "site" / "downloads") -> list[str]:
    """For the makers of the kit, after a download was built again: the SHA-1 of the files, and new version numbers, into the guide."""
    text, changed = GUIDE.read_text(encoding="utf-8"), []
    for name, (sha1, *_) in table().items():
        family = f"{name.split('-1.')[0]}-1.*{Path(name).suffix}" if "-1." in name else name
        found = sorted(folder.glob(family))
        if not found:
            changed.append(f"{name} is not in {folder}")
            continue
        now = hashlib.sha1(found[-1].read_bytes()).hexdigest()
        if (found[-1].name, now) != (name, sha1):
            changed.append(f"{name} -> {found[-1].name} {now}")
            text = text.replace(f"`{name}`", f"`{found[-1].name}`").replace(sha1, now)
    GUIDE.write_text(text, encoding="utf-8", newline="\n")
    return changed


def add_licences(folder: Path = KIT / "site" / "downloads") -> list[str]:
    """Every zip says how it may be used. It is written here, before the SHA-1 is taken, so that nothing changes a file afterwards."""
    from build_site import LICENSE_NOTE
    done = []
    for archive in sorted(folder.glob("*.zip")):
        with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED) as z:
            if "LICENSE.txt" not in z.namelist():
                z.writestr(zipfile.ZipInfo("LICENSE.txt", (2026, 1, 1, 0, 0, 0)), LICENSE_NOTE)
                done.append(archive.name)
    return done


if __name__ == "__main__":
    if made := add_licences():
        say("LICENSE.txt added to " + ", ".join(made))
    say("\n".join(update()) or "The list agrees with site/downloads.")
