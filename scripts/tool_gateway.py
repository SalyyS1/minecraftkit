"""All tools of the kit through three calls, from the MCP server and from the command line.

Usage::

    python scripts/tool_gateway.py find "server is lagging" [--limit 5]
    python scripts/tool_gateway.py run mc_ops_audit_skript_code --json '{"skript_text": "..."}'
    python scripts/tool_gateway.py change mc_ops_rcon_execute --json '{"command": "save-all", "dry_run": false}'

``--json @file`` reads the arguments from a file and ``--json -`` from standard input. The result is JSON
on standard output; pictures are saved as files and their paths go to standard error. ``run`` uses the
same checks and defaults as a call through the MCP server: what can change a server or a world only
shows its plan until dry_run is false. ``run`` takes only calls that are harmless when somebody allows
them once and for all; what changes a server, a world or existing files, or runs programs, needs
``change``. Exit code: 0 fine, 1 the tool reported an error, 2 wrong usage.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import tool_finder  # noqa: E402
import tool_groups  # noqa: E402

DEFAULT_LIMIT = 4
MAX_LIMIT = 10
# These need a program that keeps running between two calls.
SESSION_TOOLS = ("mc_bot_session_start", "mc_bot_session_action", "mc_bot_session_stop", "mc_bot_capture_timelapse")


def change_reason(name: str, arguments: dict[str, Any]) -> str | None:
    """Say why this call needs mc_run_change, or return None when it is harmless."""
    if name not in tool_groups.HARMLESS:
        return f"{name} can change a server, a world or existing files, or run programs"
    for argument in tool_groups.PROGRAM_ARGUMENTS:
        if arguments.get(argument):
            return f"'{argument}' names a program to run"
    targets = [Path(value).expanduser() for argument in sorted(tool_groups.OUTPUT_ARGUMENTS, key="out_zip".__ne__)
               if isinstance(value := arguments.get(argument), str) and value.strip()]
    if name == "mc_aseprite_draw_sprite":  # writes two more files beside its output
        targets += [target.with_name(f"{target.stem}.sheet{ending}") for target in targets for ending in (".png", ".json")]
    if name == "mc_studio_compile_multiversion_pack":
        if not arguments.get("out_zip"):
            return "without 'out_zip' the pack is written into the assets folder"
        if arguments.get("out_zip"):  # sample configs go beside the zip
            targets += [targets[0].with_name(f"{targets[0].stem}{ending}") for ending in ("_server_configs", "_ecosystem")]
    for target in targets:
        if target.is_dir() and not target.is_symlink() and not any(target.iterdir()):
            continue
        if target.exists() or target.is_symlink():
            return f"{target} exists already and files in it could be replaced"
    return None


def wrong_way(called: str, name: str, arguments: dict[str, Any]) -> str | None:
    """Return the message for a call that came through the wrong one of the two run tools."""
    reason = change_reason(name, arguments)
    if called == "mc_run_tool" and reason:
        way_out = " Or choose a path that does not exist yet." if "exists already" in reason else ""
        return (f"Use mc_run_change for this call: {reason}. Tell the user first what will happen and wait for a yes."
                f"{way_out}")
    if called == "mc_run_change" and not reason:
        return "Use mc_run_tool for this call: it changes nothing."
    return None


def find(need: str, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """Return the tools that fit the need best, each with everything a call needs."""
    import mcp_server

    if not need.strip():
        raise ValueError("'need' must say in a few words what you want to do.")
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"'limit' must be between 1 and {MAX_LIMIT}.")
    hidden = {*tool_groups.SUPERSEDED, *tool_groups.GATEWAY}
    import mckit_themes
    scripts = tool_finder.guides(need)                                     # a guide with a script that does the whole need: no bot of the list may stand before it
    guides = [*scripts, *mckit_themes.guides_for(need)]
    ranked = [] if scripts else tool_finder.rank((tool for tool in mcp_server.TOOL_DEFINITIONS if tool["name"] not in hidden), need)[:limit]
    return {
        "tools": [
            {
                "name": tool["name"],
                "description": tool["description"],
                "run_with": "mc_run_tool" if tool["name"] in tool_groups.HARMLESS else "mc_run_change",
                "arguments": tool["inputSchema"],
            }
            for _score, tool in ranked
        ],
        "guides": guides,
        "note": (
            "Call the best one with the tool named in run_with. Before mc_run_change, tell the user what will happen and "
            "wait for a yes."
            if ranked else "Read the guide first; its scripts do the work." if guides else "Nothing fits. Describe the need in other words, for example the symptom or the file you have."
        ),
    }


def _arguments(raw: str) -> dict[str, Any]:
    if raw == "-":
        raw = sys.stdin.read()
    elif raw.startswith("@"):
        raw = Path(raw[1:]).expanduser().read_text(encoding="utf-8-sig")
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ValueError(f"--json is not valid JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValueError('--json must be a JSON object such as {"key": "value"}.')
    return value


def _save_pictures(name: str, images: Any, folder: str | None) -> None:
    if not images:
        return
    target = Path(folder).expanduser() if folder else Path(tempfile.mkdtemp(prefix="mckit-tool-"))
    target.mkdir(parents=True, exist_ok=True)
    for number, (data, mime) in enumerate(images, 1):
        path = target / f"{name}-{number}.{mime.rsplit('/', 1)[-1]}"
        path.write_bytes(base64.b64decode(data))
        print(f"Picture: {path}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(prog="tool", description="Find and run any tool of the kit.")
    commands = parser.add_subparsers(dest="command", required=True)
    finder = commands.add_parser("find", help="find tools for a need in plain words")
    finder.add_argument("need", nargs="+")
    finder.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    for command, text in (("run", "run a tool that changes nothing"), ("change", "run a tool that changes something")):
        runner = commands.add_parser(command, help=text)
        runner.add_argument("name")
        runner.add_argument("--json", default="{}", help="arguments as JSON, @file, or - for standard input")
        runner.add_argument("--pictures", help="folder for pictures (default: a new temporary folder)")
    args = parser.parse_args(argv)
    try:
        if args.command == "find":
            print(json.dumps(find(" ".join(args.need), args.limit), indent=2, ensure_ascii=False))
            return 0
        arguments = _arguments(args.json)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    if args.name in SESSION_TOOLS:
        print("A bot session ends with this command. Use mc_bot_run_stages: it joins, does all steps and leaves.",
              file=sys.stderr)
        return 1
    import mcp_server

    server = mcp_server.MinecraftKitMcpServer()
    # What a tool prints itself must not mix with the JSON result.
    output, sys.stdout = sys.stdout, sys.stderr
    try:
        called = "mc_run_tool" if args.command == "run" else "mc_run_change"
        text, is_error, images = server.run_through(called, args.name, arguments)
        text = text.replace("Use mc_run_change", "Use `tool change`").replace("Use mc_run_tool", "Use `tool run`")
    finally:
        sys.stdout = output
        server.bot_hub.close_all()
    print(text)
    _save_pictures(args.name, images, args.pictures)
    return 1 if is_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
