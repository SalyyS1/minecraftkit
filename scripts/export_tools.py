#!/usr/bin/env python3
"""Write site/tools.json: every MCP tool, in groups that a server owner understands.

Names and descriptions come from the server's own tool list, so the website cannot drift from what
the server offers. The grouping is in tool_groups.py. The script stops when a tool has no group or a
group names a tool that no longer exists.

Usage::

    python3 scripts/export_tools.py           # write site/tools.json
    python3 scripts/export_tools.py --check   # exit 1 when the file is out of date

Output: ``[{"id", "title": {"en", "vi"}, "tools": [{"name", "description", "core"}]}]``. ``id`` is the name for
``--tools``; ``core`` is true for the tools that are listed by default.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import mcp_server  # noqa: E402
from tool_groups import CORE, GROUPS, SUPERSEDED  # noqa: E402

DEFAULT_OUTPUT = SCRIPTS_DIR.parent / "site" / "tools.json"

def build_groups(definitions: Any = mcp_server.TOOL_DEFINITIONS) -> list[dict[str, Any]]:
    """Return the groups with every tool exactly once, or raise ValueError naming the mismatch."""
    descriptions = {tool["name"]: tool["description"] for tool in definitions if tool["name"] not in SUPERSEDED}
    placed = [name for _id, _en, _vi, names in GROUPS for name in names.split()]
    problems = [f"no group: {name}" for name in descriptions if name not in placed]
    problems += [f"unknown tool: {name}" for name in placed if name not in descriptions]
    problems += [f"listed twice: {name}" for name in sorted(set(placed)) if placed.count(name) > 1]
    if problems:
        raise ValueError("Update GROUPS in scripts/tool_groups.py: " + "; ".join(problems))
    return [
        {"id": ident, "title": {"en": en, "vi": vi},
         "tools": [{"name": name, "description": descriptions[name], "core": name in CORE} for name in names.split()]}
        for ident, en, vi, names in GROUPS
    ]


def render() -> str:
    return json.dumps(build_groups(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="file to write (default: site/tools.json)")
    parser.add_argument("--check", action="store_true", help="only report whether the file is up to date")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if current != text:
            print(f"{args.output} is out of date; run: python3 scripts/export_tools.py", file=sys.stderr)
            return 1
        return 0
    args.output.write_text(text, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
