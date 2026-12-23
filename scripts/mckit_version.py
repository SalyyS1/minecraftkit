"""Which Minecraft version a project is for: the word "minecraft" in mckit.json. The kit finds it, nobody is asked.

    in a wish          "sv sinh tồn 26.3", "mc 1.21.11", "bản mới nhất"
    in a folder        what the server ran last, or what its log, its world and its jar say
    at an address      what the server tells every player who has it in his list
    without any hint   a new project takes the version most servers run

`mckit version 26.3` moves a finished project to another version, `mckit version 1.21.11` moves it back, `mckit undo` too.
The parts are drawn in one form, that of 1.21.11; pack_port translates the finished packs as the last step of the build.
All numbers come from mc_versions, the folders of worlds from world_folders.
"""
from __future__ import annotations

import re
from pathlib import Path

import mc_versions
import plain_java
import world_folders
from mckit_project import Project, Stop, cache, command, files_in, say

OLD, NEW, TRIAL = (mc_versions.choose(k) for k in ("kept", "new", "trial"))
OFFERED = tuple(dict.fromkeys((OLD, NEW, TRIAL)))
WORD = r"(?:\b(?:for|cho|on|chạy|chay)\s+)?(?:\b(?:minecraft|mc|java|paper|purpur|version|ver|v|phiên bản|phien ban|bản|ban)\s*){0,3}"
NEWEST = re.compile(r"\b(?:on |for |cho )?(?:(?:the )?(?:newest|latest)(?: (?:minecraft|mc|paper))?(?: version)?|(?:phiên bản|phien ban|bản|ban) (?:minecraft |mc )?(?:mới nhất|moi nhat))\b", re.I)


# ---------------------------------------------------------------- finding it
def fitting(version: str) -> tuple[str, str]:
    """(the version a project can have, "" or one sentence that says why it is another one than the one named)."""
    order, wanted = mc_versions.order, mc_versions.order(version)
    if version in OFFERED:
        return version, ""
    if wanted > order(TRIAL):
        return TRIAL, f"This copy of the kit does not know Minecraft {version} yet, so the project is for {TRIAL}. Update the kit first when it matters."
    if mc_versions.form(version) == mc_versions.form(TRIAL):
        return TRIAL, f"The packs of Minecraft {version} are those of {TRIAL}."
    if wanted > order(OLD):
        return NEW, f"The project is for {NEW}, which most servers run; its packs hold {version} too. Nobody tried it on {version}."
    if version.startswith("1.21.") and wanted < order(OLD) or wanted < (1, 21):
        return OLD, f"Minecraft {version} cannot show menus and items of this kind. The project is for {OLD}, the oldest version that can: tell the user in one sentence that a server of {version} has to be updated first."
    return OLD, ""


def in_words(wish: str) -> tuple[str | None, str]:
    """(the version that a wish names, the wish without the words for it)."""
    found, clean = mc_versions.read(wish), lambda text: re.sub(r"\s{2,}", " ", text).strip(" ,;-")
    if not found or not found["version"]:
        return None, wish
    if NEWEST.search(wish):
        return found["version"], clean(NEWEST.sub(" ", wish))
    written = re.search(WORD + r"(?<![\w.,-])v?" + mc_versions.NUMBER.replace(r"\.", "[.,]") + r"(?:[.,]?x\b)?(?![\d]|[.,]\d)", wish, re.I)
    return (found["version"], clean(wish[:written.start()] + " " + wish[written.end():])) if written else (None, wish)


def of_server(where: str) -> str:
    """The version of a server that is named by its folder or its address."""
    folder = Path(where).expanduser()
    if folder.is_dir():
        if version := world_folders.server_version(folder):
            return version
        raise Stop(f"The folder {folder} does not say which Minecraft version its server runs.", f"Is it the folder with server.properties in it? Otherwise name the version: --minecraft {NEW}")
    if not re.fullmatch(r"localhost(:\d+)?|[\w-]+(\.[\w-]+)+(:\d+)?|\S+:\d{2,5}", where) or where.startswith((".", "/")):
        raise Stop(f"There is no folder {folder}.", "Name the folder of the server, or its address: --server play.example.com")
    told = mc_versions.of_address(where)
    if not told:
        raise Stop(f"No Minecraft server answers at {where}.", f"Is it running, and is the port right? Without it name the version: --minecraft {NEW}")
    if not told["version"]:
        raise Stop(told["how"], f"Give the folder of the server itself, or name the version: --minecraft {NEW}")
    return told["version"]


def choose(wish: str, minecraft: str | None = None, server: str | None = None) -> tuple[str, str, str]:
    """(version of a new project, why in one sentence, the wish without the words for the version).
    A version given on purpose counts most, then the server, then the wish; without any of them the one most servers run."""
    named, rest = in_words(wish)
    unfinished = lambda version: " (a trial: PaperMC has not finished it, so nothing for a world people care about)" if trial(version) else ""
    if minecraft:
        told = mc_versions.newest() if minecraft in ("new", "newest", "latest") else mc_versions.read(minecraft)
        if not told or not told["version"]:
            raise Stop(f"{minecraft!r} is no Minecraft version.", f"Use one of: {', '.join(OFFERED)}.")
        version, note = fitting(told["version"])
        return version, note or "you named it" + unfinished(version), rest
    if server:
        runs = of_server(server)
        version, note = fitting(runs)
        return version, note or f"the server {server} runs {runs}" + unfinished(version), rest
    if named:
        version, note = fitting(named)
        return version, note or "the wish names it" + unfinished(version), rest
    return NEW, "most servers run it", rest


