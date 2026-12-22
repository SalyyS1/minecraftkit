#!/usr/bin/env python3
"""Season Pipeline: build and check the Four Seasons sample project with seven command-line tools.

    python3 pipeline.py --fetch     first time: download the seven tools (50 MB) and check their SHA-256
    python3 pipeline.py             run everything offline; writes out/four-seasons-pack.zip, out/report.html, out/report.json

Needs Python 3.10+ and Java 21+. Every step has an expected result. The run passes when each step does what the plan
says, including the three steps that must find a problem: a check that cannot fail proves nothing.
Exit code: 0 all steps as expected, 1 a step differed, 2 the pipeline could not run.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "tools.json").read_text())
TOOLS = {t["id"]: t for t in PLAN["tools"]}
MC, PACK_FORMAT = "1.21.11", "75"
JVM_NOISE = re.compile(r"^WARNING: (A restricted method|java\.lang\.System::|Use --enable-native|Restricted methods)")


class SetupError(Exception):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for t in TOOLS.values():
        target = folder / t["file"]
        if target.is_file() and sha256(target) == t["sha256"]:
            continue
        url = f"https://github.com/SalyyS1/{t['id']}/releases/download/v{t['version']}/{t['file']}"
        print(f"download {url}")
        part = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f)
        if sha256(part) != t["sha256"]:
            part.unlink()
            raise SetupError(f"{t['file']} does not match the pinned checksum; not installed")
        part.rename(target)


def steps(out: Path, api: Path | None) -> list[dict]:
    """The plan. expect = exit code, find = text that must appear, check = extra proof on the files."""
    w, p = out / "work", HERE / "project"
    merged = out / "four-seasons-pack.zip"

    def zip_has(*names: str):
        def look() -> str:
            with zipfile.ZipFile(merged) as z:
                missing = [n for n in names if n not in z.namelist()]
            return f"missing in the zip: {', '.join(missing)}" if missing else ""
        return look

    def same_twice() -> str:
        again = w / "again.zip"
        run_tool("packmerge", [w / "tokens", w / "icons", w / "frost", "--zip", again, "--versions", MC, "--description", "Four Seasons"], out)
        return "" if again.is_file() and sha256(again) == sha256(merged) else "a second merge gave other bytes"

    plan = [
        {"tool": "glyphsmith", "title": "Turn four 9x9 pictures into chat icons", "args": ["build", w / "glyphs/glyphs.yml", "--out", w / "icons", "--lock", w / "glyphs/lock.json", "--snippets", out / "icon-strings.txt"], "find": "Wrote 4 glyphs"},
        {"tool": "packmigrate", "title": "Move the old season tokens to item definitions", "args": [p / "legacy-pack", "--versions", MC, "--strip-overrides", "--out", w / "tokens", "--write"], "find": "0 error(s), 0 warning(s)",
         "check": lambda: "" if "range_dispatch" in (w / "tokens/assets/minecraft/items/paper.json").read_text() else "items/paper.json has no range_dispatch"},
        {"tool": "shadersmith", "title": "Scaffold a frost screen effect", "args": ["new", "frost", "--ns", "seasons", "--mc", MC, "--out", w / "frost"], "find": "frost.fsh"},
        {"tool": "shadersmith", "title": "Check the effect against the 1.21.11 shader rules", "args": ["check", w / "frost", "--mc", MC, "--strict"], "find": "nothing to report"},
        {"tool": "packmerge", "title": "Merge the three packs into one zip", "args": [w / "tokens", w / "icons", w / "frost", "--zip", merged, "--versions", MC, "--description", "Four Seasons", "--strict"], "find": "resource-pack-sha1=",
         "check": lambda: zip_has("pack.mcmeta", "assets/minecraft/items/paper.json", "assets/seasons/font/icons.json", "assets/seasons/post_effect/frost.json")() or same_twice()},
        {"tool": "glyphsmith", "title": "Audit the fonts of the merged pack", "args": ["audit", merged, "--strict"], "find": "errors     0"},
        {"tool": "pluginscope", "title": "Follow every model and texture reference", "args": ["pack", merged, "--pack-format", PACK_FORMAT, "--no-fetch", "--no-color", "--fail-on", "warning"], "find": "No findings"},
        {"tool": "pluginscope", "title": "Check the plugin jar", "args": ["jar", p / "server/plugins/SeasonGreeter.jar", "--target-java", "21", "--no-color", "--fail-on", "warning"], "find": "No findings"},
        {"tool": "foliascan", "title": "Ask if the plugin could run on Folia", "args": [p / "server/plugins/SeasonGreeter.jar", "--no-color"], "find": "FS001", "expect": 1,
         "note": "Expected finding: the plugin does not claim Folia support. On Paper this does not matter."},
        {"tool": "serverdoctor", "title": "Read the settings of the season server", "args": ["config", p / "server", "--no-color"], "find": "C014", "expect": 1,
         "note": "Expected finding: nobody has accepted the EULA in this sample folder. The two warnings C012 are wrong: the tool does not know the key _version that Paper writes."},
        {"tool": "serverdoctor", "title": "Read a log with a plugin error in it", "args": ["log", p / "server/logs/latest.log", "--plugins", p, "--no-color"], "find": "BrokenGreeter v1.0.0 threw", "expect": 1,
         "note": "Expected finding: the log is from the broken demo plugin of the QA showcase. The warning L031 is wrong: no player was disconnected."},
    ]
    if api:
        plan.insert(8, {"tool": "pluginscope", "title": "Compare the plugin with the Paper API", "args": ["compat", p / "server/plugins/SeasonGreeter.jar", "--api", api, "--no-color"], "find": "No findings"})
    return plan


JARS: Path = HERE / "tools"


def run_tool(tool: str, args: list, cwd: Path) -> tuple[int, str]:
    # An own user.home keeps the tools from reading or writing caches in the real home folder.
    command = ["java", "--enable-native-access=ALL-UNNAMED", f"-Duser.home={cwd}", "-jar", str(JARS / TOOLS[tool]["file"]), *map(str, args)]
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=300)
    text = "\n".join(line for line in (done.stdout + done.stderr).splitlines() if not JVM_NOISE.match(line))
    return done.returncode, text.strip()


def execute(plan: list[dict], out: Path) -> list[dict]:
    results = []
    for number, step in enumerate(plan, 1):
        began = time.time()
        code, text = run_tool(step["tool"], step["args"], out)
        seconds = round(time.time() - began, 1)
        for path, name in ((out / "work", "work"), (HERE / "project", "project"), (out, "out")):  # no private paths in the report
            text = text.replace(str(path), name)
        shown = " ".join([step["tool"], *(str(a).replace(str(out / "work"), "work").replace(str(HERE / "project"), "project").replace(str(out), "out") if not str(a).endswith(".jar") or "project" in str(a) else Path(a).name for a in step["args"])])
        expected = step.get("expect", 0)
        problem = ""
        if expected is not None and code != expected:
            problem = f"exit code {code}, expected {expected}"
        elif step["find"] not in text:
            problem = f"the output does not contain '{step['find']}'"
        elif step.get("check"):
            problem = step["check"]()
        results.append({"step": number, "tool": step["tool"], "title": step["title"], "ok": not problem, "problem": problem, "exit": code, "seconds": seconds, "command": shown, "note": step.get("note", ""), "output": text})
        print(f"{'ok  ' if not problem else 'FAIL'} {number:2}  {step['tool']:12} {step['title']} ({seconds} s){'  ' + problem if problem else ''}")
    return results


def render(results: list[dict], pack: Path) -> str:
    e = html.escape
    good = all(r["ok"] for r in results)
    rows = "".join(f"""<li><details{'' if r['ok'] else ' open'}><summary><b class="{'ok' if r['ok'] else 'no'}">{'Pass' if r['ok'] else 'Fail'}</b><span>{e(r['title'])}<small>{e(r['tool'])} {TOOLS[r['tool']]['version']}</small></span><time>{r['seconds']} s</time></summary>
