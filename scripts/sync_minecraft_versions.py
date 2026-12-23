"""Mirror Mojang's public version metadata without downloading game binaries.

    sync_minecraft_versions.py --detail 1.21.11 --detail 26.3    all versions of Mojang's manifest: data/minecraft-version-catalog.json
    sync_minecraft_versions.py --profiles 26.3 --profiles 26.4.1    data/minecraft-release-capabilities.json: what the client of a release holds, counted
    sync_minecraft_versions.py --releases                        data/versions.json: numbers of every release servers run, state of Paper and Folia
    sync_minecraft_versions.py --names REPORTS 26.3              what is new since the version before: blocks with their states, items, sounds, particles ...

REPORTS is the folder that the official server writes:  java -DbundlerMainClass=net.minecraft.data.Main -jar server.jar --reports --output OUT   (OUT/reports)

--releases reads the one file version.json out of each official client through range requests. What no interface knows stays as it
stands in data/versions.json and is written by hand: name, Velocity, Geyser, what breaks. New releases are named at the end.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from catalog_io import (
    atomic_write_json,
    require_https_url,
    sha256_bytes,
    strict_json_bytes,
)


MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
MOJANG_METADATA_HOSTS = {"piston-meta.mojang.com", "launchermeta.mojang.com"}
SHA1 = re.compile(r"[0-9a-f]{40}")
OLDEST_RELEASE = "1.21.4"                                               # older ones are named by the catalog; servers that still run them are few
PAPER = "https://fill.papermc.io/v3/projects/{project}/versions/{version}"
PAPER_SHARE = "https://bstats.org/api/v1/plugins/580/charts/minecraft_version/data"


def fetch_json(
    url: str,
    *,
    opener: Callable[..., Any] = urlopen,
) -> tuple[Any, bytes]:
    require_https_url(url, label="Mojang metadata URL", allowed_hosts=MOJANG_METADATA_HOSTS)
    request = Request(url, headers={"User-Agent": "minecraftkit-version-sync/2"})
    try:
        with opener(request, timeout=30) as response:
            payload = response.read()
    except (HTTPError, URLError) as error:
        raise RuntimeError(f"Mojang metadata request failed for {url}: {error}") from error
    return strict_json_bytes(payload, label=url), payload


def normalize_downloads(downloads: Any) -> dict[str, Any]:
    if not isinstance(downloads, dict):
        return {}
    result = {}
    for key in sorted(downloads):
        value = downloads[key]
        if not isinstance(value, dict):
            raise ValueError(f"invalid Mojang download descriptor: {key}")
        url = value.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise ValueError(f"invalid Mojang download URL: {key}")
        result[key] = {
            "sha1": value.get("sha1"),
            "size": value.get("size"),
            "url": url,
        }
    return result


def normalize_detail(version_id: str, document: Any) -> dict[str, Any]:
    if not isinstance(document, dict) or document.get("id") != version_id:
        raise ValueError(f"Mojang detail identity mismatch for {version_id}")
    java_version = document.get("javaVersion")
    if java_version is not None and not isinstance(java_version, dict):
        raise ValueError(f"invalid javaVersion for {version_id}")
    asset_index = document.get("assetIndex")
    if asset_index is not None and not isinstance(asset_index, dict):
        raise ValueError(f"invalid assetIndex for {version_id}")
    return {
        "id": version_id,
        "type": document.get("type"),
        "time": document.get("time"),
        "release_time": document.get("releaseTime"),
        "minimum_launcher_version": document.get("minimumLauncherVersion"),
        "java_version": None if java_version is None else {
            "component": java_version.get("component"),
            "major_version": java_version.get("majorVersion"),
        },
        "asset_index": None if asset_index is None else {
            "id": asset_index.get("id"),
            "sha1": asset_index.get("sha1"),
            "size": asset_index.get("size"),
            "total_size": asset_index.get("totalSize"),
            "url": asset_index.get("url"),
        },
        "downloads": normalize_downloads(document.get("downloads")),
    }


def build_catalog(
    *,
    detail_ids: list[str],
    retrieved_at: str,
    opener: Callable[..., Any] = urlopen,
) -> dict[str, Any]:
    manifest, payload = fetch_json(MANIFEST_URL, opener=opener)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("versions"), list):
        raise ValueError("Mojang version manifest shape is invalid")
    latest = manifest.get("latest")
    if not isinstance(latest, dict) or not all(isinstance(latest.get(key), str) for key in ("release", "snapshot")):
        raise ValueError("Mojang latest version pointers are invalid")

    versions = []
    by_id: dict[str, dict[str, Any]] = {}
    for index, version in enumerate(manifest["versions"]):
        if not isinstance(version, dict):
            raise ValueError(f"versions[{index}] must be an object")
        version_id = version.get("id")
        if not isinstance(version_id, str) or not version_id or version_id in by_id:
            raise ValueError(f"invalid or duplicate Mojang version id at index {index}")
        detail_sha1 = version.get("sha1")
        if not isinstance(detail_sha1, str) or SHA1.fullmatch(detail_sha1) is None:
            raise ValueError(f"invalid Mojang version metadata SHA-1 for {version_id}")
        record = {
            "id": version_id,
            "type": version.get("type"),
            "url": require_https_url(
                version.get("url"),
                label=f"Mojang version URL {version_id}",
                allowed_hosts=MOJANG_METADATA_HOSTS,
            ),
            "time": version.get("time"),
            "release_time": version.get("releaseTime"),
            "sha1": detail_sha1,
            "compliance_level": version.get("complianceLevel"),
        }
        versions.append(record)
        by_id[version_id] = record

    details = {}
    for version_id in sorted(set(detail_ids)):
        if version_id not in by_id:
            raise ValueError(f"requested Mojang version does not exist: {version_id}")
        detail, detail_payload = fetch_json(by_id[version_id]["url"], opener=opener)
        # Mojang publishes SHA-1 for metadata integrity; verify bytes before parsing them into evidence.
        actual_sha1 = hashlib.sha1(detail_payload).hexdigest()
        if actual_sha1 != by_id[version_id]["sha1"]:
            raise ValueError(
                f"Mojang version metadata SHA-1 mismatch for {version_id}: "
                f"expected {by_id[version_id]['sha1']}, got {actual_sha1}"
            )
        details[version_id] = normalize_detail(version_id, detail)

    counts: dict[str, int] = {}
    for version in versions:
        kind = version.get("type")
        if not isinstance(kind, str):
            raise ValueError(f"invalid Mojang version type for {version['id']}")
        counts[kind] = counts.get(kind, 0) + 1
    return {
        "schema_version": 1,
        "retrieved_at": retrieved_at,
        "source": {
            "url": MANIFEST_URL,
            "sha256": sha256_bytes(payload),
        },
        "latest": {"release": latest["release"], "snapshot": latest["snapshot"]},
        "version_count": len(versions),
        "counts_by_type": dict(sorted(counts.items())),
        "versions": versions,
        "details": details,
    }


class RemoteFile(io.RawIOBase):
    """A file on a web server that is read piece by piece, so that one entry of a big zip costs a few kilobytes."""

    def __init__(self, url: str, opener: Callable[..., Any] = urlopen):
        self.url, self.opener, self.at, self.pieces = url, opener, 0, {}
        with opener(Request(url, method="HEAD", headers={"User-Agent": "minecraftkit-version-sync/2"}), timeout=30) as response:
            self.size = int(response.headers["Content-Length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, offset: int, whence: int = 0) -> int:
        self.at = (0, self.at, self.size)[whence] + offset
        return self.at

    def readinto(self, buffer) -> int:
        size = min(len(buffer), self.size - self.at)
        if size <= 0:
            return 0
        block, start = divmod(self.at, 1 << 18)
        if block not in self.pieces:
            first = block << 18
            headers = {"User-Agent": "minecraftkit-version-sync/2", "Range": f"bytes={first}-{min(self.size, first + (1 << 18)) - 1}"}
            with self.opener(Request(self.url, headers=headers), timeout=30) as response:
                self.pieces[block] = response.read()
        data = self.pieces[block][start:start + size]
        buffer[:len(data)] = data
        self.at += len(data)
        return len(data)


def ask(url: str, opener: Callable[..., Any] = urlopen) -> Any:
    """JSON from an interface, or None when it does not know the thing."""
    try:
        with opener(Request(url, headers={"User-Agent": "minecraftkit-version-sync/2"}), timeout=30) as response:
            return json.loads(response.read())
    except HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(f"{url} did not answer: {error}") from error
    except URLError as error:
        raise RuntimeError(f"{url} did not answer: {error}") from error


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def release_facts(record: dict[str, Any], opener: Callable[..., Any] = urlopen) -> dict[str, Any]:
    """What Mojang's own files say about one release."""
    detail, _ = fetch_json(record["url"], opener=opener)
    with zipfile.ZipFile(io.BufferedReader(RemoteFile(detail["downloads"]["client"]["url"], opener), 1 << 16)) as client:
        inside = json.loads(client.read("version.json"))
    pack = inside["pack_version"]
    return {
        "released": record["releaseTime"][:10],
        "protocol": inside["protocol_version"],
        "data_version": inside["world_version"],
        "resource": [pack.get("resource_major", pack.get("resource")), pack.get("resource_minor", 0)],
        "data": [pack.get("data_major", pack.get("data")), pack.get("data_minor", 0)],
        "java": inside["java_version"],
        "server": {key: detail["downloads"]["server"][key] for key in ("sha1", "size", "url")},
    }


