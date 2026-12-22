#!/usr/bin/env python3
"""Write season-server-kit.zip into site/downloads. Same input, same bytes."""
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
TARGET = KIT / "site" / "downloads" / "season-server-kit.zip"
TOP = "season-server-kit"
FILES = {
    **{p: p.parent.relative_to(HERE).as_posix().replace(".", "") for p in HERE.rglob("*")
       if p.is_file() and p.relative_to(HERE).parts[0] in ("README.md", "seasons.py", "seasons.conf", "compose.yaml", "server", "settings", "systemd")},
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
