"""Resolve current Fabric / NeoForge mod toolchain versions for a Minecraft release.

Versions are fetched live from the upstream metadata services (Fabric Meta, the
Fabric and NeoForged Maven repositories, Mojang's piston-meta, and the official
template repositories). When the network is unavailable, the resolver falls back
to a pinned snapshot that records where and when each value was observed, and it
labels every value with the source it came from so callers never confuse a pinned
fallback with a live answer.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

USER_AGENT = "minecraftkit-mod-toolchain/1"
ALLOWED_HOSTS = frozenset({
    "meta.fabricmc.net",
    "maven.fabricmc.net",
    "maven.neoforged.net",
    "maven.parchmentmc.org",
    "piston-meta.mojang.com",
    "raw.githubusercontent.com",
})

FABRIC_GAME_URL = "https://meta.fabricmc.net/v2/versions/game"
FABRIC_LOADER_URL = "https://meta.fabricmc.net/v2/versions/loader"
FABRIC_YARN_URL = "https://meta.fabricmc.net/v2/versions/yarn/{mc}"
LOOM_URL = "https://maven.fabricmc.net/net/fabricmc/fabric-loom/net.fabricmc.fabric-loom.gradle.plugin/maven-metadata.xml"
LOOM_REMAP_URL = (
    "https://maven.fabricmc.net/net/fabricmc/fabric-loom-remap/"
    "net.fabricmc.fabric-loom-remap.gradle.plugin/maven-metadata.xml"
)
FABRIC_API_URL = "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/maven-metadata.xml"
FABRIC_TEMPLATE_WRAPPER_URL = (
    "https://raw.githubusercontent.com/FabricMC/fabric-example-mod/{ref}/gradle/wrapper/gradle-wrapper.properties"
)
NEOFORGE_URL = "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml"
MDG_URL = (
    "https://maven.neoforged.net/releases/net/neoforged/moddev/"
    "net.neoforged.moddev.gradle.plugin/maven-metadata.xml"
)
NEOFORGE_TEMPLATE_WRAPPER_URL = (
    "https://raw.githubusercontent.com/NeoForgeMDKs/MDK-{mc}-ModDevGradle/HEAD/gradle/wrapper/gradle-wrapper.properties"
)
PARCHMENT_URL = "https://maven.parchmentmc.org/org/parchmentmc/data/parchment-{mc}/maven-metadata.xml"
MOJANG_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"

# Pinned fallback, observed 2026-12-03 from the URLs above. Used only when a live
# lookup fails; every value taken from here is reported with source="pinned".
PINNED_RETRIEVED_AT = "2026-12-03"
PINNED: dict[str, Any] = {
    "fabric_loader": "0.20.1",
    "loom": "1.19.7",
    "loom_remap": "1.19.7",
    "fabric_gradle": "9.8.2",
    "fabric_api": {
        "26.3": "0.168.0+26.3",
        "26.2": "0.161.0+26.2",
        "26.1.2": "0.155.3+26.1.2",
        "1.21.11": "0.141.6+1.21.11",
        "1.21.1": "0.116.18+1.21.1",
        "1.20.1": "0.92.12+1.20.1",
    },
    "mdg": "2.0.149",
    "neoforge_gradle": "9.2.1",
    "neoforge": {
        "26.3": "26.3.0.119",
        "26.2": "26.2.0.95",
        "26.1.2": "26.1.2.130",
        "1.21.11": "21.11.48",
        "1.21.1": "21.1.268",
    },
    "parchment": {"1.21.11": "2025.12.20", "1.21.1": "2024.11.17"},
    # Mojang piston-meta javaVersion.majorVersion, sampled per boundary release.
    "java_boundaries": [
        ("26.1", 25),
        ("1.20.5", 21),
        ("1.18", 17),
        ("1.17", 16),
        ("0", 8),
    ],
}

RELEASE_ID = re.compile(r"^(?:1\.\d{1,2}(?:\.\d{1,2})?|\d{2}\.\d{1,2}(?:\.\d{1,2})?)$")
SNAPSHOT_ID = re.compile(r"^\d{2}\.\d{1,2}(?:\.\d{1,2})?-(?:snapshot|pre|rc)-\d{1,3}$")
UNSTABLE_TAG = re.compile(r"(alpha|beta|snapshot|rc|pre)", re.IGNORECASE)


class ToolchainLookupError(RuntimeError):
    """Raised when a version cannot be resolved live or from the pinned snapshot."""


def version_key(value: str) -> tuple[int, ...]:
    """Numeric sort key for dotted versions, ignoring build metadata after '+'."""
    head = value.split("+", 1)[0].split("-", 1)[0]
    return tuple(int(part) for part in re.findall(r"\d+", head))


def base_release(mc_version: str) -> str:
    """'26.4-pre-3' -> '26.4'; '1.21.11' -> '1.21.11'."""
    return mc_version.split("-", 1)[0]


def is_unobfuscated(mc_version: str) -> bool:
    """Minecraft 26.1 is the first release shipped without obfuscation (Fabric blog, 2026-03-14)."""
    return version_key(base_release(mc_version)) >= (26, 1)


def validate_mc_version(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("'mc_version' must be a non-empty string such as '26.3' or '1.21.11'.")
    value = raw.strip()
    if not (RELEASE_ID.match(value) or SNAPSHOT_ID.match(value)):
        raise ValueError(f"'{value}' is not a recognised Minecraft release or 26.x snapshot id.")
    return value


def pinned_java_for(mc_version: str) -> int:
    key = version_key(base_release(mc_version))
    for boundary, java in PINNED["java_boundaries"]:
        if key >= version_key(boundary):
            return java
    return 8


def _default_fetch(url: str, timeout: float) -> bytes:
    host = urlparse(url).hostname or ""
    if urlparse(url).scheme != "https" or host not in ALLOWED_HOSTS:
        raise ToolchainLookupError(f"Refusing to fetch non-allowlisted URL: {url}")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:  # noqa: S310 - host allowlisted above
            return response.read(8 * 1024 * 1024)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise ToolchainLookupError(f"{url}: {error}") from error


def maven_versions(xml_payload: bytes) -> list[str]:
    try:
        root = ElementTree.fromstring(xml_payload)
    except ElementTree.ParseError as error:
        raise ToolchainLookupError(f"Malformed maven-metadata.xml: {error}") from error
    return [node.text.strip() for node in root.iter("version") if node.text and node.text.strip()]


def latest_stable(versions: list[str]) -> str | None:
    stable = [v for v in versions if not UNSTABLE_TAG.search(v)]
    return max(stable, key=version_key) if stable else None


def gradle_from_wrapper(properties: str) -> str | None:
    match = re.search(r"distributionUrl=.*?gradle-([0-9][0-9.]*[0-9])-(?:bin|all)\.zip", properties)
    return match.group(1) if match else None


def neoforge_prefix(mc_version: str) -> str:
    """NeoForge version prefix for a Minecraft release.

    1.21.1 -> '21.1.', 1.21 -> '21.0.', 26.3 -> '26.3.0.', 26.1.2 -> '26.1.2.'
    (observed in maven.neoforged.net neoforge maven-metadata.xml, 2026-12-03).
    """
    parts = [int(p) for p in base_release(mc_version).split(".")]
    if parts[0] == 1:
        minor = parts[1]
        patch = parts[2] if len(parts) > 2 else 0
        return f"{minor}.{patch}."
    patch = parts[2] if len(parts) > 2 else 0
    return f"{parts[0]}.{parts[1]}.{patch}."


@dataclass
class Resolved:
    value: Any
    source: str  # "live" or "pinned"
    url: str
    note: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = {"value": self.value, "source": self.source, "url": self.url}
        if self.note:
            payload["note"] = self.note
        return payload


@dataclass
class ToolchainResolver:
    """Resolve toolchain versions, live first, pinned fallback second."""

    offline: bool = False
    timeout: float = 15.0
    fetch: Callable[[str, float], bytes] = _default_fetch
    errors: list[str] = field(default_factory=list)
    _cache: dict[str, bytes] = field(default_factory=dict)

    def _get(self, url: str) -> bytes | None:
        if self.offline:
            return None
        if url in self._cache:
            return self._cache[url]
        try:
            payload = self.fetch(url, self.timeout)
        except ToolchainLookupError as error:
            self.errors.append(str(error))
            return None
        self._cache[url] = payload
        return payload

    def _json(self, url: str) -> Any | None:
        payload = self._get(url)
        if payload is None:
            return None
        try:
            return json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            self.errors.append(f"{url}: invalid JSON ({error})")
            return None

    def _maven(self, url: str) -> list[str] | None:
        payload = self._get(url)
        if payload is None:
            return None
        try:
            return maven_versions(payload)
        except ToolchainLookupError as error:
            self.errors.append(f"{url}: {error}")
            return None

    # ---- Mojang ---------------------------------------------------------
    def java_version(self, mc_version: str) -> Resolved:
        manifest = self._json(MOJANG_MANIFEST_URL)
        if isinstance(manifest, dict):
            entry = next(
                (v for v in manifest.get("versions", []) if isinstance(v, dict) and v.get("id") == mc_version),
                None,
            )
            url = entry.get("url") if isinstance(entry, dict) else None
            if isinstance(url, str) and urlparse(url).hostname == "piston-meta.mojang.com":
                detail = self._json(url)
                java = detail.get("javaVersion", {}).get("majorVersion") if isinstance(detail, dict) else None
                if isinstance(java, int):
                    return Resolved(java, "live", url)
            elif entry is None:
                self.errors.append(f"{mc_version} is not listed in Mojang's version manifest")
        return Resolved(
            pinned_java_for(mc_version),
            "pinned",
            MOJANG_MANIFEST_URL,
            f"boundary table sampled from piston-meta javaVersion on {PINNED_RETRIEVED_AT}",
        )

    def mojang_lists(self, mc_version: str) -> bool | None:
        manifest = self._json(MOJANG_MANIFEST_URL)
        if not isinstance(manifest, dict):
            return None
        return any(isinstance(v, dict) and v.get("id") == mc_version for v in manifest.get("versions", []))

    # ---- Fabric ---------------------------------------------------------
    def fabric_supports(self, mc_version: str) -> bool | None:
        games = self._json(FABRIC_GAME_URL)
        if not isinstance(games, list):
            return None
        return any(isinstance(g, dict) and g.get("version") == mc_version for g in games)

    def fabric_loader(self) -> Resolved:
        loaders = self._json(FABRIC_LOADER_URL)
        if isinstance(loaders, list):
            stable = [x["version"] for x in loaders if isinstance(x, dict) and x.get("stable") and isinstance(x.get("version"), str)]
            if stable:
                return Resolved(max(stable, key=version_key), "live", FABRIC_LOADER_URL)
        return Resolved(PINNED["fabric_loader"], "pinned", FABRIC_LOADER_URL, f"observed {PINNED_RETRIEVED_AT}")

    def loom(self, mc_version: str) -> Resolved:
        remap = not is_unobfuscated(mc_version)
        url = LOOM_REMAP_URL if remap else LOOM_URL
        versions = self._maven(url)
        found = latest_stable(versions or [])
        if found:
            return Resolved(found, "live", url)
        key = "loom_remap" if remap else "loom"
        return Resolved(PINNED[key], "pinned", url, f"observed {PINNED_RETRIEVED_AT}")

    def fabric_api(self, mc_version: str) -> Resolved:
        versions = self._maven(FABRIC_API_URL)
        if versions is not None:
            matching = [v for v in versions if v.split("+", 1)[-1] == mc_version]
            note = None
            if not matching and mc_version != base_release(mc_version):
                matching = [v for v in versions if v.split("+", 1)[-1] == base_release(mc_version)]
                note = (f"Fabric API tags pre-release builds with +{base_release(mc_version)}; "
                        f"confirm the newest one targets {mc_version}")
            if matching:
                return Resolved(max(matching, key=version_key), "live", FABRIC_API_URL, note)
            return Resolved(None, "live", FABRIC_API_URL, f"no Fabric API build published for {mc_version}")
        pinned = PINNED["fabric_api"].get(mc_version)
        note = f"observed {PINNED_RETRIEVED_AT}" if pinned else f"no pinned Fabric API for {mc_version}; go online"
        return Resolved(pinned, "pinned", FABRIC_API_URL, note)

    def yarn(self, mc_version: str) -> Resolved:
        url = FABRIC_YARN_URL.format(mc=mc_version)
        builds = self._json(url)
        if isinstance(builds, list):
            versions = [b["version"] for b in builds if isinstance(b, dict) and isinstance(b.get("version"), str)]
            if versions:
                return Resolved(max(versions, key=lambda v: int(v.rsplit(".", 1)[-1]) if v.rsplit(".", 1)[-1].isdigit() else 0), "live", url)
            return Resolved(None, "live", url, f"Yarn has no builds for {mc_version}")
        return Resolved(None, "pinned", url, "Yarn lookups have no pinned fallback; go online")

    def fabric_gradle(self, mc_version: str) -> Resolved:
        for ref in (base_release(mc_version), "HEAD"):
            url = FABRIC_TEMPLATE_WRAPPER_URL.format(ref=ref)
            payload = self._get(url)
            version = gradle_from_wrapper(payload.decode("utf-8", "replace")) if payload else None
            if version:
                return Resolved(version, "live", url, f"wrapper used by FabricMC/fabric-example-mod@{ref}")
        return Resolved(PINNED["fabric_gradle"], "pinned", FABRIC_TEMPLATE_WRAPPER_URL.format(ref="HEAD"),
                        f"observed {PINNED_RETRIEVED_AT}")

    # ---- NeoForge -------------------------------------------------------
    def neoforge(self, mc_version: str) -> Resolved:
        prefix = neoforge_prefix(mc_version)
        versions = self._maven(NEOFORGE_URL)
        if versions is not None:
            matching = [v for v in versions if v.startswith(prefix)]
            stable = [v for v in matching if not UNSTABLE_TAG.search(v)]
            if stable:
                return Resolved(max(stable, key=version_key), "live", NEOFORGE_URL)
            if matching:
                return Resolved(max(matching, key=version_key), "live", NEOFORGE_URL,
                                "only beta builds exist for this Minecraft version")
            return Resolved(None, "live", NEOFORGE_URL, f"no NeoForge build with prefix {prefix}")
        pinned = PINNED["neoforge"].get(mc_version)
        note = f"observed {PINNED_RETRIEVED_AT}" if pinned else f"no pinned NeoForge for {mc_version}; go online"
        return Resolved(pinned, "pinned", NEOFORGE_URL, note)

    def mdg(self) -> Resolved:
        found = latest_stable(self._maven(MDG_URL) or [])
        if found:
            return Resolved(found, "live", MDG_URL)
        return Resolved(PINNED["mdg"], "pinned", MDG_URL, f"observed {PINNED_RETRIEVED_AT}")

    def neoforge_gradle(self, mc_version: str) -> Resolved:
        url = NEOFORGE_TEMPLATE_WRAPPER_URL.format(mc=base_release(mc_version))
        payload = self._get(url)
        version = gradle_from_wrapper(payload.decode("utf-8", "replace")) if payload else None
        if version:
            return Resolved(version, "live", url,
                            f"wrapper used by NeoForgeMDKs/MDK-{base_release(mc_version)}-ModDevGradle")
        return Resolved(PINNED["neoforge_gradle"], "pinned", url, f"observed {PINNED_RETRIEVED_AT}")

    def parchment(self, mc_version: str) -> Resolved:
        url = PARCHMENT_URL.format(mc=mc_version)
        versions = self._maven(url)
        if versions is not None:
            stable = [v for v in versions if re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", v)]
            if stable:
                return Resolved(max(stable, key=version_key), "live", url)
            return Resolved(None, "live", url, f"no Parchment release for {mc_version}")
        pinned = PINNED["parchment"].get(mc_version)
        return Resolved(pinned, "pinned", url, f"observed {PINNED_RETRIEVED_AT}" if pinned else "no pinned Parchment")


FABRIC_MIN = "1.20.1"
NEOFORGE_MIN = "1.21.1"


def resolve_toolchain(
    loader: str,
    mc_version: str,
    *,
    mappings: str = "auto",
    resolver: ToolchainResolver | None = None,
) -> dict[str, Any]:
    """Return the versions needed to scaffold a mod for ``loader`` on ``mc_version``.

    Raises ValueError on unsupported combinations; lookup failures are reported in
    ``errors`` and fall back to pinned values when one exists.
    """
    mc_version = validate_mc_version(mc_version)
    resolver = resolver or ToolchainResolver()
    loader = (loader or "").strip().lower()
    unobf = is_unobfuscated(mc_version)
    if mappings not in {"auto", "mojmap", "yarn", "parchment", "none"}:
        raise ValueError("'mappings' must be auto, mojmap, yarn, parchment, or none.")

    result: dict[str, Any] = {
        "loader": loader,
        "mc_version": mc_version,
        "unobfuscated": unobf,
        "java": resolver.java_version(mc_version).as_dict(),
    }
    listed = resolver.mojang_lists(mc_version)
    if listed is False:
        raise ValueError(f"Minecraft {mc_version} is not in Mojang's version manifest.")

    if loader == "fabric":
        if version_key(base_release(mc_version)) < version_key(FABRIC_MIN):
            raise ValueError(f"Fabric scaffolds are supported for Minecraft {FABRIC_MIN}+.")
        supported = resolver.fabric_supports(mc_version)
        if supported is False:
            raise ValueError(f"Fabric Meta does not list Minecraft {mc_version}.")
        if unobf:
            if mappings not in {"auto", "none"}:
                raise ValueError(
                    f"Minecraft {mc_version} ships unobfuscated; no mappings are used. Pass mappings='auto' or 'none'."
                )
            chosen = "none"
        else:
            chosen = "mojmap" if mappings in {"auto", "mojmap"} else mappings
            if chosen == "none":
                raise ValueError(f"Minecraft {mc_version} is obfuscated; choose mojmap or yarn mappings.")
            if chosen == "parchment":
                raise ValueError("Parchment layering is only scaffolded for NeoForge; use mojmap or yarn for Fabric.")
        result.update({
            "mappings": chosen,
            "loom_plugin_id": "net.fabricmc.fabric-loom" if unobf else "net.fabricmc.fabric-loom-remap",
            "loom": resolver.loom(mc_version).as_dict(),
            "fabric_loader": resolver.fabric_loader().as_dict(),
            "fabric_api": resolver.fabric_api(mc_version).as_dict(),
            "gradle": resolver.fabric_gradle(mc_version).as_dict(),
        })
        if chosen == "yarn":
            yarn = resolver.yarn(mc_version)
            if not yarn.value:
                raise ValueError(yarn.note or f"Yarn is unavailable for {mc_version}.")
            result["yarn"] = yarn.as_dict()
    elif loader == "neoforge":
        if version_key(base_release(mc_version)) < version_key(NEOFORGE_MIN):
            raise ValueError(f"NeoForge scaffolds are supported for Minecraft {NEOFORGE_MIN}+.")
        if unobf and mappings not in {"auto", "none"}:
            raise ValueError(f"Minecraft {mc_version} ships unobfuscated; pass mappings='auto' or 'none'.")
        if not unobf and mappings == "yarn":
            raise ValueError("NeoForge uses Mojang names; choose mojmap or parchment.")
        chosen = "none" if unobf else ("parchment" if mappings in {"auto", "parchment"} else "mojmap")
        neo = resolver.neoforge(mc_version)
        if not neo.value:
            raise ValueError(neo.note or f"No NeoForge build is known for {mc_version}.")
        result.update({
            "mappings": chosen,
            "neoforge": neo.as_dict(),
            "moddevgradle": resolver.mdg().as_dict(),
            "gradle": resolver.neoforge_gradle(mc_version).as_dict(),
        })
        if chosen == "parchment":
            parchment = resolver.parchment(mc_version)
            if parchment.value:
                result["parchment"] = parchment.as_dict()
            else:
                result["mappings"] = "mojmap"
                result.setdefault("notes", []).append(
                    f"Parchment has no release for {mc_version}; falling back to plain Mojang names."
                )
    else:
        raise ValueError("'loader' must be 'fabric' or 'neoforge'.")

    sources = {v.get("source") for v in result.values() if isinstance(v, dict) and "source" in v}
    result["resolution"] = "live" if sources == {"live"} else ("pinned" if sources == {"pinned"} else "mixed")
    result["pinned_snapshot_date"] = PINNED_RETRIEVED_AT
    if resolver.errors:
        result["lookup_errors"] = list(resolver.errors)
    return result
