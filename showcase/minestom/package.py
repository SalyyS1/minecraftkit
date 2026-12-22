"""Writes the two downloads: the runnable jar and the source as a zip. Run assets.py and `./gradlew build` first.

python3 package.py
"""
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "site" / "downloads"
PARTS = ["README.md", "build.gradle.kts", "settings.gradle.kts", "gradle.properties", "gradlew", "gradlew.bat", "gradle", "src", "assets", "licenses"]


def main() -> None:
    shutil.copyfile(HERE / "artifacts" / "PetalRush-1.0.0.jar", OUT / "PetalRush-1.0.0.jar")
    files = [f for part in PARTS for f in ([HERE / part] if (HERE / part).is_file() else sorted((HERE / part).rglob("*"))) if f.is_file()]
    with zipfile.ZipFile(OUT / "PetalRush-source.zip", "w") as z:
        for f in files:
            entry = zipfile.ZipInfo("petal-rush/" + f.relative_to(HERE).as_posix(), (2026, 1, 1, 0, 0, 0))
            entry.external_attr = (0o755 if f.name == "gradlew" else 0o644) << 16
            z.writestr(entry, f.read_bytes(), zipfile.ZIP_DEFLATED, 9)
    for name in ("PetalRush-1.0.0.jar", "PetalRush-source.zip"):
        print(f"{(OUT / name).stat().st_size:>10}  {name}")


if __name__ == "__main__":
    main()