def of(project: Project) -> str:
    """The version of a project. One without the word was made when there was no choice."""
    return project.config.get("minecraft", OLD)


def check(version, path) -> str:
    """The version in mckit.json, or a stop with what to do."""
    if version in OFFERED:
        return version
    told = mc_versions.read(str(version))
    near = fitting(told["version"])[0] if told and told["version"] else NEW
    raise Stop(f"{path} asks for Minecraft {version}. Projects are made for {OLD} and {NEW}, and as a trial for {TRIAL}.", f'Write "minecraft": "{near}" there.')


def translated(files: dict[str, bytes], kind: str, version: str, asks: list[dict] | None = None) -> dict[str, bytes]:
    """A finished pack ("data" or "resource") for the version of the project, the last step of every build. The old version takes the files as they are;
    for the others one zip holds the forms of all versions. `asks` collects what cannot be translated: {"code", "file", "problem", "do"}."""
    if version == OLD:
        return files
    import pack_port
    try:
        out, rules = pack_port.bundle(files, kind)
    except pack_port.PortError as error:
        raise Stop(f"The finished {kind} pack could not be translated for Minecraft {version}: {error.problem}", error.do) from None
    if asks is not None:
        asks += [ask for ask in rules.open if ask not in asks]
    return out


def finished(project: Project, kind: str) -> dict[str, bytes]:
    """The files of a finished pack ("data" or "resource") as the version of the project sees them: the folders for other versions are left out."""
    import zipfile
    with zipfile.ZipFile(project.root / project.results / f"{project.ns}-{'data' if kind == 'data' else 'resources'}.zip") as z:
        files = {name: z.read(name) for name in z.namelist() if not name.endswith("/")}
    if of(project) == OLD:
        return files
    import pack_port
    return pack_port.view(files, kind, of(project))


def java(version: str) -> int:
    """The Java a server of this version needs."""
    return mc_versions.release(version)["java"]


def java_tool(name: str, need: int) -> tuple[str | None, int]:
    """(path, version) of java or javac. The first on this computer that is new enough; without one the newest that is there."""
    return plain_java.find(name, need, cache() / "java")


def trial(version: str) -> str:
    """One sentence for a version whose Paper is not finished, "" for the others."""
    state = mc_versions.release(version)["paper"]["state"]
    return f"Minecraft {version} is a trial: PaperMC calls its builds for it {state}. Good to look at, not for a world people care about." if state in ("alpha", "beta") else ""


# ---------------------------------------------------------------- the command
def tell(project: Project) -> int:
    """Which version the project is for, and where it could go."""
    now = of(project)
    say(f"{project.name} is for Minecraft {now}." + (f" {trial(now)}" if trial(now) else ""))
    for version in OFFERED:
        if version != now:
            paper = mc_versions.release(version)["paper"]
            what = "a trial, its Paper is not finished" if trial(version) else "most servers run it" if version == NEW else f"no repairs from PaperMC since {paper['ended']}" if paper.get("ended") else "an older one"
            say(f"  {version:8} {what}: {command(f'version {version}')}")
    return 0


def move(project: Project, to: str) -> bool:
    """Writes the new version into mckit.json. False when there is nothing to do. The sources stay as they are, so the way back is the same command."""
    told = mc_versions.newest() if to in ("new", "newest", "latest") else mc_versions.read(to)
    if not told or not told["version"]:
        raise Stop(f"{to!r} is no Minecraft version.", f"Use one of: {', '.join(OFFERED)}.")
    now, (version, note) = of(project), fitting(told["version"])
    if note:
        say(note)
    if version == now:
        say(f"{project.name} is for Minecraft {now} already.")
        return False
    import mckit_history
    before = mckit_history.keep(project, f"for Minecraft {now}")
    project.config["minecraft"] = version
    project.save()
    say(f"{project.name} goes from Minecraft {now} to {version}. " + (f"{trial(version)} " if trial(version) else "") + f"As it was it is version {before} in the history.\n")
    return True


def after(project: Project) -> None:
    """What the user or the assistant still has to do once the project was built for another version."""
    version, state, left = of(project), project.state(), []
    asks = [ask for ask in state.get("facts", {}).get("asks", []) if not ask["do"].startswith("Nothing to do")]
    if asks:
        left.append(f"{len(asks)} thing{'s' * (len(asks) > 1)} could not be translated by itself, first: {asks[0]['file']}: {asks[0]['problem']} See all: {command('check')}")
    jars = [f for f in files_in(project.root / "extra" / "plugins") if f.suffix == ".jar" and f.parent.name == "plugins"]
    if jars:
        left.append(f"Plugins in extra/plugins stay as they are: {', '.join(f.name for f in jars)}. Look on their pages for the file for {version} and put it there.")
    finished = project.root.parent / f"{project.root.name}-server"
    if (finished / "world").is_dir() and world_folders.server_version(finished) not in (None, version):
        left.append(f"The finished server {finished} still runs {world_folders.server_version(finished)}: stop it, then {command('ship --server')}. A copy of it is kept as the way back.")
    say(f"\nThe parts are the same, the packs have the form of {version}. " + ("The test world of that version comes back at the next start, or a new one begins; the present one is kept." if version == OLD else "The test world goes along at the next start; a copy of it is kept."))
    for line in left:
        say(f"  to do   {line}")
    upgrade = f"server_setup.py upgrade FOLDER {'--back' if version == OLD else '--to ' + version}"
    say(f"A server people play on {'goes back' if version == OLD else 'is moved'} with {upgrade}, before the project is deployed there.")
    say(f"\nNext: {command('try --smoke --accept-eula')}   (a pretended player tries everything once)")
