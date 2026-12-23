"""What this computer needs for projects, and how to get it without administrator rights.

numpy and Pillow go into a private environment of the kit when the system Python refuses packages; mckit.py uses that
environment by itself afterwards. Java 25 comes from Adoptium into the kit's cache folder: Minecraft 26.x needs it, and it runs
servers of 1.21.11 as well, which need 21 or newer. Nothing outside the cache changes.
"""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

import mc_versions
from mckit_project import Stop, cache, command, java_tool, private_python, say

AGENT = {"User-Agent": "mc-project-setup/1.0"}
JAVA, OLDEST = (mc_versions.release(mc_versions.choose(k))["java"] for k in ("new", "kept"))      # what new projects need, and what those of 1.21.11 need


def missing_packages(python: str = sys.executable) -> list[str]:
    run = subprocess.run([python, "-c", "import importlib.util as u;print(' '.join(p for m,p in (('numpy','numpy'),('PIL','pillow')) if not u.find_spec(m)))"], capture_output=True, text=True)
    return run.stdout.split() if run.returncode == 0 else ["numpy", "pillow"]


def report() -> dict:
    own = private_python()
    packages = missing_packages()
    if packages and own:
        packages = missing_packages(str(own))
    java, version = java_tool("javac", JAVA)
    return {"python": platform.python_version(), "packages_missing": packages, "java": version if java and version >= OLDEST else None, "java_wanted": JAVA, "ready": not packages, "ready_to_try": bool(not packages and java and version >= JAVA), "cache": str(cache())}


def packages() -> None:
    wanted = ["numpy", "pillow"]
    if not missing_packages() or private_python() and not missing_packages(str(private_python())):
        return
    say("Getting numpy and Pillow (about 25 MB) ...")
    folder = cache() / "python"
    made = subprocess.run([sys.executable, "-m", "venv", str(folder)], capture_output=True, text=True)
    if made.returncode == 0 and private_python():
        run = subprocess.run([str(private_python()), "-m", "pip", "install", "--disable-pip-version-check", "--quiet", *wanted], capture_output=True, text=True)
        if run.returncode == 0:
            return
        raise Stop("numpy and Pillow could not be downloaded: " + (run.stderr.strip().splitlines() or ["no reason given"])[-1], "Check the internet connection and run the same command again.")
    shutil.rmtree(folder, ignore_errors=True)                           # Debian and Ubuntu ship Python without venv: pip into a plain folder works when pip is there
    run = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", "--target", str(cache() / "packages"), *wanted], capture_output=True, text=True)
    if run.returncode:
        shutil.rmtree(cache() / "packages", ignore_errors=True)
        raise Stop("This Python can install nothing: it has neither venv nor pip.", "One command with administrator rights fixes it:  sudo apt install python3-venv" if shutil.which("apt") else "Install Python 3.12 from python.org, then run the same command again.")


def fetch(url: str, target: Path, sha256: str, what: str) -> None:
    """Download with a checksum. A damaged or foreign file is never kept."""
    part = target.with_name(target.name + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    seen = hashlib.sha256()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r, part.open("wb") as f:
            while block := r.read(1 << 20):
                seen.update(block)
                f.write(block)
    except OSError as e:
        part.unlink(missing_ok=True)
        raise Stop(f"{what} could not be downloaded: {e}", "Check the internet connection and run the same command again.") from None
    if seen.hexdigest() != sha256.lower():
        part.unlink(missing_ok=True)
        raise Stop(f"The download of {what} is damaged (its checksum is wrong), so it was deleted.", "Run the same command again.")
    part.replace(target)


def ask_json(url: str, what: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        raise Stop(f"{what} did not answer: {e}", "Check the internet connection and run the same command again.") from None


def java() -> None:
    if java_tool("javac", JAVA)[1] >= JAVA:
        return
    system = {"Linux": "linux", "Darwin": "mac", "Windows": "windows"}.get(platform.system())
    machine = {"x86_64": "x64", "amd64": "x64", "arm64": "aarch64", "aarch64": "aarch64"}.get(platform.machine().lower())
    if system == "linux" and Path("/etc/alpine-release").exists():
        system = "alpine-linux"
    if not system or not machine:
        raise Stop(f"There is no ready Java for {platform.system()} on {platform.machine()}.", f"Install a Java {JAVA} JDK for this computer and set JAVA_HOME.")
    found = ask_json(f"https://api.adoptium.net/v3/assets/latest/{JAVA}/hotspot?architecture={machine}&image_type=jdk&os={system}&vendor=eclipse", "The Java download service")
    if not found:
        raise Stop(f"Adoptium has no Java {JAVA} for this computer.", f"Install a Java {JAVA} JDK and set JAVA_HOME.")
    package = found[0]["binary"]["package"]
    say(f"Getting Java {JAVA} ({package['size'] // 2**20} MB) ...")
    archive = cache() / Path(package["name"]).name
    fetch(package["link"], archive, package["checksum"], f"Java {JAVA}")
    folder, fresh = cache() / "java", cache() / "java-new"
    shutil.rmtree(fresh, ignore_errors=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(fresh)
    else:
        with tarfile.open(archive) as t:
            t.extractall(fresh, **({"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}))
    archive.unlink()
    shutil.rmtree(folder, ignore_errors=True)
    fresh.replace(folder)
    if java_tool("javac", JAVA)[1] < JAVA:
        raise Stop("The downloaded Java does not run on this computer.", f"Install a Java {JAVA} JDK yourself and set JAVA_HOME.")


def prepare(want_java: bool, only_report: bool, as_json: bool) -> int:
    if not only_report:
        packages()
        if want_java:
            java()
    r = report()
    if as_json:
        say(json.dumps(r, indent=1))
    else:
        say(f"Python {r['python']}: fine\nnumpy and Pillow: {'missing' if r['packages_missing'] else 'fine'}\nJava {JAVA}, for the test server: " + ("fine" if (r["java"] or 0) >= JAVA else f"missing. Java {r['java']} is here, enough for projects of Minecraft {mc_versions.choose('kept')} only" if r["java"] else "missing"))
        if not r["ready_to_try"]:
            say(f"\nGet what is missing, without administrator rights: {command('prepare --java')}")
    return 0 if r["ready"] else 1


