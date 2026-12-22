#!/usr/bin/env python3
"""Write season-parade.zip into site/downloads. Same input, same bytes."""
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
TARGET = KIT / "site" / "downloads" / "season-parade.zip"
TOP = "season-parade"
FILES = {
    **{KIT / "bot" / n: "" for n in ("scenario-runner.mjs", "scenario-format.mjs", "scenario-report.mjs", "shapes.mjs", "rcon.mjs")},
    **{HERE / n: "" for n in ("README.md", "package.json", "season-parade.json", "quick-start.json")},
}


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for source, folder in sorted(FILES.items(), key=lambda item: (item[1], item[0].name)):
            if not source.is_file():
                raise SystemExit(f"missing: {source}")
            info = zipfile.ZipInfo("/".join(filter(None, (TOP, folder, source.name))), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if source.read_bytes()[:2] == b"#!" else 0o644) << 16
            z.writestr(info, source.read_bytes())
    print(f"{TARGET.name}: {len(FILES)} files, {TARGET.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