<p>{e(r['problem'] or r['note'])}</p><pre>$ {e(r['command'])}\n\n{e(r['output'][:6000])}</pre></details></li>""" for r in results)
    unused = "".join(f"<li><b>{e(t['id'])}</b> {e(t['reason'])}</li>" for t in PLAN["not_used"])
    size = f"{pack.stat().st_size:,} bytes, SHA-1 {hashlib.sha1(pack.read_bytes()).hexdigest()}" if pack.is_file() else "not built"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Season Pipeline</title><style>
:root{{--ink:#1e1a24;--paper:#fff8ec;--card:#fff;--line:#e6dccb;--soft:#6b6272;--ok:#2f7d4f;--no:#b3341f}}@media (prefers-color-scheme:dark){{:root{{--ink:#f6efe3;--paper:#17141c;--card:#211d29;--line:#3a3444;--soft:#b3a9bb;--ok:#7fcf9b;--no:#ff9a80}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}}main{{max-width:960px;margin:auto;padding:32px 20px 64px}}h1{{margin:0;font-size:2rem}}h2{{margin:36px 0 10px;font-size:1.25rem}}p,small{{color:var(--soft)}}
ol{{list-style:none;margin:24px 0 0;padding:0;background:var(--card);border:1px solid var(--line);border-radius:12px}}ol li+li{{border-top:1px solid var(--line)}}summary{{display:flex;gap:18px;align-items:center;padding:12px 18px;cursor:pointer}}summary span{{flex:1}}summary b{{width:40px}}small{{display:block;font-size:.85rem}}time{{color:var(--soft);font-variant-numeric:tabular-nums}}
.ok{{color:var(--ok)}}.no{{color:var(--no)}}details p{{margin:0 18px 8px}}details p:empty{{display:none}}pre{{margin:0 18px 16px;padding:14px;background:var(--paper);border:1px solid var(--line);border-radius:8px;overflow:auto;max-height:420px;font-size:.85rem}}ul{{padding-left:20px}}</style></head><body><main>
<h1>Season Pipeline: {'every step as planned' if good else 'a step differs from the plan'}</h1><p>{sum(r['ok'] for r in results)} of {len(results)} steps, {len({r['tool'] for r in results})} tools, {sum(r['seconds'] for r in results):.0f} s, Minecraft {MC}. Open a step to read its real output.</p>
<ol>{rows}</ol><h2>Result</h2><p>four-seasons-pack.zip: {size}</p><h2>Not in this pipeline</h2><ul>{unused}</ul></main></body></html>
"""