def software_state(project: str, version: str, opener: Callable[..., Any] = urlopen) -> dict[str, Any]:
    """How far the makers of Paper or Folia are with one release."""
    found = ask(PAPER.format(project=project, version=version), opener)
    builds = ask(PAPER.format(project=project, version=version) + "/builds", opener) if found else None
    if not builds:
        return {"state": "none"}
    best = next(channel for channel in ("STABLE", "RECOMMENDED", "BETA", "ALPHA") if any(b["channel"] == channel for b in builds))
    those = sorted((b["id"], b["time"][:10]) for b in builds if b["channel"] == best)
    return {
        "state": "stable" if best == "RECOMMENDED" else best.lower(),
        "since": those[0][1],
        "build": those[-1][0],
        "built": those[-1][1],
        "ended": found["version"]["support"].get("end"),
    }


def build_releases(existing: dict[str, Any], *, read_at: str, opener: Callable[..., Any] = urlopen) -> dict[str, Any]:
    """data/versions.json with fresh numbers. Fields written by hand are kept."""
    manifest, _ = fetch_json(MANIFEST_URL, opener=opener)
    wanted = [v for v in manifest["versions"] if v.get("type") == "release" and re.fullmatch(r"\d+(\.\d+)+", v["id"]) and numbers(v["id"]) >= numbers(OLDEST_RELEASE)]
    shares = ask(PAPER_SHARE, opener) or []
    total = sum(row["y"] for row in shares) or 1
    share = {row["name"]: round(100 * row["y"] / total, 1) for row in shares}
    with ThreadPoolExecutor(6) as pool:
        facts = dict(zip([v["id"] for v in wanted], pool.map(lambda v: release_facts(v, opener), wanted)))
        states = {(p, v["id"]): pool.submit(software_state, p, v["id"], opener) for v in wanted for p in ("paper", "folia")}
    releases = {}
    for version, fact in facts.items():
        kept = existing.get("releases", {}).get(version, {"name": "", "breaks": "", "velocity": None})
        releases[version] = {**kept, **fact, "paper": {**states["paper", version].result(), "share": share.get(version, 0)}, "folia": states["folia", version].result(),
                             "world": "dimensions" if numbers(version) >= (26, 1) else "folders"}
    return {**existing, "schema_version": 1, "read_at": read_at, "releases": releases}


