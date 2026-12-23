"""Run the test files in several processes:  python tests/run_parallel.py [--jobs N] [name ...]

Every test file is its own process, longest first, so one slow file does not hold the others up.
Exit code 1 when any file fails; the output of failed files is printed in full.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Files that take longest; started first.
SLOW = ("test_honest_results", "test_map_carve", "test_studio_mcp_tools", "test_tool_smoke", "test_map_details", "test_pack_kit", "test_mckit_project_whole_way", "test_mckit_project", "test_mckit_project_quests", "test_mckit_project_places",
        "test_mckit_project_pieces", "test_mckit_project_server", "test_map_layouts",
        "test_dialog_kit", "test_core_shader_kit", "test_studio_v11_remake_and_62_catalog")


def run(name: str) -> tuple[str, int, float, str]:
    begin = time.monotonic()
    result = subprocess.run([sys.executable, "-B", "-m", "unittest", f"tests.{name}"], cwd=ROOT, text=True,
                            encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, check=False)
    return name, result.returncode, time.monotonic() - begin, result.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="test files without .py (default: all)")
    parser.add_argument("--jobs", type=int, default=max(1, min(4, os.cpu_count() or 1)))
    args = parser.parse_args()
    names = args.names or [path.stem for path in sorted((ROOT / "tests").glob("test_*.py"))]
    names.sort(key=lambda name: SLOW.index(name) if name in SLOW else len(SLOW))
    failed: list[str] = []
    begin = time.monotonic()
    with ThreadPoolExecutor(args.jobs) as pool:
        for future in as_completed([pool.submit(run, name) for name in names]):
            name, code, seconds, output = future.result()
            tail = output.strip().splitlines()[-1] if output.strip() else "no output"
            print(f"{'ok  ' if code == 0 else 'FAIL'} {seconds:6.1f}s {name}: {tail}", flush=True)
            if code:
                failed.append(name)
                print(output, flush=True)
    print(f"{len(names) - len(failed)} of {len(names)} test files passed in {time.monotonic() - begin:.0f}s"
          + (f"; failed: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