def main() -> int:
    global JARS
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fetch", action="store_true", help="download missing tools first")
    parser.add_argument("--tools", type=Path, default=HERE / "tools", help="folder with the tool jars")
    parser.add_argument("--api", type=Path, help="paper-api jar for one more step: compare the plugin with the real API")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    args = parser.parse_args()
    JARS = args.tools.resolve()
    if not shutil.which("java"):
        raise SetupError("java not found; install Java 21 or newer")
    if args.fetch:
        fetch(JARS)
    bad = [t["file"] for t in TOOLS.values() if not (JARS / t["file"]).is_file() or sha256(JARS / t["file"]) != t["sha256"]]
    if bad:
        raise SetupError(f"missing or changed: {', '.join(bad)}. Run once with --fetch.")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()) and not (out / "report.json").is_file():
        raise SetupError(f"{out} has other files in it; choose an empty folder with --out")
    shutil.rmtree(out, ignore_errors=True)
    (out / "work").mkdir(parents=True)
    (out / "report.json").write_text("[]\n")
    shutil.copytree(HERE / "project/glyphs", out / "work/glyphs")
    results = execute(steps(out, args.api and args.api.resolve()), out)
    (out / "report.json").write_text(json.dumps(results, indent=1) + "\n")
    (out / "report.html").write_text(render(results, out / "four-seasons-pack.zip"))
    good = all(r["ok"] for r in results)
    print(f"\n{'PASS' if good else 'FAIL'}  {out / 'report.html'}")
    return 0 if good else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