def profile(version: str, catalog: dict[str, Any], opener: Callable[..., Any] = urlopen) -> dict[str, Any]:
    """Counts of one official client, read through range requests. Nothing of the game is stored."""
    detail, record = catalog["details"][version], next(v for v in catalog["versions"] if v["id"] == version)
    with zipfile.ZipFile(io.BufferedReader(RemoteFile(detail["downloads"]["client"]["url"], opener), 1 << 16)) as client:
        inside, names = json.loads(client.read("version.json")), client.namelist()
        fonts = [n for n in names if re.fullmatch(r"assets/minecraft/font/.+\.json", n)]
        kinds = {bare(provider["type"]) for n in fonts for provider in json.loads(client.read(n)).get("providers", [])}
    under = lambda pattern: sum(1 for n in names if re.fullmatch(pattern, n))      # noqa: E731
    pack = inside["pack_version"]
    old = numbers(version) < (26, 1)
    return {
        "id": version, "evidence_class": "verified-upstream-artifact-inventory", "client_sha1": detail["downloads"]["client"]["sha1"], "protocol": inside["protocol_version"], "java_major": inside["java_version"],
        "obfuscated": old, "runtime_mappings": "mojang-mapped" if old else "mojang-unobfuscated",
        "resource_pack": {"major": pack["resource_major"], "minor": pack["resource_minor"]}, "data_pack": {"major": pack["data_major"], "minor": pack["data_minor"]},
        "vanilla_inventory": {
            "core_shader_files": under(r"assets/minecraft/shaders/core/.+\.[vf]sh"), "include_shader_files": under(r"assets/minecraft/shaders/include/.+\.glsl"), "post_shader_files": under(r"assets/minecraft/shaders/post/.+\.[vf]sh"),
            "item_geometry_entries": under(r"assets/minecraft/models/item/.+\.json"), "item_definition_entries": under(r"assets/minecraft/items/.+\.json"),
            "built_in_dialog_ids": sorted(m[1] for n in names if (m := re.fullmatch(r"data/minecraft/dialog/(.+)\.json", n))), "built_in_font_json_files": len(fonts), "observed_font_provider_kinds": sorted(kinds)},
        "provenance": {"version_metadata_url": record["url"], "method": "Read-only in-memory client artifact inventory; no game file persisted or redistributed.",
                       "restrictions": "Counts, paths, discriminators, class names, and original summaries only; no Mojang source or assets."},
    }


def write_profiles(path: Path, wanted: list[str], catalog: dict[str, Any], observed_at: str, opener: Callable[..., Any] = urlopen) -> None:
    """Fresh counts for these releases; what people wrote into an entry by hand (paper_features, notes) is kept."""
    document = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"schema_version": 1, "releases": []}
    kept = {entry["id"]: entry for entry in document["releases"]}
    with ThreadPoolExecutor(4) as pool:
        fresh = list(pool.map(lambda v: profile(v, catalog, opener), wanted))
    for entry in fresh:
        kept[entry["id"]] = {**kept.get(entry["id"], {}), **entry}
    atomic_write_json(path, {**document, "observed_at": observed_at, "releases": [kept[v] for v in sorted(kept, key=numbers)]})


KINDS = ("block", "item", "entity_type", "particle_type", "sound_event", "mob_effect", "attribute", "data_component_type", "potion", "game_rule")


def bare(name: str) -> str:
    return name.removeprefix("minecraft:")


def write_names(reports: Path, version: str, data: Path) -> list[str]:
    """Two files out of the reports of an official server: data/block-states-VERSION.json holds every block that is new or has other states than in
    1.21.11, data/names-by-version.json what came and went with each version. Returns the new blocks."""
    import mc_versions
    base, path = mc_versions.forms()[0], data / "names-by-version.json"
    old = json.loads((data / f"block-states-{base}.json").read_text(encoding="utf-8"))["blocks"]
    raw = json.loads((reports / "blocks.json").read_text(encoding="utf-8"))
    states = {bare(k): [b.get("properties", {}), next(s for s in b["states"] if s.get("default")).get("properties", {})] for k, b in raw.items()}
    changed = {k: v for k, v in sorted(states.items()) if old.get(k) != v}
    if version != base:
        note = f"Blocks of Minecraft {version} that {base} does not have, or that have other states there: [states, default]. From the block report of the official server; mc_versions.blocks() puts both files together."
        (data / f"block-states-{version}.json").write_text(json.dumps({"version": version, "from": base, "note": note, "blocks": changed}, separators=(",", ":")) + "\n", encoding="utf-8")
    registries = json.loads((reports / "registries.json").read_text(encoding="utf-8"))
    now = {kind: {bare(n) for n in registries.get(f"minecraft:{kind}", {}).get("entries", {})} for kind in KINDS}
    whole = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"note": f"Names that came with a version (new) or left with it (gone), from the registry reports of the official servers. {base} holds all it has; its blocks and sounds stand in files of their own.", "versions": {}}
    full = {v: mc_versions.names(v, whole["versions"], data) for v in whole["versions"]} | {version: now}
    before = mc_versions.names(base, {base: {"new": {}}}, data)         # the blocks and sounds of the files of their own
    for v in sorted(full, key=mc_versions.order):
        fresh = {k: sorted(full[v][k] - before.get(k, set())) for k in KINDS}
        gone = {k: sorted(before.get(k, set()) - full[v][k]) for k in KINDS}
        whole["versions"][v] = {"new": {k: n for k, n in fresh.items() if n}, "gone": {k: n for k, n in gone.items() if n}}
        before = full[v]
    path.write_text(json.dumps(whole, separators=(",", ":")).replace('"],"', '"],\n"').replace('}},"', '}},\n"') + "\n", encoding="utf-8")
    return [k for k in changed if k not in old]


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=root / "data" / "minecraft-version-catalog.json")
    parser.add_argument("--detail", action="append", default=[], help="Hydrate one version's metadata; repeatable")
    parser.add_argument("--as-of", help="Pinned UTC timestamp for reproducible fixture runs")
    parser.add_argument("--releases", action="store_true", help="Refresh data/versions.json instead of the catalog")
    parser.add_argument("--profiles", action="append", default=[], metavar="VERSION", help="Count what the client of a release holds; repeatable. The catalog must hold its --detail")
    parser.add_argument("--names", nargs=2, metavar=("REPORTS", "VERSION"), help="Take new names out of the reports of an official server")
    args = parser.parse_args()
    if args.names:
        fresh = write_names(Path(args.names[0]), args.names[1], root / "data")
        print(f"{args.names[1]}: {len(fresh)} blocks that 1.21.11 does not have")
        return 0
    if args.releases:
        path = root / "data" / "versions.json"
        existing = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        document = build_releases(existing, read_at=(args.as_of or datetime.now(timezone.utc).isoformat())[:10])
        atomic_write_json(path, document)
        fresh = [v for v in document["releases"] if v not in existing.get("releases", {})]
        print(f"Read {len(document['releases'])} releases into {path.name}." + (f" By hand now: name, velocity and breaks of {', '.join(fresh)}." if fresh else ""))
        return 0
    retrieved_at = args.as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if args.profiles:
        catalog = json.loads(args.output.read_text(encoding="utf-8"))
        missing = [v for v in args.profiles if v not in catalog["details"]]
        if missing:
            raise ValueError(f"{', '.join(missing)}: refresh the catalog first, with --detail for each of them")
        write_profiles(root / "data" / "minecraft-release-capabilities.json", args.profiles, catalog, retrieved_at)
        print(f"Counted the clients of {', '.join(args.profiles)}")
        return 0
    catalog = build_catalog(detail_ids=args.detail, retrieved_at=retrieved_at)
    atomic_write_json(args.output, catalog)
    print(
        f"Refreshed {catalog['version_count']} Mojang versions; "
        f"latest release={catalog['latest']['release']}, snapshot={catalog['latest']['snapshot']}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Minecraft version sync failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
