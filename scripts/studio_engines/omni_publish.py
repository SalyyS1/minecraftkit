#!/usr/bin/env python3
"""Single-source marketplace compiler and multi-platform publisher for OmniSMP."""

from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bbb_publisher  # noqa: E402
import omni_lint  # noqa: E402

HTTP_USER_AGENT = "OmniSMP/OmniPublish/3.0 (+https://github.com/OmniSMP)"
PUBLISH_STATE_SCHEMA_VERSION = 2

MODRINTH_API_BASE = "https://api.modrinth.com/v2"
HANGAR_API_BASE = "https://hangar.papermc.io/api/v1"
CURSEFORGE_API_BASE = "https://minecraft.curseforge.com/api"
POLYMART_API_BASE = "https://api.polymart.org/v1"
GITHUB_API_BASE = "https://api.github.com"
SPIGOT_LEGACY_UPDATE_URL = "https://api.spigotmc.org/legacy/update.php"
SPIGET_API_BASE = "https://api.spiget.org/v2"

HANGAR_MAX_FILE_BYTES = 10_000_000
HANGAR_MAX_TOTAL_BYTES = 15_000_000
HANGAR_MAX_SLUG_LEN = 28
HANGAR_MAX_VERSION_LEN = 32
HANGAR_MAX_SHORT_DESC_LEN = 120
HANGAR_MAX_EXTERNAL_LINKS = 3
HANGAR_SLUG_RE = re.compile(r"^[A-Za-z0-9-_]{3,28}$")
HANGAR_VERSION_RE = re.compile(r"^[A-Za-z0-9-_.+]{1,32}$")

MODRINTH_MAX_FILE_BYTES = 512 * 1024 * 1024
CURSEFORGE_MAX_FILE_BYTES = 500 * 1024 * 1024
POLYMART_MAX_FILE_BYTES = 500 * 1024 * 1024
GITHUB_MAX_FILE_BYTES = 2 * 1024 * 1024 * 1024
BBB_MAX_V2_RAW_BYTES = 45 * 1024 * 1024
DEFAULT_SHOWCASE_DIR = Path("/root/omnisamp/wiki/site/showcase")
PROXY_SAFE_MAX_BYTES = int(1.85 * 1024 * 1024)  # 1,939,865 bytes (1.85 MiB)

DISCORD_MAX_TOTAL_CHARS = 6000
DISCORD_MAX_FIELDS = 25
DISCORD_MAX_TITLE = 256
DISCORD_MAX_DESC = 4096
DISCORD_MAX_FIELD_NAME = 256
DISCORD_MAX_FIELD_VALUE = 1024
DISCORD_MAX_FOOTER = 2048
DISCORD_EMBED_COLOR = 0x2563EB

GITHUB_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

TARGET_TOKEN_ENV: Dict[str, str] = {
    "modrinth": "MODRINTH_TOKEN",
    "hangar": "HANGAR_API_TOKEN",
    "curseforge": "CURSEFORGE_TOKEN",
    "polymart": "POLYMART_API_KEY",
    "github": "GITHUB_TOKEN",
    "bbb": "BBB_API_TOKEN",
}

ALLOWED_MODRINTH_LOADERS = frozenset(
    {
        "paper",
        "folia",
        "purpur",
        "spigot",
        "bukkit",
        "velocity",
        "waterfall",
        "bungeecord",
        "geyser",
        "sponge",
        "datapack",
        "minecraft",
    }
)

ALL_TARGETS = ("modrinth", "hangar", "curseforge", "polymart", "github", "bbb")
TARGET_ALIASES = {
    "builtbybit": "bbb",
    "bbb": "bbb",
    "modrinth": "modrinth",
    "hangar": "hangar",
    "curseforge": "curseforge",
    "cf": "curseforge",
    "polymart": "polymart",
    "voxel": "polymart",
    "github": "github",
    "gh": "github",
}

FORBIDDEN_HANGAR_DOMAINS = (
    "builtbybit.com",
    "polymart.org",
    "voxel.shop",
    "adf.ly",
    "linkvertise.com",
    "linkvertise.net",
    "gumroad.com",
    "tebex.io",
    "craftingstore.net",
    "patreon.com",
    "ko-fi.com",
    "paypal.me",
    "paypal.com/donate",
    "buymeacoffee.com",
    "boosty.to",
    "lemonsqueezy.com",
    "sellix.io",
    "sellpass.io",
    "payhip.com",
)

URL_SHORTENER_DOMAINS = (
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "rebrand.ly",
    "is.gd",
    "shorturl.at",
    "cutt.ly",
    "rb.gy",
    "ow.ly",
    "goo.gl",
    "v.gd",
    "tiny.cc",
    "lootlabs.gg",
    "loot-link.com",
    "link-center.net",
    "direct-link.net",
    "sub2unlock.com",
    "shrtco.de",
    "bl.ink",
    "buff.ly",
    "t.ly",
    "lnk.to",
)

_FORBIDDEN_DOMAINS_ALT = "|".join(re.escape(d) for d in FORBIDDEN_HANGAR_DOMAINS)
_SHORTENER_DOMAINS_ALT = "|".join(re.escape(d) for d in URL_SHORTENER_DOMAINS)

FORBIDDEN_HANGAR_URL_RE = re.compile(
    r"https?://[^\s\)\]\'\"]*(?:"
    + _FORBIDDEN_DOMAINS_ALT
    + r"|spigotmc\.org/resources/[^\s\)\]]*premium"
    + r")[^\s\)\]\'\"]*",
    re.IGNORECASE,
)

FORBIDDEN_HANGAR_DOMAIN_RE = re.compile(
    r"(?<![A-Za-z0-9@._-])(?:https?://)?(?:(?:[A-Za-z0-9-]+\.)+)?(?:"
    + _FORBIDDEN_DOMAINS_ALT
    + r"|spigotmc\.org/resources/[^\s\)\]]*premium"
    + r")(?:/[^\s\)\]\'\"<>]*)?(?![A-Za-z0-9-])",
    re.IGNORECASE,
)

URL_SHORTENER_RE = re.compile(
    r"(?<![A-Za-z0-9@._-])(?:https?://)?(?:(?:[A-Za-z0-9-]+\.)+)?(?:"
    + _SHORTENER_DOMAINS_ALT
    + r")(?:/[^\s\)\]\'\"<>]*)?(?![A-Za-z0-9-])",
    re.IGNORECASE,
)

AFFILIATE_PARAM_RE = re.compile(
    r"(?:https?://[^\s\)\]\'\"<>]*|(?<![A-Za-z0-9@._-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?:/[^\s\)\]\'\"<>]*)?)"
    r"[?&](?:aff|affiliate|ref|referral|utm_affiliate|partner|promo|coupon)=[^\s&\)\]\'\"<>]+",
    re.IGNORECASE,
)

COUPON_PATTERN_RE = re.compile(
    r"\b(?:"
    r"(?:use|apply|enter)\s+(?:coupon|promo|discount)?\s*code\s+[A-Z0-9_-]{3,}"
    r"|(?:coupon|promo|discount)\s+code\s*[:=]?\s*[A-Z0-9_-]{3,}"
    r"|\d{1,2}%\s+off\s+(?:with|using|sale|coupon|promo)"
    r"|limited[- ]time\s+(?:coupon|promo|discount)"
    r")\b",
    re.IGNORECASE,
)

PAID_UPSELL_PATTERN_RE = re.compile(
    r"\b(?:"
    r"upgrade\s+to\s+(?:pro|premium|full|paid)"
    r"|buy\s+(?:the\s+)?(?:pro|premium|full)\s+(?:version|edition|plugin)"
    r"|purchase\s+(?:the\s+)?(?:pro|premium|full|license)"
    r"|unlock\s+(?:pro|premium|full)\s+features?"
    r"|paid\s+(?:pro|premium|addon|add-on|edition|version)"
    r"|lite\s+version\s+(?:limited|restricted|upgrade)"
    r"|requires?\s+(?:a\s+)?paid\s+license"
    r"|license\s+key\s+required"
    r")\b",
    re.IGNORECASE,
)

_POS_PRICE_NUM = r"(?:[1-9]\d*(?:\.\d{1,2})?|0\.(?:0[1-9]|[1-9]\d?))"
PRICE_MENTION_RE = re.compile(
    r"(?:"
    r"(?:[$\u00a3\u20ac\u00a5])\s*" + _POS_PRICE_NUM
    + r"|\b" + _POS_PRICE_NUM + r"\s*[$\u00a3\u20ac\u00a5]"
    + r"|\b(?:USD|EUR|GBP|CAD|AUD)\s+" + _POS_PRICE_NUM + r"\b"
    + r"|\b" + _POS_PRICE_NUM + r"\s*(?:USD|EUR|GBP|CAD|AUD)\b"
    + r")",
    re.IGNORECASE,
)

# Offline fallback mapping for verified Bukkit/Paper CurseForge gameVersion IDs used in --dry-run mode.
CURSEFORGE_OFFLINE_VERSION_IDS: Dict[str, int] = {
    "1.20.4": 10407,
    "1.20.6": 11198,
    "1.21": 11457,
    "1.21.1": 11779,
    "1.21.4": 12281,
    "1.21.5": 12912,
    "1.21.6": 13105,
    "1.21.11": 13410,
    "bukkit": 1,
    "paper": 9639,
    "java-21": 11135,
}

KNOWN_MC_VERSIONS_ORDERED: Tuple[str, ...] = (
    "1.20.4",
    "1.20.6",
    "1.21",
    "1.21.1",
    "1.21.4",
    "1.21.5",
    "1.21.6",
    "1.21.11",
    "26.1",
    "26.3",
)

URL_BALANCED_PAT = r"https?://(?:[^\s()<>\"\'\]]+|\([^\s()<>\"\'\]]*\))+"
MD_LINK_RE = re.compile(r"(?<!!)\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\((" + URL_BALANCED_PAT + r")\)")
MD_LINK_ANY_RE = re.compile(
    r"(?<!!)\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\(((?:[^\s()<>\"\'\]]+|\([^\s()<>\"\'\]]*\))+)\)"
)
MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((" + URL_BALANCED_PAT + r")\)")
BARE_URL_RE = re.compile(r"(?<![(\[\'\"=])" + URL_BALANCED_PAT)


@dataclass(frozen=True)
class PolicyIssue:
    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class ArtifactInfo:
    path: Path
    filename: str
    size_bytes: int
    sha256: str
    valid_zip: bool
    checksum_verified: bool


@dataclass
class ReleaseBundle:
    bundle_dir: Path
    name: str
    slug: str
    title: str
    tag_line: str
    version: str
    price: float
    currency: str
    wiki_url: str
    hub_url: str
    support_url: str
    supported_versions: str
    platforms: List[str]
    java_requirement: int
    languages: List[str]
    version_tiers: List[str]
    tags: List[str]
    listing_md: str
    changelog_md: str
    metadata: Dict[str, Any]
    publish_config: Dict[str, Any]
    artifacts: List[ArtifactInfo]
    primary_artifact: Optional[ArtifactInfo]
    bbb_resource_id: Optional[int]
    bbb_url: str
    validation_report: bbb_publisher.BundleValidationReport


@dataclass
class CompiledBundle:
    builtbybit_bbcode: str
    spigotmc_bbcode: str
    hangar_md: str
    modrinth_md: str
    github_release_md: str
    discord_embed: Dict[str, Any]
    issues: Dict[str, List[PolicyIssue]] = field(default_factory=dict)
    sanitized_notes: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


class MultipartFormBuilder:
    """Zero-dependency multipart/form-data builder with per-part Content-Type support."""

    def __init__(self, boundary: Optional[str] = None) -> None:
        self.boundary = boundary or f"OmniPublishBoundary{uuid.uuid4().hex}"
        self._parts: List[Dict[str, Any]] = []

    def add_field(
        self,
        name: str,
        value: str,
        content_type: Optional[str] = None,
        parsed_json: Optional[Any] = None,
    ) -> None:
        self._parts.append(
            {
                "kind": "field",
                "name": name,
                "value": value,
                "content_type": content_type,
                "parsed_json": parsed_json,
            }
        )

    def add_json_part(self, name: str, payload: Any) -> None:
        serialized = json.dumps(payload, ensure_ascii=True)
        self.add_field(
            name=name,
            value=serialized,
            content_type="application/json",
            parsed_json=payload,
        )

    def add_file(
        self,
        name: str,
        filename: str,
        file_bytes: bytes,
        content_type: str = "application/java-archive",
        sha256: Optional[str] = None,
    ) -> None:
        digest = sha256 or hashlib.sha256(file_bytes).hexdigest()
        self._parts.append(
            {
                "kind": "file",
                "name": name,
                "filename": filename,
                "data": file_bytes,
                "size_bytes": len(file_bytes),
                "sha256": digest,
                "content_type": content_type,
            }
        )

    def build_bytes(self) -> Tuple[bytes, str]:
        chunks: List[bytes] = []
        for part in self._parts:
            chunks.append(f"--{self.boundary}\r\n".encode("ascii"))
            if part["kind"] == "field":
                chunks.append(
                    f'Content-Disposition: form-data; name="{part["name"]}"\r\n'.encode("utf-8")
                )
                if part["content_type"]:
                    chunks.append(f'Content-Type: {part["content_type"]}\r\n'.encode("ascii"))
                chunks.append(b"\r\n")
                chunks.append(part["value"].encode("utf-8"))
                chunks.append(b"\r\n")
            else:
                chunks.append(
                    (
                        f'Content-Disposition: form-data; name="{part["name"]}"; '
                        f'filename="{part["filename"]}"\r\n'
                    ).encode("utf-8")
                )
                chunks.append(f'Content-Type: {part["content_type"]}\r\n\r\n'.encode("ascii"))
                chunks.append(part["data"])
                chunks.append(b"\r\n")
        chunks.append(f"--{self.boundary}--\r\n".encode("ascii"))
        return b"".join(chunks), f"multipart/form-data; boundary={self.boundary}"

    def describe_parts(self, redact_fields: Sequence[str] = ("api_key",)) -> List[Dict[str, Any]]:
        redacted = set(redact_fields)
        out: List[Dict[str, Any]] = []
        for part in self._parts:
            if part["kind"] == "field":
                entry: Dict[str, Any] = {
                    "kind": "field",
                    "name": part["name"],
                    "content_type": part["content_type"] or "text/plain; charset=utf-8",
                }
                if part["name"] in redacted:
                    entry["value"] = "<REDACTED>"
                elif part["parsed_json"] is not None:
                    entry["json"] = part["parsed_json"]
                else:
                    entry["value"] = part["value"]
                out.append(entry)
            else:
                out.append(
                    {
                        "kind": "file",
                        "name": part["name"],
                        "filename": part["filename"],
                        "content_type": part["content_type"],
                        "size_bytes": part["size_bytes"],
                        "sha256": part["sha256"],
                    }
                )
        return out


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _sha512_file(path: Path) -> str:
    digest = hashlib.sha512()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "-", name.strip())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return cleaned or "omniproject"


def _github_repo_slug(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_.-]+", "-", name.strip().lower())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(".-")
    return cleaned or "omniproject"


def _default_github_repo(bundle: ReleaseBundle) -> str:
    return f"OmniSMP/{_github_repo_slug(bundle.name)}"


def _is_valid_github_repo(repo: str) -> bool:
    if not GITHUB_REPO_RE.match(repo):
        return False
    if ".." in repo:
        return False
    owner, name = repo.split("/", 1)
    if owner.startswith(".") or owner.endswith(".") or name.startswith(".") or name.endswith("."):
        return False
    return True


def _artifact_mime_type(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".zip"):
        return "application/zip"
    if lower.endswith(".jar"):
        return "application/java-archive"
    return "application/octet-stream"


def _resolve_upload_artifacts(bundle: ReleaseBundle) -> List[ArtifactInfo]:
    ordered: List[ArtifactInfo] = []
    seen: set[str] = set()
    if bundle.primary_artifact is not None:
        ordered.append(bundle.primary_artifact)
        seen.add(bundle.primary_artifact.filename)

    editions = bundle.metadata.get("editions")
    edition_names: List[str] = []
    if isinstance(editions, dict):
        edition_names.extend(str(v).strip() for v in editions.values() if str(v).strip())
    elif isinstance(editions, list):
        edition_names.extend(str(v).strip() for v in editions if str(v).strip())

    by_name = {art.filename: art for art in bundle.artifacts}
    for fname in edition_names:
        art = by_name.get(fname)
        if art is not None and art.filename not in seen:
            ordered.append(art)
            seen.add(art.filename)

    for art in bundle.artifacts:
        if art.filename not in seen:
            ordered.append(art)
            seen.add(art.filename)

    return ordered


def _is_server_setup(bundle: ReleaseBundle) -> bool:
    ptype = str(bundle.metadata.get("product_type") or bundle.metadata.get("kind") or "").strip().lower()
    if ptype == "setup":
        return True
    if ptype == "plugin":
        return False
    editions = bundle.metadata.get("editions")
    if isinstance(editions, (dict, list)) and len(editions) > 0:
        return True
    if bundle.primary_artifact and bundle.primary_artifact.filename.lower().endswith(".zip"):
        combined = f"{bundle.name} {bundle.title} {bundle.tag_line}".lower()
        if "setup" in combined:
            return True
    return False


def _deobfuscate_domains(text: str) -> str:
    text = re.sub(
        r"\[\s*\.\s*\]|\(\s*\.\s*\)|\{\s*\.\s*\}|\[\s*dot\s*\]|\(\s*dot\s*\)|\{\s*dot\s*\}|\s+dot\s+",
        ".",
        text,
        flags=re.IGNORECASE,
    )
    # Collapse spaced-dot domain obfuscation such as "builtbybit . com" or "builtbybit. com".
    return re.sub(
        r"(?<=[A-Za-z0-9-])\s+\.\s*(?=[A-Za-z0-9-])"
        r"|(?<=[A-Za-z0-9-])\.\s+(?=(?:com|net|org|io|gg|ly|shop|ink)\b)",
        ".",
        text,
        flags=re.IGNORECASE,
    )


def _truncate_markdown_safe(text: str, max_len: int) -> str:
    if max_len <= 0:
        return ""
    if len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]

    cut = text[: max_len - 3]
    # Prefer breaking on a newline or space so words and links stay intact.
    split_at = max(cut.rfind("\n"), cut.rfind(" "))
    if split_at >= int((max_len - 3) * 0.55):
        cut = cut[:split_at]

    # Strip incomplete Markdown link or inline syntax tails.
    cut = re.sub(r"\[[^\]]*\]\([^)]*$", "", cut)
    cut = re.sub(r"\[[^\]]*$", "", cut)
    cut = cut.rstrip(" \t\r\n([`*_~|-")

    # Balance unmatched backticks or bold markers if truncation split a span.
    if cut.count("`") % 2 == 1:
        last_bt = cut.rfind("`")
        if last_bt != -1:
            cut = cut[:last_bt].rstrip()
    if cut.count("**") % 2 == 1:
        last_bold = cut.rfind("**")
        if last_bold != -1:
            cut = cut[:last_bold].rstrip()

    if not cut:
        cut = text[: max_len - 3].rstrip()
    return cut + "..."


def _expand_mc_versions(bundle: ReleaseBundle) -> List[str]:
    explicit = bundle.publish_config.get("minecraft_versions")
    if isinstance(explicit, list) and explicit:
        return [str(v).strip() for v in explicit if str(v).strip()]

    raw = bundle.supported_versions
    if "26.3" in raw or "26.1" in raw:
        return list(KNOWN_MC_VERSIONS_ORDERED)
    if "1.21.6" in raw:
        return ["1.20.4", "1.20.6", "1.21.1", "1.21.4", "1.21.5", "1.21.6"]
    found = re.findall(r"\b\d+\.\d+(?:\.\d+)?\b", raw)
    return found if found else ["1.21.4", "1.21.5", "1.21.6"]


def _compact_hangar_versions(bundle: ReleaseBundle) -> List[str]:
    hangar_cfg = bundle.publish_config.get("targets", {}).get("hangar", {})
    explicit = hangar_cfg.get("platform_versions")
    if isinstance(explicit, list) and explicit:
        return [str(v).strip() for v in explicit if str(v).strip()]

    versions = _expand_mc_versions(bundle)
    has_120_121 = any(v.startswith(("1.20.", "1.21")) for v in versions)
    has_26 = any(v.startswith("26.") for v in versions)
    ranges: List[str] = []
    if has_120_121:
        legacy_set = [v for v in versions if v.startswith(("1.20.", "1.21"))]
        ranges.append(f"{legacy_set[0]}-{legacy_set[-1]}" if len(legacy_set) > 1 else legacy_set[0])
    if has_26:
        modern_set = [v for v in versions if v.startswith("26.")]
        ranges.append(f"{modern_set[0]}-{modern_set[-1]}" if len(modern_set) > 1 else modern_set[0])
    return ranges if ranges else versions


def _normalize_loaders(platforms: Sequence[str], publish_cfg: Dict[str, Any]) -> List[str]:
    explicit = publish_cfg.get("loaders")
    raw = explicit if isinstance(explicit, list) and explicit else list(platforms)
    out: List[str] = []
    for item in raw:
        token = str(item).strip().lower()
        if token and token not in out:
            out.append(token)
    return out or ["paper", "purpur", "folia"]


def _synthesize_changelog(name: str, version: str, tag_line: str, listing_md: str) -> str:
    excluded_section_tokens = (
        "frequently asked",
        "faq",
        "dependencies",
        "licensing",
        "complete omnismp ecosystem",
        "ecosystem",
        "configuration files & multi-version",
        "requirements",
    )
    excluded_bullet_prefixes = (
        "java runtime",
        "server software",
        "supported software",
        "yaml structure",
        "languages included",
        "license keys",
        "required server software",
        "mandatory plugin",
        "optional integrations",
        "included free open-source",
        "price",
        "documentation",
        "support discord",
        "all-in-one setup",
        "sibling standalone",
    )

    preferred_bullets: List[str] = []
    secondary_bullets: List[str] = []
    current_section = ""
    in_code_fence = False

    for raw_line in listing_md.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            continue

        h_match = re.match(r"^(#{1,6})\s+(.+?)\s*$", stripped)
        if h_match:
            current_section = h_match.group(2).strip().lower()
            continue

        if not re.match(r"^[-*+]\s+", stripped):
            continue
        if any(tok in current_section for tok in excluded_section_tokens):
            continue

        # Skip indented sub-bullets that usually enumerate dependency downloads.
        if len(raw_line) - len(raw_line.lstrip(" ")) >= 2:
            continue

        clean = MD_LINK_RE.sub(r"\1", stripped)
        body = re.sub(r"^[-*+]\s+", "", clean).strip()
        plain_body = re.sub(r"[*_`]", "", body).strip()
        lower_plain = plain_body.lower()

        if not plain_body or "?" in plain_body.split(" - ", 1)[0]:
            continue
        if any(lower_plain.startswith(pref) for pref in excluded_bullet_prefixes):
            continue
        if "luckperms" in lower_plain or "viaversion" in lower_plain:
            continue

        bullet_line = f"- {body}"
        if any(
            tok in current_section
            for tok in ("feature", "included plugins", "command", "highlight", "overview", "capability", "module")
        ):
            if bullet_line not in preferred_bullets:
                preferred_bullets.append(bullet_line)
        else:
            if bullet_line not in secondary_bullets:
                secondary_bullets.append(bullet_line)

    bullets = (preferred_bullets + secondary_bullets)[:4]
    lines = [
        f"## {name} v{version}",
        "",
        tag_line if tag_line else f"Release v{version} for Paper, Purpur, and Folia.",
        "",
        "### Highlights",
    ]
    if bullets:
        lines.extend(bullets)
    else:
        lines.append("- Verified 20.0 TPS on Paper, Purpur, and Folia with zero console errors.")
        lines.append("- Zero-hardcode YAML configuration with Dual UI (Chest GUI + Native Dialogs).")
    return "\n".join(lines).strip() + "\n"


def load_bundle(bundle_dir: Path | str) -> ReleaseBundle:
    root = Path(bundle_dir).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Bundle directory does not exist: {root}")

    listing_path = root / "listing.md"
    metadata_path = root / "metadata.json"
    tags_path = root / "tags.json"
    publish_path = root / "publish.json"
    changelog_path = root / "changelog.md"

    if not listing_path.is_file():
        raise FileNotFoundError(f"Missing required listing.md in {root}")
    if not metadata_path.is_file():
        raise FileNotFoundError(f"Missing required metadata.json in {root}")
    if not tags_path.is_file():
        raise FileNotFoundError(f"Missing required tags.json in {root}")

    listing_md = listing_path.read_text(encoding="utf-8")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    tags_raw = json.loads(tags_path.read_text(encoding="utf-8"))
    publish_cfg: Dict[str, Any] = (
        json.loads(publish_path.read_text(encoding="utf-8")) if publish_path.is_file() else {}
    )

    if isinstance(tags_raw, list):
        tags = [str(t).strip() for t in tags_raw if str(t).strip()]
        tags_wiki = ""
    elif isinstance(tags_raw, dict):
        tags = [str(t).strip() for t in tags_raw.get("tags", []) if str(t).strip()]
        tags_wiki = str(tags_raw.get("wiki_url", "")).strip()
    else:
        tags = []
        tags_wiki = ""

    validation_report = bbb_publisher.validate_bundle(root)
    verified_map = {rec.filename: rec.verified for rec in validation_report.artifacts}

    artifact_paths = sorted(
        p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".jar", ".zip"}
    )
    artifacts: List[ArtifactInfo] = []
    for art_path in artifact_paths:
        artifacts.append(
            ArtifactInfo(
                path=art_path,
                filename=art_path.name,
                size_bytes=art_path.stat().st_size,
                sha256=_sha256_file(art_path).lower(),
                valid_zip=zipfile.is_zipfile(art_path),
                checksum_verified=bool(verified_map.get(art_path.name, False)),
            )
        )

    declared_artifact = str(metadata.get("artifact") or publish_cfg.get("artifact") or "").strip()
    primary_artifact: Optional[ArtifactInfo] = None
    if declared_artifact:
        for art in artifacts:
            if art.filename == declared_artifact:
                primary_artifact = art
                break
    if primary_artifact is None and artifacts:
        primary_artifact = artifacts[0]

    name = str(metadata.get("name") or publish_cfg.get("product") or root.name).strip()
    hangar_cfg = publish_cfg.get("targets", {}).get("hangar", {})
    slug = str(
        hangar_cfg.get("slug") or metadata.get("hangar_slug") or metadata.get("slug") or _slugify(name)
    ).strip()
    title = str(metadata.get("title") or name).strip()
    tag_line = str(metadata.get("tag_line") or "").strip()
    version = str(metadata.get("version") or publish_cfg.get("version") or "1.0.0").strip()
    price = float(metadata.get("price", 0.0))
    currency = str(metadata.get("currency") or "USD").strip()
    wiki_url = str(metadata.get("wiki_url") or tags_wiki or publish_cfg.get("wiki_url") or "").strip()
    hub_url = str(metadata.get("hub_url") or "https://omnisamp.github.io/").strip()
    support_url = str(metadata.get("support_url") or "https://discord.gg/Pk2ahrtgAG").strip()
    supported_versions = str(metadata.get("supported_versions") or "1.20.4 - 26.3+").strip()
    platforms = [str(p).strip() for p in metadata.get("platforms", ["Paper", "Purpur", "Folia"]) if str(p).strip()]
    java_req = int(metadata.get("java_requirement", 21))
    languages = [str(lang).strip() for lang in metadata.get("languages", ["en"]) if str(lang).strip()]
    version_tiers = [str(t).strip() for t in metadata.get("version_tiers", []) if str(t).strip()]

    bbb_id_raw = metadata.get("bbb_resource_id")
    bbb_resource_id = int(bbb_id_raw) if bbb_id_raw is not None and str(bbb_id_raw).strip() else None
    bbb_url = str(metadata.get("bbb_url") or "").strip()

    if changelog_path.is_file():
        changelog_md = changelog_path.read_text(encoding="utf-8")
    else:
        changelog_md = _synthesize_changelog(name, version, tag_line, listing_md)

    return ReleaseBundle(
        bundle_dir=root,
        name=name,
        slug=slug,
        title=title,
        tag_line=tag_line,
        version=version,
        price=price,
        currency=currency,
        wiki_url=wiki_url,
        hub_url=hub_url,
        support_url=support_url,
        supported_versions=supported_versions,
        platforms=platforms,
        java_requirement=java_req,
        languages=languages,
        version_tiers=version_tiers,
        tags=tags,
        listing_md=listing_md,
        changelog_md=changelog_md,
        metadata=metadata,
        publish_config=publish_cfg,
        artifacts=artifacts,
        primary_artifact=primary_artifact,
        bbb_resource_id=bbb_resource_id,
        bbb_url=bbb_url,
        validation_report=validation_report,
    )


# ---------------------------------------------------------------------------
# AST Markdown Parser & Multi-Platform Cross-Compiler
# ---------------------------------------------------------------------------


@dataclass
class HeadingBlock:
    level: int
    text: str


@dataclass
class CodeBlock:
    lang: str
    code: str


@dataclass
class HrBlock:
    pass


@dataclass
class ImageBlock:
    alt: str
    url: str


@dataclass
class ListItem:
    indent: int
    text: str
    ordered: bool = False


@dataclass
class ListBlock:
    items: List[ListItem]


@dataclass
class QuoteBlock:
    children: List[Any]


@dataclass
class TableBlock:
    headers: List[str]
    rows: List[List[str]]


@dataclass
class SpoilerBlock:
    title: str
    children: List[Any]


@dataclass
class CenterBlock:
    children: List[Any]


@dataclass
class ParagraphBlock:
    text: str


BBCODE_PAIRED_TAGS = frozenset(
    {
        "B",
        "I",
        "U",
        "S",
        "URL",
        "IMG",
        "SIZE",
        "COLOR",
        "FONT",
        "CENTER",
        "LEFT",
        "RIGHT",
        "LIST",
        "QUOTE",
        "SPOILER",
        "TABLE",
        "TR",
        "TH",
        "TD",
        "HR",
    }
)


def _apply_conditional_directives(
    md_text: str,
    target: str,
    issues: Optional[List[PolicyIssue]] = None,
) -> str:
    """Resolve <!-- only:t1,t2 --> and <!-- exclude:t1 --> blocks for target."""
    out_lines: List[str] = []
    skip_stack: List[Tuple[str, bool, int]] = []
    only_re = re.compile(r"^\s*<!--\s*only\s*:\s*([a-z0-9_,\s-]+)\s*-->\s*$", re.IGNORECASE)
    endonly_re = re.compile(r"^\s*<!--\s*endonly\s*-->\s*$", re.IGNORECASE)
    excl_re = re.compile(r"^\s*<!--\s*exclude\s*:\s*([a-z0-9_,\s-]+)\s*-->\s*$", re.IGNORECASE)
    endexcl_re = re.compile(r"^\s*<!--\s*endexclude\s*-->\s*$", re.IGNORECASE)

    norm_target = target.lower()
    for line_no, line in enumerate(md_text.splitlines(), start=1):
        m_only = only_re.match(line)
        if m_only:
            allowed = {t.strip().lower() for t in m_only.group(1).split(",") if t.strip()}
            skip_stack.append(("only", norm_target not in allowed, line_no))
            continue
        if endonly_re.match(line):
            if skip_stack:
                skip_stack.pop()
            continue
        m_excl = excl_re.match(line)
        if m_excl:
            blocked = {t.strip().lower() for t in m_excl.group(1).split(",") if t.strip()}
            skip_stack.append(("exclude", norm_target in blocked, line_no))
            continue
        if endexcl_re.match(line):
            if skip_stack:
                skip_stack.pop()
            continue
        if not any(flag for _, flag, _ in skip_stack):
            out_lines.append(line)

    if issues is not None and skip_stack:
        for kind, _, opened_line in skip_stack:
            issues.append(
                PolicyIssue(
                    "MD-UNCLOSED-DIRECTIVE",
                    "error",
                    f"Unclosed <!-- {kind}:... --> conditional directive starting at line {opened_line}.",
                )
            )
    return "\n".join(out_lines)


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = _split_table_row(stripped)
    return bool(cells) and all(re.match(r"^:?-{3,}:?$", c) for c in cells)


def _split_table_row(line: str) -> List[str]:
    working = line.strip()
    if working.startswith("|"):
        working = working[1:]
    if working.endswith("|") and not working.endswith(r"\|"):
        working = working[:-1]
    parts = re.split(r"(?<!\\)\|", working)
    return [p.replace(r"\|", "|").strip() for p in parts]


def parse_markdown_ast_with_issues(md_text: str) -> Tuple[List[Any], List[PolicyIssue]]:
    lines = md_text.splitlines()
    parse_issues: List[PolicyIssue] = []
    blocks, _ = _parse_lines_to_blocks(lines, 0, len(lines), parse_issues=parse_issues)
    return blocks, parse_issues


def parse_markdown_ast(md_text: str) -> List[Any]:
    blocks, _ = parse_markdown_ast_with_issues(md_text)
    return blocks


def _has_matching_closing_directive(
    lines: List[str],
    start: int,
    end: int,
    open_re: re.Pattern[str],
    close_re: re.Pattern[str],
) -> bool:
    depth = 1
    in_fence = False
    for idx in range(start, end):
        ln = lines[idx]
        if re.match(r"^\s*```", ln):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if open_re.match(ln):
            depth += 1
        elif close_re.match(ln):
            depth -= 1
            if depth == 0:
                return True
    return False


def _parse_lines_to_blocks(
    lines: List[str],
    start: int,
    end: int,
    *,
    parse_issues: Optional[List[PolicyIssue]] = None,
    closing_kind: Optional[str] = None,
) -> Tuple[List[Any], int]:
    blocks: List[Any] = []
    idx = start
    spoiler_start_re = re.compile(r"^\s*<!--\s*spoiler\s*:\s*(.+?)\s*-->\s*$", re.IGNORECASE)
    spoiler_end_re = re.compile(r"^\s*<!--\s*endspoiler\s*-->\s*$", re.IGNORECASE)
    center_start_re = re.compile(r"^\s*<!--\s*center\s*-->\s*$", re.IGNORECASE)
    center_end_re = re.compile(r"^\s*<!--\s*endcenter\s*-->\s*$", re.IGNORECASE)
    fence_re = re.compile(r"^\s*```([A-Za-z0-9_+-]*)\s*$")
    heading_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    hr_re = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
    img_only_re = re.compile(r"^\s*!\[([^\]]*)\]\((" + URL_BALANCED_PAT + r")\)\s*$")
    ulist_re = re.compile(r"^(\s*)[-*+]\s+(.+?)\s*$")
    olist_re = re.compile(r"^(\s*)\d+[.)]\s+(.+?)\s*$")
    quote_re = re.compile(r"^\s*>\s?(.*)$")

    while idx < end:
        line = lines[idx]
        stripped = line.strip()

        if not stripped:
            idx += 1
            continue

        if spoiler_end_re.match(line):
            if closing_kind == "spoiler":
                return blocks, idx + 1
            if parse_issues is not None:
                parse_issues.append(
                    PolicyIssue(
                        "MD-UNBALANCED-DIRECTIVE",
                        "error",
                        f"Stray closing <!-- endspoiler --> directive at line {idx + 1} with no matching opening spoiler.",
                    )
                )
            idx += 1
            continue

        if center_end_re.match(line):
            if closing_kind == "center":
                return blocks, idx + 1
            if parse_issues is not None:
                parse_issues.append(
                    PolicyIssue(
                        "MD-UNBALANCED-DIRECTIVE",
                        "error",
                        f"Stray closing <!-- endcenter --> directive at line {idx + 1} with no matching opening center.",
                    )
                )
            idx += 1
            continue

        m_sp = spoiler_start_re.match(line)
        if m_sp:
            sp_title = m_sp.group(1).strip()
            if not _has_matching_closing_directive(lines, idx + 1, end, spoiler_start_re, spoiler_end_re):
                if parse_issues is not None:
                    parse_issues.append(
                        PolicyIssue(
                            "MD-UNCLOSED-DIRECTIVE",
                            "error",
                            f"Unclosed <!-- spoiler: {sp_title} --> directive starting at line {idx + 1}.",
                        )
                    )
                idx += 1
                continue
            children, next_idx = _parse_lines_to_blocks(
                lines, idx + 1, end, parse_issues=parse_issues, closing_kind="spoiler"
            )
            blocks.append(SpoilerBlock(title=sp_title, children=children))
            idx = next_idx
            continue

        if center_start_re.match(line):
            if not _has_matching_closing_directive(lines, idx + 1, end, center_start_re, center_end_re):
                if parse_issues is not None:
                    parse_issues.append(
                        PolicyIssue(
                            "MD-UNCLOSED-DIRECTIVE",
                            "error",
                            f"Unclosed <!-- center --> directive starting at line {idx + 1}.",
                        )
                    )
                idx += 1
                continue
            children, next_idx = _parse_lines_to_blocks(
                lines, idx + 1, end, parse_issues=parse_issues, closing_kind="center"
            )
            blocks.append(CenterBlock(children=children))
            idx = next_idx
            continue

        m_fence = fence_re.match(line)
        if m_fence:
            lang = m_fence.group(1).strip()
            code_lines: List[str] = []
            open_line = idx + 1
            idx += 1
            while idx < end and not re.match(r"^\s*```\s*$", lines[idx]):
                code_lines.append(lines[idx])
                idx += 1
            if idx < end:
                idx += 1
            elif parse_issues is not None:
                parse_issues.append(
                    PolicyIssue(
                        "MD-UNCLOSED-FENCE",
                        "error",
                        f"Unclosed fenced code block starting at line {open_line}.",
                    )
                )
            blocks.append(CodeBlock(lang=lang, code="\n".join(code_lines)))
            continue

        if hr_re.match(line):
            blocks.append(HrBlock())
            idx += 1
            continue

        m_img = img_only_re.match(line)
        if m_img:
            blocks.append(ImageBlock(alt=m_img.group(1), url=m_img.group(2)))
            idx += 1
            continue

        m_head = heading_re.match(line)
        if m_head:
            blocks.append(HeadingBlock(level=len(m_head.group(1)), text=m_head.group(2).strip()))
            idx += 1
            continue

        m_quote = quote_re.match(line)
        if m_quote:
            quote_lines: List[str] = []
            while idx < end:
                mq = quote_re.match(lines[idx])
                if not mq:
                    break
                quote_lines.append(mq.group(1))
                idx += 1
            q_children, _ = _parse_lines_to_blocks(quote_lines, 0, len(quote_lines), parse_issues=parse_issues)
            blocks.append(QuoteBlock(children=q_children))
            continue

        if "|" in line and idx + 1 < end and _is_table_separator(lines[idx + 1]):
            headers = _split_table_row(line)
            rows: List[List[str]] = []
            idx += 2
            while idx < end and "|" in lines[idx] and lines[idx].strip():
                rows.append(_split_table_row(lines[idx]))
                idx += 1
            blocks.append(TableBlock(headers=headers, rows=rows))
            continue

        if ulist_re.match(line) or olist_re.match(line):
            items: List[ListItem] = []
            while idx < end:
                mu = ulist_re.match(lines[idx])
                if mu:
                    items.append(ListItem(indent=len(mu.group(1)), text=mu.group(2).strip(), ordered=False))
                    idx += 1
                    continue
                mo = olist_re.match(lines[idx])
                if mo:
                    items.append(ListItem(indent=len(mo.group(1)), text=mo.group(2).strip(), ordered=True))
                    idx += 1
                    continue
                break
            blocks.append(ListBlock(items=items))
            continue

        para_lines: List[str] = [stripped]
        idx += 1
        while idx < end:
            nxt = lines[idx]
            nxt_s = nxt.strip()
            if (
                not nxt_s
                or fence_re.match(nxt)
                or hr_re.match(nxt)
                or heading_re.match(nxt)
                or img_only_re.match(nxt)
                or ulist_re.match(nxt)
                or olist_re.match(nxt)
                or quote_re.match(nxt)
                or spoiler_start_re.match(nxt)
                or spoiler_end_re.match(nxt)
                or center_start_re.match(nxt)
                or center_end_re.match(nxt)
            ):
                break
            if "|" in nxt and idx + 1 < end and _is_table_separator(lines[idx + 1]):
                break
            para_lines.append(nxt_s)
            idx += 1
        blocks.append(ParagraphBlock(text="\n".join(para_lines)))

    return blocks, idx


def _render_inline_bbcode(text: str, dialect: str) -> str:
    """Convert inline Markdown to BBCode while protecting code spans first."""
    placeholders: List[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        code_text = match.group(1)
        idx = len(placeholders)
        if dialect == "builtbybit":
            placeholders.append(f"[ICODE]{code_text}[/ICODE]")
        else:
            placeholders.append(f"[FONT=Courier New]{code_text}[/FONT]")
        return f"\x00CODE{idx}\x00"

    # Protect inline backtick spans before any tag replacements.
    working = re.sub(r"`([^`\n]+)`", _stash_code, text)
    # Remove any stray single backtick so BBCode outputs never leak raw backticks.
    working = working.replace("`", "'")

    # Convert inline images first so they are not matched by link regex.
    working = MD_IMAGE_RE.sub(lambda m: f"[IMG]{m.group(2)}[/IMG]", working)

    def _convert_link(match: re.Match[str]) -> str:
        label = _convert_emphasis(match.group(1))
        url = match.group(2)
        return f"[URL='{url}']{label}[/URL]"

    working = MD_LINK_RE.sub(_convert_link, working)
    working = _convert_emphasis(working)

    for idx, replacement in enumerate(placeholders):
        working = working.replace(f"\x00CODE{idx}\x00", replacement)

    return working


def _convert_emphasis(text: str) -> str:
    # Strikethrough first, then bold, then italic.
    out = re.sub(r"~~((?:(?!~~).)+?)~~", r"[S]\1[/S]", text)
    # Allow single literal asterisks (such as 'Omni*') inside **bold** spans.
    out = re.sub(r"\*\*((?:(?!\*\*).)+?)\*\*", r"[B]\1[/B]", out)
    # Require boundary before opening '*' so product globs like 'Omni*' stay literal.
    out = re.sub(r"(?<![A-Za-z0-9\*])\*([^\s\*\n][^\*\n]*?[^\s\*\n]|[^\s\*\n])\*(?![A-Za-z0-9\*])", r"[I]\1[/I]", out)
    return out


def _render_list_bbcode(items: List[ListItem], dialect: str) -> str:
    if not items:
        return ""
    lines: List[str] = []
    stack: List[Tuple[int, bool]] = []

    def _open_tag(ordered: bool) -> str:
        return "[LIST=1]" if ordered else "[LIST]"

    for item in items:
        rendered = _render_inline_bbcode(item.text, dialect)
        if not stack:
            lines.append(_open_tag(item.ordered))
            stack.append((item.indent, item.ordered))
        elif item.indent > stack[-1][0]:
            lines.append(_open_tag(item.ordered))
            stack.append((item.indent, item.ordered))
        else:
            while len(stack) > 1 and item.indent < stack[-1][0]:
                lines.append("[/LIST]")
                stack.pop()
            if item.ordered != stack[-1][1]:
                lines.append("[/LIST]")
                stack.pop()
                lines.append(_open_tag(item.ordered))
                stack.append((item.indent, item.ordered))
        lines.append(f"[*]{rendered}")

    while stack:
        lines.append("[/LIST]")
        stack.pop()
    return "\n".join(lines)


def _render_table_bbcode(block: TableBlock, dialect: str) -> str:
    if dialect == "builtbybit":
        out = ["[TABLE]", "[TR]"]
        for header in block.headers:
            out.append(f"[TH]{_render_inline_bbcode(header, dialect)}[/TH]")
        out.append("[/TR]")
        for row in block.rows:
            out.append("[TR]")
            for cell in row:
                out.append(f"[TD]{_render_inline_bbcode(cell, dialect)}[/TD]")
            out.append("[/TR]")
        out.append("[/TABLE]")
        return "\n".join(out)

    # SpigotMC XenForo does not support [TABLE]; convert cleanly to [LIST].
    lines = ["[LIST]"]
    for row in block.rows:
        pairs = []
        for idx, cell in enumerate(row):
            h = block.headers[idx] if idx < len(block.headers) else f"Col {idx + 1}"
            pairs.append(f"[B]{_render_inline_bbcode(h, dialect)}:[/B] {_render_inline_bbcode(cell, dialect)}")
        lines.append("[*]" + " | ".join(pairs))
    lines.append("[/LIST]")
    return "\n".join(lines)


def _group_technical_spoilers(blocks: List[Any]) -> List[Any]:
    """Wrap H3 subsections under Technical Reference & FAQ into SpoilerBlock nodes."""
    grouped: List[Any] = []
    in_tech_section = False
    idx = 0
    while idx < len(blocks):
        blk = blocks[idx]
        if isinstance(blk, HeadingBlock) and blk.level == 2:
            in_tech_section = ("technical reference" in blk.text.lower() or "faq" in blk.text.lower())
            grouped.append(blk)
            idx += 1
            continue
        if isinstance(blk, HrBlock):
            in_tech_section = False
            grouped.append(blk)
            idx += 1
            continue
        if in_tech_section and isinstance(blk, HeadingBlock) and blk.level == 3:
            sp_title = blk.text
            children: List[Any] = []
            idx += 1
            while idx < len(blocks):
                nxt = blocks[idx]
                if isinstance(nxt, HrBlock):
                    break
                if isinstance(nxt, HeadingBlock) and nxt.level <= 3:
                    break
                children.append(nxt)
                idx += 1
            grouped.append(SpoilerBlock(title=sp_title, children=children))
            continue
        grouped.append(blk)
        idx += 1
    return grouped


def _resolve_proxy_safe_media_url(
    url: str,
    bundle: ReleaseBundle,
    showcase_dir: Path,
    notes: Optional[List[str]] = None,
) -> str:
    """Swap oversized local .gif assets to a verified <= 1.85 MB .webp counterpart for BuiltByBit."""
    parsed = urllib.parse.urlparse(url)
    fname = Path(parsed.path).name
    if not fname:
        return url

    overrides = bundle.metadata.get("bbb_media_overrides")
    if isinstance(overrides, dict) and fname in overrides:
        replacement = str(overrides[fname]).strip()
        if replacement:
            if re.match(r"^https?://", replacement, re.IGNORECASE):
                return replacement
            new_path = parsed.path[: -len(fname)] + replacement
            new_url = urllib.parse.urlunparse(parsed._replace(path=new_path))
            if notes is not None:
                notes.append(f"Applied bbb_media_overrides: {fname} -> {replacement}")
            return new_url

    if not fname.lower().endswith(".gif"):
        return url

    local_gif: Optional[Path] = None
    if showcase_dir.is_dir() and (showcase_dir / fname).is_file():
        local_gif = showcase_dir / fname
    elif (bundle.bundle_dir / fname).is_file():
        local_gif = bundle.bundle_dir / fname

    if local_gif is None or local_gif.stat().st_size <= PROXY_SAFE_MAX_BYTES:
        return url

    stem_lower = fname[:-4]
    prefix = stem_lower[:-len("_showcase")] if stem_lower.endswith("_showcase") else stem_lower
    search_dirs = [d for d in (showcase_dir, bundle.bundle_dir) if d.is_dir()]
    candidates: List[Path] = []
    for sdir in search_dirs:
        for exact_name in (f"{prefix}_live_60.webp", f"{stem_lower}.webp", f"{prefix}.webp"):
            cand = sdir / exact_name
            if cand.is_file() and cand not in candidates:
                candidates.append(cand)
        for glob_cand in sorted(sdir.glob(f"{prefix}_live*_60.webp")):
            if glob_cand.is_file() and glob_cand not in candidates:
                candidates.append(glob_cand)

    for cand in candidates:
        if cand.stat().st_size <= PROXY_SAFE_MAX_BYTES:
            new_path = parsed.path[: -len(fname)] + cand.name
            new_url = urllib.parse.urlunparse(parsed._replace(path=new_path))
            if notes is not None:
                notes.append(
                    f"Swapped oversized BuiltByBit GIF {fname} ({local_gif.stat().st_size} B) -> {cand.name} ({cand.stat().st_size} B)."
                )
            return new_url

    return url


def _render_blocks_bbcode(
    blocks: List[Any],
    dialect: str,
    bundle: ReleaseBundle,
    *,
    center_hero: bool = True,
    append_sample_yaml: bool = True,
    append_tos_spoiler: bool = True,
    showcase_dir: Path = DEFAULT_SHOWCASE_DIR,
    notes: Optional[List[str]] = None,
) -> str:
    rendered_parts: List[str] = []
    first_hr_seen = not center_hero
    hero_buffer: List[str] = []

    def _media_url(url: str) -> str:
        if dialect == "builtbybit":
            return _resolve_proxy_safe_media_url(url, bundle, showcase_dir, notes)
        return url

    def _flush_hero() -> None:
        if hero_buffer:
            rendered_parts.append("[CENTER]\n" + "\n\n".join(hero_buffer) + "\n[/CENTER]")
            hero_buffer.clear()

    def _render_single(blk: Any) -> str:
        if isinstance(blk, HeadingBlock):
            size = {1: 6, 2: 5, 3: 4}.get(blk.level, 4)
            return f"[SIZE={size}][B]{_render_inline_bbcode(blk.text, dialect)}[/B][/SIZE]"
        if isinstance(blk, CodeBlock):
            if dialect == "builtbybit" and blk.lang:
                return f"[CODE={blk.lang}]\n{blk.code}\n[/CODE]"
            return f"[CODE]\n{blk.code}\n[/CODE]"
        if isinstance(blk, HrBlock):
            return "[HR][/HR]" if dialect == "builtbybit" else ""
        if isinstance(blk, ImageBlock):
            return f"[CENTER][IMG]{_media_url(blk.url)}[/IMG][/CENTER]"
        if isinstance(blk, ListBlock):
            return _render_list_bbcode(blk.items, dialect)
        if isinstance(blk, QuoteBlock):
            inner = "\n\n".join(p for p in (_render_single(c) for c in blk.children) if p)
            return f"[QUOTE]\n{inner}\n[/QUOTE]"
        if isinstance(blk, TableBlock):
            return _render_table_bbcode(blk, dialect)
        if isinstance(blk, SpoilerBlock):
            inner = "\n\n".join(p for p in (_render_single(c) for c in blk.children) if p)
            safe_title = blk.title.replace('"', "'")
            return f'[SPOILER="{safe_title}"]\n{inner}\n[/SPOILER]'
        if isinstance(blk, CenterBlock):
            inner = "\n\n".join(p for p in (_render_single(c) for c in blk.children) if p)
            return f"[CENTER]\n{inner}\n[/CENTER]"
        if isinstance(blk, ParagraphBlock):
            return "\n".join(_render_inline_bbcode(line, dialect) for line in blk.text.splitlines())
        return ""

    for blk in blocks:
        if not first_hr_seen and isinstance(blk, HrBlock):
            _flush_hero()
            first_hr_seen = True
            if dialect == "builtbybit":
                rendered_parts.append("[HR][/HR]")
            continue
        if not first_hr_seen:
            if isinstance(blk, ImageBlock):
                hero_buffer.append(f"[IMG]{_media_url(blk.url)}[/IMG]")
            elif isinstance(blk, HeadingBlock):
                hero_buffer.append(f"[SIZE=6][B]{_render_inline_bbcode(blk.text, dialect)}[/B][/SIZE]")
            else:
                hero_buffer.append(_render_single(blk))
            continue

        piece = _render_single(blk)
        if piece:
            rendered_parts.append(piece)

    _flush_hero()

    def _has_code_block(node_list: Sequence[Any]) -> bool:
        for node in node_list:
            if isinstance(node, CodeBlock):
                return True
            if isinstance(node, (SpoilerBlock, CenterBlock, QuoteBlock)) and _has_code_block(node.children):
                return True
        return False

    # Append a concise YAML quickstart code block inside a spoiler if source has no fenced code block.
    has_code = _has_code_block(blocks)
    if append_sample_yaml and not has_code:
        custom_yaml = bundle.metadata.get("sample_yaml")
        if isinstance(custom_yaml, str) and custom_yaml.strip():
            yaml_sample = custom_yaml.strip()
        elif _is_server_setup(bundle):
            yaml_sample = "\n".join(
                [
                    "# plugins/OmniPlatform/config.yml (Bundled Server Setup Config)",
                    "ui:",
                    "  mode: AUTO # AUTO | DIALOG (1.21.6+) | CHEST",
                    f"language: {bundle.languages[0] if bundle.languages else 'en'}",
                    "economy:",
                    "  provider: VAULT",
                ]
            )
        else:
            safe_folder = re.sub(r"[^A-Za-z0-9_-]+", "", bundle.name) or "OmniPlugin"
            yaml_sample = "\n".join(
                [
                    f"# plugins/{safe_folder}/config.yml",
                    "ui:",
                    "  mode: AUTO # AUTO | DIALOG (1.21.6+) | CHEST",
                    f"language: {bundle.languages[0] if bundle.languages else 'en'}",
                ]
            )
        code_tag = "[CODE=yaml]" if dialect == "builtbybit" else "[CODE]"
        rendered_parts.append(
            f'[SPOILER="Sample YAML Configuration (Zero Hardcoding)"]\n{code_tag}\n{yaml_sample}\n[/CODE]\n[/SPOILER]'
        )

    joined_so_far = "\n\n".join(rendered_parts)
    has_tos = bool(
        re.search(
            r'\[SPOILER=["\']?[^\]"\']*(?:terms of service|refund|tos)[^\]"\']*["\']?\]',
            joined_so_far,
            re.IGNORECASE,
        )
    )
    has_disclosure = "5.2.1" in joined_so_far.lower() or "drm-free" in joined_so_far.lower()
    if (
        dialect == "builtbybit"
        and append_tos_spoiler
        and center_hero
        and has_disclosure
        and not has_tos
        and bool(bundle.metadata.get("include_default_tos", True))
    ):
        support_link = bundle.support_url or "https://discord.gg/Pk2ahrtgAG"
        tos_block = "\n".join(
            [
                '[SPOILER="Terms of Service & Refund Policy"]',
                "[LIST]",
                "[*][B]100% DRM-Free License:[/B] Ships unobfuscated with zero license keys and zero external phone-home checks.",
                f"[*][B]Technical-Issue-First Support:[/B] For setup questions or bug reports on supported Paper, Purpur, or Folia builds, open a ticket in [URL='{support_link}']Support Discord[/URL] with your server log.",
                "[*][B]Fair Refund Policy:[/B] Digital downloads are normally final once downloaded, but if a verified critical defect prevents core functionality on a supported server build and cannot be resolved promptly, a fair resolution or refund will be provided.",
                "[*][B]Usage Rights:[/B] Deploy across servers you own or administrate. Do not resell, leak, or redistribute compiled JARs or setup archives.",
                "[/LIST]",
                "[/SPOILER]",
            ]
        )
        rendered_parts.append(tos_block)

    return "\n\n".join(rendered_parts).strip() + "\n"


def _strip_bbcode_code_blocks(bbcode_text: str) -> str:
    without_code = re.sub(r"\[CODE(?:=[^\]]+)?\].*?\[/CODE\]", "", bbcode_text, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"\[ICODE\].*?\[/ICODE\]", "", without_code, flags=re.DOTALL | re.IGNORECASE)


def _validate_bbcode_balance(bbcode_text: str, prefix: str) -> List[PolicyIssue]:
    issues: List[PolicyIssue] = []

    # Check [CODE] and [ICODE] balance before stripping their bodies.
    code_stack: List[str] = []
    for match in re.finditer(r"\[(\/?)(CODE|ICODE)(?:=[^\]]*)?\]", bbcode_text, flags=re.IGNORECASE):
        is_close = bool(match.group(1))
        tag = match.group(2).upper()
        if not is_close:
            code_stack.append(tag)
        else:
            if not code_stack or code_stack[-1] != tag:
                issues.append(
                    PolicyIssue(
                        f"{prefix}-UNBALANCED-TAG",
                        "error",
                        f"Unexpected closing [/{tag}] tag in BBCode.",
                    )
                )
            else:
                code_stack.pop()
    for unclosed in code_stack:
        issues.append(
            PolicyIssue(
                f"{prefix}-UNBALANCED-TAG",
                "error",
                f"Unclosed [{unclosed}] tag in BBCode.",
            )
        )

    stripped = _strip_bbcode_code_blocks(bbcode_text)
    tag_stack: List[str] = []
    for match in re.finditer(r"\[(\/?)([A-Za-z]+)(?:=[^\]]*)?\]", stripped):
        is_close = bool(match.group(1))
        tag = match.group(2).upper()
        if tag not in BBCODE_PAIRED_TAGS:
            continue
        if not is_close:
            tag_stack.append(tag)
        else:
            if not tag_stack:
                issues.append(
                    PolicyIssue(
                        f"{prefix}-UNBALANCED-TAG",
                        "error",
                        f"Closing [/{tag}] tag has no matching opening tag.",
                    )
                )
            elif tag_stack[-1] != tag:
                issues.append(
                    PolicyIssue(
                        f"{prefix}-UNBALANCED-TAG",
                        "error",
                        f"Mismatched BBCode tag: expected [/{tag_stack[-1]}] but found [/{tag}].",
                    )
                )
                if tag in tag_stack:
                    while tag_stack and tag_stack[-1] != tag:
                        tag_stack.pop()
                    if tag_stack:
                        tag_stack.pop()
            else:
                tag_stack.pop()

    for unclosed in tag_stack:
        issues.append(
            PolicyIssue(
                f"{prefix}-UNBALANCED-TAG",
                "error",
                f"Unclosed [{unclosed}] tag in BBCode.",
            )
        )

    return issues


def validate_builtbybit(
    bundle: ReleaseBundle,
    bbcode_text: str,
    *,
    parse_issues: Optional[Sequence[PolicyIssue]] = None,
) -> List[PolicyIssue]:
    issues: List[PolicyIssue] = list(parse_issues) if parse_issues else []

    if not (3 <= len(bundle.title) <= 40):
        issues.append(
            PolicyIssue(
                "BBB-TITLE-LEN",
                "error",
                f"Title length {len(bundle.title)} outside BuiltByBit 3..40 char limit: '{bundle.title}'.",
            )
        )
    if not (10 <= len(bundle.tag_line) <= 100):
        issues.append(
            PolicyIssue(
                "BBB-TAGLINE-LEN",
                "error",
                f"Tagline length {len(bundle.tag_line)} outside BuiltByBit 10..100 char limit.",
            )
        )
    if "`" in _strip_bbcode_code_blocks(bbcode_text):
        issues.append(
            PolicyIssue(
                "BBB-RAW-BACKTICK",
                "error",
                "Compiled BuiltByBit BBCode still contains raw Markdown backticks.",
            )
        )
    non_code = _strip_bbcode_code_blocks(bbcode_text)
    if "](http" in non_code or "**" in non_code or "~~" in non_code:
        issues.append(
            PolicyIssue(
                "BBB-RAW-MARKDOWN",
                "error",
                "Compiled BuiltByBit BBCode contains unconverted Markdown syntax (links, bold, or strikethrough).",
            )
        )
    if re.search(r"^\s*>\s+\S", non_code, re.MULTILINE):
        issues.append(
            PolicyIssue(
                "BBB-RAW-MARKDOWN",
                "error",
                "Compiled BuiltByBit BBCode contains unconverted Markdown blockquote syntax.",
            )
        )
    issues.extend(_validate_bbcode_balance(bbcode_text, "BBB"))

    if COUPON_PATTERN_RE.search(bbcode_text):
        issues.append(
            PolicyIssue(
                "BBB-COUPON-FORBIDDEN",
                "error",
                "BuiltByBit listing body must not contain embedded coupon or promo codes.",
            )
        )

    lowered = bbcode_text.lower()
    has_drm_disclosure = ("license keys" in lowered or "drm-free" in lowered or "drm:" in lowered)
    has_dep_disclosure = ("dependencies" in lowered and ("mandatory" in lowered or "required server software" in lowered))
    if not (has_drm_disclosure and has_dep_disclosure):
        issues.append(
            PolicyIssue(
                "BBB-POLICY-521",
                "error",
                "Missing BuiltByBit 5.2.1 / 5.2.2 Dependencies and Licensing/DRM disclosure section.",
            )
        )

    for viol in omni_lint.lint_text(bbcode_text, "builtbybit.bbcode"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"line {viol.line}: {viol.message}"))

    return issues


def validate_spigotmc(
    bbcode_text: str,
    *,
    parse_issues: Optional[Sequence[PolicyIssue]] = None,
) -> List[PolicyIssue]:
    issues: List[PolicyIssue] = list(parse_issues) if parse_issues else []
    if "`" in _strip_bbcode_code_blocks(bbcode_text):
        issues.append(PolicyIssue("SPIGOT-RAW-BACKTICK", "error", "SpigotMC BBCode contains raw backticks."))
    non_code = _strip_bbcode_code_blocks(bbcode_text)
    if "](http" in non_code or "**" in non_code or "~~" in non_code:
        issues.append(
            PolicyIssue(
                "SPIGOT-RAW-MARKDOWN",
                "error",
                "Compiled SpigotMC BBCode contains unconverted Markdown syntax (links, bold, or strikethrough).",
            )
        )
    if re.search(r"^\s*>\s+\S", non_code, re.MULTILINE):
        issues.append(
            PolicyIssue(
                "SPIGOT-RAW-MARKDOWN",
                "error",
                "Compiled SpigotMC BBCode contains unconverted Markdown blockquote syntax.",
            )
        )
    if "[ICODE]" in bbcode_text:
        issues.append(PolicyIssue("SPIGOT-UNSAFE-TAG", "error", "SpigotMC BBCode must not use [ICODE]."))
    if "[TABLE]" in bbcode_text:
        issues.append(PolicyIssue("SPIGOT-UNSAFE-TAG", "error", "SpigotMC BBCode must not use [TABLE]."))
    if "[HR]" in bbcode_text:
        issues.append(PolicyIssue("SPIGOT-UNSAFE-TAG", "error", "SpigotMC BBCode must not use [HR]."))
    if "builtbybit.com" in bbcode_text.lower() or re.search(r"builtbybit\s+5\.2\.", bbcode_text, re.IGNORECASE):
        issues.append(
            PolicyIssue(
                "SPIGOT-CROSS-MARKETPLACE",
                "error",
                "SpigotMC BBCode must not contain BuiltByBit links or BuiltByBit 5.2.x policy references.",
            )
        )
    issues.extend(_validate_bbcode_balance(bbcode_text, "SPIGOT"))
    for viol in omni_lint.lint_text(bbcode_text, "spigotmc.bbcode"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"line {viol.line}: {viol.message}"))
    return issues


def _extract_external_page_links(md_text: str) -> List[str]:
    """Return unique external anchor URLs, excluding embedded ![alt](url) images."""
    without_images = MD_IMAGE_RE.sub("", md_text)
    urls: List[str] = []
    for match in MD_LINK_RE.finditer(without_images):
        url = match.group(2).strip().rstrip(".,;")
        if url not in urls:
            urls.append(url)
    # Catch bare URLs not already inside Markdown links.
    without_md_links = MD_LINK_RE.sub("", without_images)
    for match in BARE_URL_RE.finditer(without_md_links):
        url = match.group(0).strip().rstrip(".,;")
        if url not in urls:
            urls.append(url)
    return urls


def validate_hangar_policy(
    md_text: str,
    *,
    slug: str,
    version: str,
    short_description: str = "",
    price: float = 0.0,
    artifact_size_bytes: Optional[int] = None,
    total_artifacts_bytes: Optional[int] = None,
    changelog: Optional[str] = None,
    file_label: str = "hangar.md",
) -> List[PolicyIssue]:
    """Validate Paper Hangar non-paywall, shortener, affiliate, link count, slug, changelog, and size rules."""
    issues: List[PolicyIssue] = []

    if price > 0.0:
        issues.append(
            PolicyIssue(
                "HANGAR-PAYWALL-PRICE",
                "error",
                f"Hangar forbids paid plugins; bundle metadata sets price={price:.2f} > 0.00.",
            )
        )

    if len(slug) > HANGAR_MAX_SLUG_LEN or not HANGAR_SLUG_RE.match(slug):
        issues.append(
            PolicyIssue(
                "HANGAR-SLUG-LIMIT",
                "error",
                f"Hangar slug '{slug}' (len={len(slug)}) must be 3..{HANGAR_MAX_SLUG_LEN} chars matching [A-Za-z0-9-_].",
            )
        )

    if len(version) > HANGAR_MAX_VERSION_LEN or not HANGAR_VERSION_RE.match(version):
        issues.append(
            PolicyIssue(
                "HANGAR-VERSION-LIMIT",
                "error",
                f"Hangar version '{version}' (len={len(version)}) exceeds {HANGAR_MAX_VERSION_LEN} chars or invalid format.",
            )
        )

    if short_description and len(short_description) > HANGAR_MAX_SHORT_DESC_LEN:
        issues.append(
            PolicyIssue(
                "HANGAR-SHORT-DESC-LEN",
                "error",
                f"Hangar short description length {len(short_description)} exceeds {HANGAR_MAX_SHORT_DESC_LEN} chars.",
            )
        )

    if artifact_size_bytes is not None and artifact_size_bytes > HANGAR_MAX_FILE_BYTES:
        issues.append(
            PolicyIssue(
                "HANGAR-FILE-SIZE",
                "error",
                f"Artifact size {artifact_size_bytes} bytes exceeds Hangar 10 MB limit ({HANGAR_MAX_FILE_BYTES} bytes).",
            )
        )

    if total_artifacts_bytes is not None and total_artifacts_bytes > HANGAR_MAX_TOTAL_BYTES:
        issues.append(
            PolicyIssue(
                "HANGAR-TOTAL-SIZE",
                "error",
                f"Combined artifacts size {total_artifacts_bytes} bytes exceeds Hangar 15 MB limit ({HANGAR_MAX_TOTAL_BYTES} bytes).",
            )
        )

    if changelog is not None and not changelog.strip():
        issues.append(
            PolicyIssue(
                "HANGAR-EMPTY-CHANGELOG",
                "error",
                "Hangar release requires a non-empty changelog/version description.",
            )
        )

    combined_text = md_text if not changelog else f"{md_text}\n{changelog}"
    normalized_text = _deobfuscate_domains(combined_text)

    m_shortener = URL_SHORTENER_RE.search(normalized_text)
    if m_shortener:
        issues.append(
            PolicyIssue(
                "HANGAR-URL-SHORTENER",
                "error",
                f"URL shortener or ad-wall link forbidden on Hangar: {m_shortener.group(0)}",
            )
        )

    m_affiliate = AFFILIATE_PARAM_RE.search(normalized_text)
    if m_affiliate:
        issues.append(
            PolicyIssue(
                "HANGAR-AFFILIATE-LINK",
                "error",
                f"Affiliate or referral query parameter forbidden on Hangar: {m_affiliate.group(0)}",
            )
        )

    m_forb_url = FORBIDDEN_HANGAR_DOMAIN_RE.search(normalized_text)
    if m_forb_url:
        issues.append(
            PolicyIssue(
                "HANGAR-FORBIDDEN-LINK",
                "error",
                f"Forbidden commercial, paywall, or obfuscated storefront URL in Hangar Markdown: {m_forb_url.group(0)}",
            )
        )

    m_upsell = PAID_UPSELL_PATTERN_RE.search(combined_text)
    if m_upsell:
        issues.append(
            PolicyIssue(
                "HANGAR-PAID-UPSELL",
                "error",
                f"Paid upsell or paywall language forbidden by Hangar guidelines: '{m_upsell.group(0)}'",
            )
        )

    m_coupon = COUPON_PATTERN_RE.search(combined_text)
    if m_coupon:
        issues.append(
            PolicyIssue(
                "HANGAR-COUPON",
                "error",
                f"Coupon or promo discount language forbidden on Hangar: '{m_coupon.group(0)}'",
            )
        )

    m_price = PRICE_MENTION_RE.search(combined_text)
    if m_price:
        issues.append(
            PolicyIssue(
                "HANGAR-PRICE-CALLOUT",
                "error",
                f"Commercial price callout '{m_price.group(0)}' is forbidden in Hangar descriptions.",
            )
        )

    external_links = _extract_external_page_links(md_text)
    if len(external_links) > HANGAR_MAX_EXTERNAL_LINKS:
        issues.append(
            PolicyIssue(
                "HANGAR-MAX-LINKS",
                "error",
                f"Hangar description contains {len(external_links)} external links (max {HANGAR_MAX_EXTERNAL_LINKS}): "
                + ", ".join(external_links[:6]),
            )
        )

    for viol in omni_lint.lint_text(md_text, file_label):
        issues.append(PolicyIssue(viol.rule_id, "error", f"line {viol.line}: {viol.message}"))

    return issues


BBB_LINK_RE = re.compile(
    r"(?:https?://)?\b(?:[A-Za-z0-9-]+\.)*builtbybit\.com(?:/[^\s\)\]\'\"<>]*)?",
    re.IGNORECASE,
)
OBFUSCATED_BBB_DOMAIN_RE = re.compile(
    r"builtbybit(?:"
    r"\s*(?:\[\s*(?:\.|dot)\s*\]|\(\s*(?:\.|dot)\s*\)|\{\s*(?:\.|dot)\s*\})\s*"
    r"|\s+\.\s*|\.\s+|\s+dot\s+"
    r")com",
    re.IGNORECASE,
)
OBFUSCATED_BBB_SUBDOMAIN_RE = re.compile(
    r"(?<=[A-Za-z0-9-])(?:"
    r"\s*(?:\[\s*(?:\.|dot)\s*\]|\(\s*(?:\.|dot)\s*\)|\{\s*(?:\.|dot)\s*\})\s*"
    r"|\s+\.\s*|\.\s+|\s+dot\s+"
    r")(?=builtbybit\.com\b)",
    re.IGNORECASE,
)
MD_LINK_OBF_RE = re.compile(
    r"(?<!!)\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\(([^()\n]+(?:\([^()\n]*\)[^()\n]*)*)\)"
)


def _sanitize_cross_marketplace_markdown(md_text: str, target_label: str, notes: List[str]) -> str:
    """Strip BuiltByBit-only policy references, ecosystem store blocks, and BuiltByBit URLs."""
    cleaned_lines: List[str] = []
    skip_section = False
    for line in md_text.splitlines():
        h_match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if h_match:
            level = len(h_match.group(1))
            heading_text = h_match.group(2).strip()
            if level == 2 and "complete omnismp ecosystem" in heading_text.lower():
                skip_section = True
                notes.append(f"Stripped 'Complete OmniSMP Ecosystem' commercial cross-sell section for {target_label}.")
                continue
            if skip_section and level <= 2:
                skip_section = False
            if re.search(r"builtbybit\s+5\.2\.", heading_text, re.IGNORECASE):
                line = re.sub(
                    r"\s*\(?\s*BuiltByBit\s+5\.2(?:\.\d+)?(?:\s*/\s*5\.2(?:\.\d+)?)?\s*\)?",
                    "",
                    line,
                    flags=re.IGNORECASE,
                ).rstrip()
                if line.rstrip().lower() == "## dependencies & licensing disclosure":
                    line = "## Dependencies & Licensing"
                notes.append(f"Normalized BuiltByBit 5.2.1/5.2.2 heading for {target_label}.")
        if skip_section:
            continue

        # Strip BuiltByBit store buttons from pipe-separated action bars.
        if "|" in line and BBB_LINK_RE.search(_deobfuscate_domains(line)):
            segments = [seg.strip() for seg in line.split("|")]
            kept = [seg for seg in segments if seg and not BBB_LINK_RE.search(_deobfuscate_domains(seg))]
            if kept:
                line = "  |  ".join(kept)
                notes.append(f"Stripped BuiltByBit store button from {target_label} header bar.")
            else:
                continue

        # Unlink legitimate Markdown anchors pointing to builtbybit.com (with or without scheme)
        # without leaving dangling brackets, and strip any remaining bare builtbybit.com URLs.
        deobf_line = _deobfuscate_domains(line)
        has_bbb_link = bool(BBB_LINK_RE.search(line) or BBB_LINK_RE.search(deobf_line))
        if has_bbb_link and not PAID_UPSELL_PATTERN_RE.search(line) and not COUPON_PATTERN_RE.search(line):
            if OBFUSCATED_BBB_DOMAIN_RE.search(line):
                line = OBFUSCATED_BBB_DOMAIN_RE.sub("builtbybit.com", line)
            if OBFUSCATED_BBB_SUBDOMAIN_RE.search(line):
                line = OBFUSCATED_BBB_SUBDOMAIN_RE.sub(".", line)

            def _unlink_bbb(match: re.Match[str]) -> str:
                label = match.group(1)
                url = _deobfuscate_domains(match.group(2).strip())
                if BBB_LINK_RE.match(url):
                    return label
                return match.group(0)

            new_line = MD_LINK_OBF_RE.sub(_unlink_bbb, line)
            if new_line != line:
                notes.append(f"Unlinked BuiltByBit resource anchor in {target_label} while preserving line text.")
                line = new_line

            if BBB_LINK_RE.search(line):
                stripped_bare = BBB_LINK_RE.sub("", line)
                stripped_bare = re.sub(r"\(\s*\)|\[\s*\]", "", stripped_bare)
                stripped_bare = re.sub(r"[ \t]{2,}", " ", stripped_bare).strip()
                notes.append(f"Stripped bare BuiltByBit URL in {target_label}.")
                if not stripped_bare or stripped_bare in ("-", "*", "|"):
                    continue
                line = stripped_bare

        # Remove inline BuiltByBit 5.2.1/5.2.2 parenthetical citations if any remain.
        if re.search(r"builtbybit\s+5\.2\.", line, re.IGNORECASE):
            line = re.sub(
                r"\s*\(?\s*BuiltByBit\s+5\.2(?:\.\d+)?(?:\s*/\s*5\.2(?:\.\d+)?)?\s*\)?",
                "",
                line,
                flags=re.IGNORECASE,
            )

        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    text = re.sub(r"(?:\n\s*---\s*){2,}", "\n\n---\n", text)
    return text.strip() + "\n"


def _compile_hangar_markdown(bundle: ReleaseBundle) -> Tuple[str, List[str]]:
    """Compile Hangar policy-compliant Markdown from single-source listing.md."""
    notes: List[str] = []
    filtered = _apply_conditional_directives(bundle.listing_md, "hangar")
    text = _sanitize_cross_marketplace_markdown(filtered, "Hangar", notes)

    # Enforce Hangar max-3 external links by prioritizing Wiki, Support Discord, and Hub.
    preferred_links: List[str] = []
    for candidate in (bundle.wiki_url, bundle.support_url, bundle.hub_url):
        if candidate and candidate not in preferred_links:
            preferred_links.append(candidate)

    allowed_urls = set(preferred_links[:HANGAR_MAX_EXTERNAL_LINKS])
    downgraded_count = 0

    def _filter_md_link(match: re.Match[str]) -> str:
        nonlocal downgraded_count
        label = match.group(1)
        url = match.group(2).strip().rstrip(".,;")
        # Keep forbidden/shortener/affiliate URLs intact so validate_hangar_policy flags adversarial sources.
        norm_url = _deobfuscate_domains(url)
        if (
            FORBIDDEN_HANGAR_DOMAIN_RE.search(norm_url)
            or URL_SHORTENER_RE.search(norm_url)
            or AFFILIATE_PARAM_RE.search(url)
        ):
            return match.group(0)
        if url in allowed_urls:
            return match.group(0)
        if len(allowed_urls) < HANGAR_MAX_EXTERNAL_LINKS:
            allowed_urls.add(url)
            return match.group(0)
        downgraded_count += 1
        return label

    text = MD_LINK_RE.sub(_filter_md_link, text)
    if downgraded_count > 0:
        notes.append(
            f"Converted {downgraded_count} excess external dependency link(s) to plain text to satisfy Hangar max-3-link cap."
        )

    # Ensure core links footer is present cleanly.
    if bundle.hub_url and bundle.hub_url not in text and len(_extract_external_page_links(text)) < HANGAR_MAX_EXTERNAL_LINKS:
        text = text.rstrip() + f"\n\n**Documentation Hub:** [{bundle.hub_url}]({bundle.hub_url})\n"

    return text.strip() + "\n", notes


def _compile_modrinth_markdown(bundle: ReleaseBundle, notes: Optional[List[str]] = None) -> str:
    local_notes: List[str] = notes if notes is not None else []
    filtered = _apply_conditional_directives(bundle.listing_md, "modrinth")
    sanitized = _sanitize_cross_marketplace_markdown(filtered, "Modrinth", local_notes)

    platforms_label = "%20%7C%20".join(urllib.parse.quote(p) for p in bundle.platforms)
    mc_label = urllib.parse.quote(bundle.supported_versions.replace("-", "--"))
    ver_label = urllib.parse.quote(bundle.version)

    badges = " ".join(
        [
            f"![Version](https://img.shields.io/badge/version-{ver_label}-111111?style=flat-square)",
            f"![Platforms](https://img.shields.io/badge/platforms-{platforms_label}-2563EB?style=flat-square)",
            f"![Minecraft](https://img.shields.io/badge/minecraft-{mc_label}-16A34A?style=flat-square)",
            f"![Java](https://img.shields.io/badge/java-{bundle.java_requirement}%2B-EA580C?style=flat-square)",
            "![DRM](https://img.shields.io/badge/DRM-Free-0F766E?style=flat-square)",
        ]
    )

    tiers = bundle.version_tiers or [
        "1.20.4 - 1.21.4 LTS",
        "1.21.6 - 1.21.11 Modern + Dialogs",
        "26.1 - 26.3 Latest",
    ]
    matrix_rows = [
        "## Version Compatibility Matrix",
        "",
        "| Support Tier | Platforms | Java Runtime | Player UI Mode |",
        "| :--- | :--- | :--- | :--- |",
    ]
    plat_str = ", ".join(bundle.platforms)
    for tier in tiers:
        if "26." in tier:
            java_col = "Java 25+"
            ui_col = "Mojang Native Dialogs + Chest GUI"
        elif "1.21.6" in tier or "Dialog" in tier:
            java_col = "Java 21 LTS"
            ui_col = "Mojang Native Dialogs + Chest GUI"
        else:
            java_col = f"Java {bundle.java_requirement} LTS"
            ui_col = "HexColor Chest GUI (Auto-Fallback)"
        matrix_rows.append(f"| {tier} | {plat_str} | {java_col} | {ui_col} |")
    matrix_block = "\n".join(matrix_rows)

    # Pull leading hero image above the fold right beneath title and badges, placing
    # the compatibility table below the hero divider so visual proof renders first.
    body_lines = sanitized.strip().splitlines()
    hero_img_line = ""
    img_only_re = re.compile(r"^\s*!\[([^\]]*)\]\((" + URL_BALANCED_PAT + r")\)\s*$")
    if body_lines and img_only_re.match(body_lines[0]):
        hero_img_line = body_lines.pop(0).strip()
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
    # Remove duplicate leading H1 if it repeats bundle.name.
    if body_lines and body_lines[0].startswith("# ") and bundle.name.lower() in body_lines[0].lower():
        body_lines.pop(0)
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)

    header_parts = [f"# {bundle.name} v{bundle.version}", "", badges]
    if hero_img_line:
        header_parts.extend(["", hero_img_line])

    rebuilt_body = "\n".join(body_lines).strip()
    hr_split = re.split(r"\n---\n", rebuilt_body, maxsplit=1)
    if len(hr_split) == 2:
        combined_body = f"{hr_split[0].strip()}\n\n---\n\n{matrix_block}\n\n---\n\n{hr_split[1].strip()}"
    else:
        combined_body = f"{rebuilt_body}\n\n---\n\n{matrix_block}"

    return "\n".join(header_parts) + "\n\n" + combined_body.strip() + "\n"


def _compile_github_release_markdown(bundle: ReleaseBundle) -> str:
    changelog_lines = bundle.changelog_md.strip().splitlines()
    # Avoid duplicating the leading version heading and tagline when changelog was synthesized.
    trimmed_changelog: List[str] = []
    skip_head = f"## {bundle.name} v{bundle.version}".lower()
    for line in changelog_lines:
        s = line.strip()
        if not trimmed_changelog and (s.lower() == skip_head or (bundle.tag_line and s == bundle.tag_line) or not s):
            continue
        trimmed_changelog.append(line)

    lines = [
        f"# {bundle.name} v{bundle.version}",
        "",
        bundle.tag_line if bundle.tag_line else f"Release v{bundle.version} of {bundle.name}.",
        "",
        "\n".join(trimmed_changelog).strip(),
        "",
        "## Compatibility",
        "",
        f"- **Minecraft Versions:** {bundle.supported_versions}",
        f"- **Server Software:** {', '.join(bundle.platforms)}",
        f"- **Java Runtime:** Java {bundle.java_requirement}+ (Java 25 for MC 26.1+)",
        f"- **Languages:** {', '.join(bundle.languages)}",
        "",
        "## Artifact Checksums (SHA-256)",
        "",
        "| Artifact | Size (Bytes) | SHA-256 | Verified |",
        "| :--- | ---: | :--- | :--- |",
    ]
    for art in bundle.artifacts:
        status = "PASS" if art.checksum_verified else "UNVERIFIED"
        lines.append(f"| `{art.filename}` | {art.size_bytes} | `{art.sha256}` | {status} |")

    lines.extend(
        [
            "",
            "## Documentation & Support",
            "",
            f"- **Operator Wiki:** {bundle.wiki_url}",
            f"- **Support Discord:** {bundle.support_url}",
        ]
    )
    return "\n".join(lines).strip() + "\n"


def _discord_embed_char_count(embed: Dict[str, Any]) -> int:
    total = len(str(embed.get("title", "")))
    total += len(str(embed.get("description", "")))
    footer = embed.get("footer")
    if isinstance(footer, dict):
        total += len(str(footer.get("text", "")))
    author = embed.get("author")
    if isinstance(author, dict):
        total += len(str(author.get("name", "")))
    for fld in embed.get("fields", []):
        if isinstance(fld, dict):
            total += len(str(fld.get("name", "")))
            total += len(str(fld.get("value", "")))
    return total


def _auto_budget_discord_embed(embed: Dict[str, Any], max_total: int = DISCORD_MAX_TOTAL_CHARS) -> bool:
    """Trim embed text at clean Markdown/word boundaries so total chars fit <= max_total."""
    trimmed = False

    if len(str(embed.get("title", ""))) > DISCORD_MAX_TITLE:
        embed["title"] = _truncate_markdown_safe(str(embed["title"]), DISCORD_MAX_TITLE)
        trimmed = True
    if len(str(embed.get("description", ""))) > DISCORD_MAX_DESC:
        embed["description"] = _truncate_markdown_safe(str(embed["description"]), DISCORD_MAX_DESC)
        trimmed = True
    footer = embed.get("footer")
    if isinstance(footer, dict) and len(str(footer.get("text", ""))) > DISCORD_MAX_FOOTER:
        footer["text"] = _truncate_markdown_safe(str(footer["text"]), DISCORD_MAX_FOOTER)
        trimmed = True

    fields = embed.get("fields", [])
    if isinstance(fields, list):
        if len(fields) > DISCORD_MAX_FIELDS:
            embed["fields"] = fields[:DISCORD_MAX_FIELDS]
            fields = embed["fields"]
            trimmed = True
        for fld in fields:
            if not isinstance(fld, dict):
                continue
            if len(str(fld.get("name", ""))) > DISCORD_MAX_FIELD_NAME:
                fld["name"] = _truncate_markdown_safe(str(fld["name"]), DISCORD_MAX_FIELD_NAME)
                trimmed = True
            if len(str(fld.get("value", ""))) > DISCORD_MAX_FIELD_VALUE:
                fld["value"] = _truncate_markdown_safe(str(fld["value"]), DISCORD_MAX_FIELD_VALUE)
                trimmed = True

    if _discord_embed_char_count(embed) <= max_total:
        return trimmed

    # Trim description first while preserving at least 200 chars of summary.
    excess = _discord_embed_char_count(embed) - max_total
    desc = str(embed.get("description", ""))
    if excess > 0 and len(desc) > 200:
        new_len = max(200, len(desc) - excess)
        embed["description"] = _truncate_markdown_safe(desc, new_len)
        trimmed = True

    # Trim fields from largest to smallest while preserving SHA-256 and Launch Coupon where possible.
    if isinstance(fields, list):
        protected = {"SHA-256", "Launch Coupon (Discord Exclusive)"}
        for pass_protected in (False, True):
            while _discord_embed_char_count(embed) > max_total:
                excess = _discord_embed_char_count(embed) - max_total
                candidates = [
                    fld
                    for fld in fields
                    if isinstance(fld, dict)
                    and ((fld.get("name") in protected) == pass_protected)
                    and len(str(fld.get("value", ""))) > 64
                ]
                if not candidates:
                    break
                largest = max(candidates, key=lambda f: len(str(f.get("value", ""))))
                cur_val = str(largest.get("value", ""))
                target_len = max(64, len(cur_val) - excess)
                if target_len >= len(cur_val):
                    break
                largest["value"] = _truncate_markdown_safe(cur_val, target_len)
                trimmed = True

    # Final fallback: trim footer/description further or drop trailing non-protected fields.
    while _discord_embed_char_count(embed) > max_total:
        excess = _discord_embed_char_count(embed) - max_total
        desc = str(embed.get("description", ""))
        if len(desc) > 64:
            embed["description"] = _truncate_markdown_safe(desc, max(64, len(desc) - excess))
            trimmed = True
            continue
        if isinstance(footer, dict) and len(str(footer.get("text", ""))) > 32:
            ft = str(footer["text"])
            footer["text"] = _truncate_markdown_safe(ft, max(32, len(ft) - excess))
            trimmed = True
            continue
        if isinstance(fields, list) and len(fields) > 1:
            fields.pop()
            trimmed = True
            continue
        break

    return trimmed


def _dedupe_policy_issues(issues: Sequence[PolicyIssue]) -> List[PolicyIssue]:
    seen: set[Tuple[str, str, str]] = set()
    out: List[PolicyIssue] = []
    for item in issues:
        key = (item.code, item.severity, item.message)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _compile_discord_embed(
    bundle: ReleaseBundle,
    *,
    run_lint: bool = True,
) -> Tuple[Dict[str, Any], List[PolicyIssue]]:
    issues: List[PolicyIssue] = []
    title = _truncate_markdown_safe(f"{bundle.name} v{bundle.version} Released", DISCORD_MAX_TITLE)
    description = _truncate_markdown_safe(
        bundle.tag_line or f"New release v{bundle.version} for {', '.join(bundle.platforms)}.",
        DISCORD_MAX_DESC,
    )

    highlights: List[str] = []
    for raw_line in bundle.changelog_md.splitlines():
        s = raw_line.strip()
        if s.startswith("- ") and len(highlights) < 4:
            highlights.append(_truncate_markdown_safe(s, 220))
    if not highlights:
        highlights = [
            f"- Supports {', '.join(bundle.platforms)} ({bundle.supported_versions})",
            "- Zero-hardcode YAML with Dual UI (Chest GUI + Native Dialogs)",
        ]

    links: List[str] = []
    if bundle.wiki_url:
        links.append(f"[Wiki]({bundle.wiki_url})")
    if bundle.bbb_url:
        links.append(f"[BuiltByBit]({bundle.bbb_url})")
    if bundle.support_url:
        links.append(f"[Discord]({bundle.support_url})")

    sha_value = (
        f"`{bundle.primary_artifact.filename}`\n`{bundle.primary_artifact.sha256}`"
        if bundle.primary_artifact
        else "No artifact"
    )

    fields: List[Dict[str, Any]] = [
        {"name": "Highlights", "value": _truncate_markdown_safe("\n".join(highlights), DISCORD_MAX_FIELD_VALUE), "inline": False},
        {
            "name": "Compatibility",
            "value": _truncate_markdown_safe(
                f"{', '.join(bundle.platforms)} ({bundle.supported_versions}) | Java {bundle.java_requirement}+",
                DISCORD_MAX_FIELD_VALUE,
            ),
            "inline": True,
        },
        {
            "name": "Price",
            "value": "Free ($0.00)" if bundle.price <= 0.0 else f"${bundle.price:.2f} {bundle.currency}",
            "inline": True,
        },
        {
            "name": "Links",
            "value": _truncate_markdown_safe(" | ".join(links) if links else bundle.hub_url, DISCORD_MAX_FIELD_VALUE),
            "inline": False,
        },
        {"name": "SHA-256", "value": _truncate_markdown_safe(sha_value, DISCORD_MAX_FIELD_VALUE), "inline": False},
    ]

    embed: Dict[str, Any] = {
        "title": title,
        "url": bundle.wiki_url or bundle.bbb_url or bundle.hub_url,
        "description": description,
        "color": DISCORD_EMBED_COLOR,
        "fields": fields[:DISCORD_MAX_FIELDS],
        "footer": {"text": _truncate_markdown_safe("OmniFactory Release Pipeline | SHA-256 Verified", DISCORD_MAX_FOOTER)},
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    _auto_budget_discord_embed(embed, DISCORD_MAX_TOTAL_CHARS)

    payload: Dict[str, Any] = {
        "username": "OmniSMP Releases",
        "embeds": [embed],
    }

    total_chars = sum(_discord_embed_char_count(e) for e in payload["embeds"])
    if total_chars > DISCORD_MAX_TOTAL_CHARS:
        issues.append(
            PolicyIssue(
                "DISCORD-CHAR-LIMIT",
                "error",
                f"Discord embed total characters {total_chars} exceeds {DISCORD_MAX_TOTAL_CHARS}.",
            )
        )
    if len(embed["fields"]) > DISCORD_MAX_FIELDS:
        issues.append(
            PolicyIssue(
                "DISCORD-FIELD-LIMIT",
                "error",
                f"Discord embed field count {len(embed['fields'])} exceeds {DISCORD_MAX_FIELDS}.",
            )
        )

    if run_lint:
        serialized = json.dumps(payload, indent=2, ensure_ascii=True)
        for viol in omni_lint.lint_text(serialized, "discord_embed.json"):
            issues.append(PolicyIssue(viol.rule_id, "error", f"line {viol.line}: {viol.message}"))

    return payload, _dedupe_policy_issues(issues)


def compile_bundle(bundle: ReleaseBundle, *, showcase_dir: Optional[Path] = None) -> CompiledBundle:
    resolved_showcase = showcase_dir.resolve() if showcase_dir else DEFAULT_SHOWCASE_DIR
    all_notes: List[str] = []

    bbb_cond_issues: List[PolicyIssue] = []
    bbb_md = _apply_conditional_directives(bundle.listing_md, "builtbybit", issues=bbb_cond_issues)
    bbb_raw_ast, bbb_parse_issues = parse_markdown_ast_with_issues(bbb_md)
    bbb_ast = _group_technical_spoilers(bbb_raw_ast)
    builtbybit_bbcode = _render_blocks_bbcode(
        bbb_ast,
        "builtbybit",
        bundle,
        showcase_dir=resolved_showcase,
        notes=all_notes,
    )
    bbb_issues = validate_builtbybit(bundle, builtbybit_bbcode, parse_issues=bbb_cond_issues + bbb_parse_issues)

    spigot_cond_issues: List[PolicyIssue] = []
    spigot_md = _apply_conditional_directives(bundle.listing_md, "spigotmc", issues=spigot_cond_issues)
    spigot_md = _sanitize_cross_marketplace_markdown(spigot_md, "SpigotMC", all_notes)
    spigot_raw_ast, spigot_parse_issues = parse_markdown_ast_with_issues(spigot_md)
    spigot_ast = _group_technical_spoilers(spigot_raw_ast)
    spigotmc_bbcode = _render_blocks_bbcode(
        spigot_ast,
        "spigotmc",
        bundle,
        append_tos_spoiler=False,
        showcase_dir=resolved_showcase,
        notes=all_notes,
    )
    spigot_issues = validate_spigotmc(spigotmc_bbcode, parse_issues=spigot_cond_issues + spigot_parse_issues)

    hangar_md, hangar_notes = _compile_hangar_markdown(bundle)
    all_notes.extend(hangar_notes)
    hangar_short = bundle.tag_line[:HANGAR_MAX_SHORT_DESC_LEN] if bundle.tag_line else ""
    upload_artifacts = _resolve_upload_artifacts(bundle)
    total_art_bytes = sum(a.size_bytes for a in upload_artifacts) if upload_artifacts else None
    hangar_issues = validate_hangar_policy(
        hangar_md,
        slug=bundle.slug,
        version=bundle.version,
        short_description=hangar_short,
        price=bundle.price,
        artifact_size_bytes=bundle.primary_artifact.size_bytes if bundle.primary_artifact else None,
        total_artifacts_bytes=total_art_bytes,
        changelog=bundle.changelog_md,
        file_label="hangar.md",
    )

    modrinth_md = _compile_modrinth_markdown(bundle, notes=all_notes)
    modrinth_issues = [
        PolicyIssue(v.rule_id, "error", f"line {v.line}: {v.message}")
        for v in omni_lint.lint_text(modrinth_md, "modrinth.md")
    ]
    if "builtbybit.com" in modrinth_md.lower() or re.search(r"builtbybit\s+5\.2\.", modrinth_md, re.IGNORECASE):
        modrinth_issues.append(
            PolicyIssue(
                "MODRINTH-CROSS-MARKETPLACE",
                "error",
                "Modrinth Markdown must not contain BuiltByBit links or BuiltByBit 5.2.x policy references.",
            )
        )

    github_md = _compile_github_release_markdown(bundle)
    github_issues = [
        PolicyIssue(v.rule_id, "error", f"line {v.line}: {v.message}")
        for v in omni_lint.lint_text(github_md, "github_release.md")
    ]

    discord_embed, discord_issues = _compile_discord_embed(bundle)

    metrics = {
        "title_len": len(bundle.title),
        "tag_line_len": len(bundle.tag_line),
        "hangar_slug": bundle.slug,
        "hangar_slug_len": len(bundle.slug),
        "hangar_external_links": len(_extract_external_page_links(hangar_md)),
        "hangar_artifact_bytes": bundle.primary_artifact.size_bytes if bundle.primary_artifact else 0,
        "discord_total_chars": sum(_discord_embed_char_count(e) for e in discord_embed["embeds"]),
        "discord_field_count": len(discord_embed["embeds"][0]["fields"]),
    }

    return CompiledBundle(
        builtbybit_bbcode=builtbybit_bbcode,
        spigotmc_bbcode=spigotmc_bbcode,
        hangar_md=hangar_md,
        modrinth_md=modrinth_md,
        github_release_md=github_md,
        discord_embed=discord_embed,
        issues={
            "builtbybit": _dedupe_policy_issues(bbb_issues),
            "spigotmc": _dedupe_policy_issues(spigot_issues),
            "hangar": _dedupe_policy_issues(hangar_issues),
            "modrinth": _dedupe_policy_issues(modrinth_issues),
            "github_release": _dedupe_policy_issues(github_issues),
            "discord_embed": _dedupe_policy_issues(discord_issues),
        },
        sanitized_notes=all_notes,
        metrics=metrics,
    )


def write_compiled_outputs(compiled: CompiledBundle, out_dir: Path) -> Dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, str] = {}

    outputs: List[Tuple[str, str]] = [
        ("builtbybit.bbcode", compiled.builtbybit_bbcode),
        ("spigotmc.bbcode", compiled.spigotmc_bbcode),
        ("hangar.md", compiled.hangar_md),
        ("modrinth.md", compiled.modrinth_md),
        ("github_release.md", compiled.github_release_md),
        ("discord_embed.json", json.dumps(compiled.discord_embed, indent=2, ensure_ascii=True) + "\n"),
    ]
    for filename, content in outputs:
        dest = out_dir / filename
        dest.write_text(content, encoding="utf-8")
        written[filename] = str(dest)

    report = {
        "files": written,
        "metrics": compiled.metrics,
        "sanitized_notes": compiled.sanitized_notes,
        "issues": {
            key: [asdict(issue) for issue in val] for key, val in compiled.issues.items()
        },
        "total_errors": sum(
            1 for vals in compiled.issues.values() for i in vals if i.severity == "error"
        ),
    }
    report_path = out_dir / "compile_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    written["compile_report.json"] = str(report_path)
    return written


# ---------------------------------------------------------------------------
# HTTP Transport & Multi-Platform Request Builders / Publishers
# ---------------------------------------------------------------------------


class HttpStatusError(RuntimeError):
    """Structured HTTP error carrying status code, response body, and headers."""

    def __init__(
        self,
        status_code: int,
        method: str,
        url: str,
        response_body: str = "",
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.status_code = int(status_code)
        self.method = method.upper()
        self.url = url
        self.response_body = response_body
        self.headers = dict(headers or {})
        super().__init__(f"HTTP {self.status_code} {self.method} {self.url}: {self.response_body[:400]}")


class PublishAbortError(RuntimeError):
    """Structured live publish abort error with a stable machine-readable code."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        step: str = "",
        http_status: Optional[int] = None,
    ) -> None:
        self.code = code
        self.step = step
        self.http_status = http_status
        super().__init__(message)


def _http_request(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    body: Optional[bytes] = None,
    timeout: float = 30.0,
    max_retries: int = 2,
) -> Tuple[int, str, Dict[str, str]]:
    req_headers = {"User-Agent": HTTP_USER_AGENT}
    if headers:
        req_headers.update(headers)

    attempt = 0
    while True:
        req = urllib.request.Request(url, data=body, headers=req_headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, raw, resp_headers
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
            if err.code in (429, 502, 503, 504) and attempt < max_retries:
                retry_hdr = err.headers.get("Retry-After") if err.headers else None
                wait_sec = 1.5 * (attempt + 1)
                if retry_hdr:
                    try:
                        parsed_wait = float(retry_hdr)
                        wait_sec = (parsed_wait / 1000.0) if parsed_wait > 50.0 else parsed_wait
                    except ValueError:
                        pass
                time.sleep(min(max(wait_sec, 0.5), 15.0))
                attempt += 1
                continue
            raise HttpStatusError(err.code, method, url, err_body, resp_headers) from err


def _validate_common_artifact(
    bundle: ReleaseBundle,
    max_bytes: int,
    platform_label: str,
    *,
    check_all_artifacts: bool = False,
) -> Tuple[Optional[ArtifactInfo], List[PolicyIssue]]:
    issues: List[PolicyIssue] = []
    art = bundle.primary_artifact
    if art is None or not art.path.is_file():
        issues.append(PolicyIssue("ART-MISSING", "error", "Bundle has no primary .jar/.zip artifact."))
        return None, issues

    to_check = _resolve_upload_artifacts(bundle) if check_all_artifacts else [art]
    for item in to_check:
        if not item.path.is_file():
            issues.append(PolicyIssue("ART-MISSING", "error", f"Artifact {item.filename} does not exist on disk."))
            continue
        if not item.valid_zip:
            issues.append(PolicyIssue("ART-INVALID-ZIP", "error", f"Artifact {item.filename} is not a valid ZIP/JAR."))
        if not item.checksum_verified:
            issues.append(PolicyIssue("ART-SHA256", "error", f"Artifact {item.filename} failed SHA-256 verification."))
        if item.size_bytes <= 0:
            issues.append(PolicyIssue("ART-EMPTY", "error", f"Artifact {item.filename} is empty."))
        if item.size_bytes > max_bytes:
            issues.append(
                PolicyIssue(
                    f"{platform_label.upper()}-SIZE-LIMIT",
                    "error",
                    f"Artifact {item.filename} size {item.size_bytes} exceeds {platform_label} limit ({max_bytes} bytes).",
                )
            )
    return art, issues


def _build_modrinth_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, MODRINTH_MAX_FILE_BYTES, "modrinth", check_all_artifacts=True)
    issues.extend(compiled.issues.get("modrinth", []))
    upload_artifacts = _resolve_upload_artifacts(bundle)

    mod_cfg = bundle.publish_config.get("targets", {}).get("modrinth", {})
    project_id = str(mod_cfg.get("project_id") or bundle.metadata.get("modrinth_project_id") or bundle.slug.lower())
    loaders = _normalize_loaders(bundle.platforms, bundle.publish_config)
    invalid_loaders = [ld for ld in loaders if ld not in ALLOWED_MODRINTH_LOADERS]
    if invalid_loaders:
        issues.append(PolicyIssue("MODRINTH-LOADER", "error", f"Unsupported Modrinth loader(s): {invalid_loaders}"))

    game_versions = _expand_mc_versions(bundle)
    if not game_versions:
        issues.append(PolicyIssue("MODRINTH-VERSIONS", "error", "Modrinth requires at least one game_version."))

    version_type = str(mod_cfg.get("version_type") or bundle.publish_config.get("channel") or "release").lower()
    if version_type not in {"release", "beta", "alpha"}:
        issues.append(PolicyIssue("MODRINTH-VERSION-TYPE", "error", f"Invalid version_type '{version_type}'."))

    raw_deps = mod_cfg.get("dependencies", [])
    dependencies: List[Dict[str, Any]] = []
    if isinstance(raw_deps, list):
        for dep in raw_deps:
            if isinstance(dep, dict) and dep.get("project_id"):
                dependencies.append(
                    {
                        "project_id": str(dep["project_id"]),
                        "version_id": dep.get("version_id"),
                        "file_name": dep.get("file_name"),
                        "dependency_type": str(dep.get("dependency_type", "optional")),
                    }
                )

    file_parts = [f"_{idx}" for idx in range(len(upload_artifacts))] if upload_artifacts else ["_0"]
    data_payload: Dict[str, Any] = {
        "name": f"{bundle.name} {bundle.version}",
        "version_number": bundle.version,
        "changelog": bundle.changelog_md.strip(),
        "dependencies": dependencies,
        "game_versions": game_versions,
        "version_type": version_type,
        "loaders": loaders,
        "featured": bool(mod_cfg.get("featured", True)),
        "status": str(mod_cfg.get("status", "listed")),
        "requested_status": str(mod_cfg.get("requested_status", "listed")),
        "project_id": project_id,
        "file_parts": file_parts,
        "primary_file": "_0",
    }

    required_keys = (
        "project_id",
        "name",
        "version_number",
        "game_versions",
        "version_type",
        "loaders",
        "featured",
        "dependencies",
        "file_parts",
    )
    for rk in required_keys:
        if rk not in data_payload or data_payload[rk] in (None, ""):
            issues.append(PolicyIssue("MODRINTH-SCHEMA", "error", f"Missing required Modrinth field '{rk}'."))

    for viol in omni_lint.lint_text(data_payload["changelog"], "modrinth_changelog.md"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"changelog line {viol.line}: {viol.message}"))

    builder = MultipartFormBuilder()
    builder.add_json_part("data", data_payload)
    for idx, item in enumerate(upload_artifacts):
        builder.add_file(
            name=f"_{idx}",
            filename=item.filename,
            file_bytes=item.path.read_bytes() if not dry_run else b"",
            content_type=_artifact_mime_type(item.filename),
            sha256=item.sha256,
        )
        if dry_run:
            builder._parts[-1]["size_bytes"] = item.size_bytes

    api_base = os.environ.get("MODRINTH_API_BASE", MODRINTH_API_BASE).rstrip("/")
    project_body_payload = {
        "body": compiled.modrinth_md,
        "description": bundle.tag_line[:120],
        "wiki_url": bundle.wiki_url,
        "discord_url": bundle.support_url,
    }
    requests_plan = [
        {
            "step": "create_version",
            "method": "POST",
            "url": f"{api_base}/version",
            "headers": {
                "Authorization": "<ENV:MODRINTH_TOKEN>",
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": f"multipart/form-data; boundary={builder.boundary}",
            },
            "multipart_parts": builder.describe_parts(),
        },
        {
            "step": "sync_project_body",
            "method": "PATCH",
            "url": f"{api_base}/project/{project_id}",
            "headers": {
                "Authorization": "<ENV:MODRINTH_TOKEN>",
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": "application/json",
            },
            "json_body": project_body_payload,
        },
    ]

    return {
        "target": "modrinth",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "artifacts": [a.filename for a in upload_artifacts],
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [asdict(i) for i in issues if i.severity != "error"],
        },
        "_builder": builder,
        "_api_base": api_base,
        "_project_id": project_id,
        "_project_body_payload": project_body_payload,
    }


def _build_hangar_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, HANGAR_MAX_FILE_BYTES, "hangar", check_all_artifacts=True)
    upload_artifacts = _resolve_upload_artifacts(bundle)
    existing_codes = {i.code for i in issues}
    for h_issue in compiled.issues.get("hangar", []):
        if h_issue.code == "HANGAR-FILE-SIZE" and "HANGAR-SIZE-LIMIT" in existing_codes:
            continue
        issues.append(h_issue)

    hangar_cfg = bundle.publish_config.get("targets", {}).get("hangar", {})
    slug = bundle.slug
    channel = str(hangar_cfg.get("channel") or "Release")
    platforms = [str(p).upper() for p in hangar_cfg.get("platforms", ["PAPER"])]
    valid_platforms = {"PAPER", "VELOCITY", "WATERFALL"}
    for p in platforms:
        if p not in valid_platforms:
            issues.append(PolicyIssue("HANGAR-PLATFORM", "error", f"Invalid Hangar platform '{p}'."))

    platform_versions = _compact_hangar_versions(bundle)
    plugin_deps_cfg = hangar_cfg.get("plugin_dependencies")
    meta_deps_cfg = bundle.metadata.get("plugin_dependencies")
    plugin_dependencies: Dict[str, List[Dict[str, Any]]]
    if isinstance(plugin_deps_cfg, dict):
        plugin_dependencies = plugin_deps_cfg
    elif isinstance(meta_deps_cfg, dict):
        plugin_dependencies = meta_deps_cfg
    else:
        plugin_dependencies = {p: [] for p in platforms}

    changelog_text = bundle.changelog_md.strip()
    if not changelog_text and not any(i.code == "HANGAR-EMPTY-CHANGELOG" for i in issues):
        issues.append(
            PolicyIssue(
                "HANGAR-EMPTY-CHANGELOG",
                "error",
                "Hangar release requires a non-empty changelog/version description.",
            )
        )

    # Hangar API v1 rejects duplicate platform tags across multiple files in one versionUpload.
    # Map artifacts to disjoint configured platforms when explicitly specified or inferred by filename;
    # otherwise attach only the primary artifact so each platform appears at most once.
    artifact_platform_map = hangar_cfg.get("artifact_platforms") if isinstance(hangar_cfg.get("artifact_platforms"), dict) else {}
    hangar_artifacts: List[ArtifactInfo] = []
    file_descriptors: List[Dict[str, Any]] = []
    if len(upload_artifacts) <= 1:
        hangar_artifacts = list(upload_artifacts)
        file_descriptors = [{"platforms": list(platforms), "externalUrl": None}]
    else:
        claimed_platforms: set[str] = set()
        for item in upload_artifacts:
            assigned: List[str] = []
            cfg_plats = artifact_platform_map.get(item.filename)
            if isinstance(cfg_plats, list):
                assigned = [str(p).upper() for p in cfg_plats if str(p).upper() in platforms and str(p).upper() not in claimed_platforms]
            elif len(platforms) > 1:
                fname_low = item.filename.lower()
                assigned = [p for p in platforms if p.lower() in fname_low and p not in claimed_platforms]
            if assigned:
                claimed_platforms.update(assigned)
                hangar_artifacts.append(item)
                file_descriptors.append({"platforms": assigned, "externalUrl": None})
        if not hangar_artifacts:
            primary_item = bundle.primary_artifact if bundle.primary_artifact in upload_artifacts else upload_artifacts[0]
            hangar_artifacts = [primary_item]
            file_descriptors = [{"platforms": list(platforms), "externalUrl": None}]

    active_platforms = sorted({p for fd in file_descriptors for p in fd["platforms"]}, key=lambda p: platforms.index(p))
    version_upload_payload: Dict[str, Any] = {
        "version": bundle.version,
        "channel": channel,
        "description": changelog_text,
        "files": file_descriptors,
        "platformDependencies": {p: platform_versions for p in active_platforms},
        "pluginDependencies": {p: plugin_dependencies.get(p, []) for p in active_platforms},
    }

    for viol in omni_lint.lint_text(version_upload_payload["description"], "hangar_changelog.md"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"changelog line {viol.line}: {viol.message}"))

    builder = MultipartFormBuilder()
    # Hangar requires explicit per-part Content-Type: application/json on versionUpload.
    builder.add_json_part("versionUpload", version_upload_payload)
    for item in hangar_artifacts:
        builder.add_file(
            name="files",
            filename=item.filename,
            file_bytes=item.path.read_bytes() if not dry_run else b"",
            content_type=_artifact_mime_type(item.filename),
            sha256=item.sha256,
        )
        if dry_run:
            builder._parts[-1]["size_bytes"] = item.size_bytes

    api_base = os.environ.get("HANGAR_API_BASE", HANGAR_API_BASE).rstrip("/")
    main_page_payload = {"content": compiled.hangar_md}
    requests_plan = [
        {
            "step": "authenticate_jwt",
            "method": "POST",
            "url": f"{api_base}/authenticate?apiKey=<ENV:HANGAR_API_TOKEN>",
            "headers": {"User-Agent": HTTP_USER_AGENT, "Accept": "application/json"},
        },
        {
            "step": "upload_version",
            "method": "POST",
            "url": f"{api_base}/projects/{slug}/upload",
            "headers": {
                "Authorization": "HangarAuth <JWT_FROM_STEP_1>",
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": f"multipart/form-data; boundary={builder.boundary}",
            },
            "multipart_parts": builder.describe_parts(),
        },
        {
            "step": "sync_main_page",
            "method": "PATCH",
            "url": f"{api_base}/pages/editmain/{slug}",
            "headers": {
                "Authorization": "HangarAuth <JWT_FROM_STEP_1>",
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": "application/json",
            },
            "json_body": main_page_payload,
        },
    ]

    return {
        "target": "hangar",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "slug": slug,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "artifacts": [a.filename for a in upload_artifacts],
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [asdict(i) for i in issues if i.severity != "error"],
        },
        "_builder": builder,
        "_api_base": api_base,
        "_slug": slug,
        "_main_page_payload": main_page_payload,
    }


def _resolve_curseforge_version_ids(
    bundle: ReleaseBundle,
    dry_run: bool,
    token: Optional[str] = None,
) -> List[int]:
    mc_versions = _expand_mc_versions(bundle)
    if dry_run:
        ids: List[int] = []
        for ver in mc_versions:
            vid = CURSEFORGE_OFFLINE_VERSION_IDS.get(ver)
            if vid is not None and vid not in ids:
                ids.append(vid)
        if CURSEFORGE_OFFLINE_VERSION_IDS["paper"] not in ids:
            ids.append(CURSEFORGE_OFFLINE_VERSION_IDS["paper"])
        return ids or [CURSEFORGE_OFFLINE_VERSION_IDS["1.21.4"]]

    clean_token = (token or "").strip()
    if not clean_token:
        raise ValueError("Missing CURSEFORGE_TOKEN environment variable.")

    api_base = os.environ.get("CURSEFORGE_API_BASE", CURSEFORGE_API_BASE).rstrip("/")
    headers = {"X-Api-Token": clean_token, "Accept": "application/json"}
    _, vt_raw, _ = _http_request("GET", f"{api_base}/game/version-types", headers=headers)
    version_types = json.loads(vt_raw)
    if isinstance(version_types, list) and not any(vt.get("id") == 1 for vt in version_types if isinstance(vt, dict)):
        # CurseForge omits legacy Bukkit (id=1) from /game/version-types even though plugin uploads require it.
        version_types.append({"id": 1, "name": "Bukkit", "slug": "bukkit"})

    _, v_raw, _ = _http_request("GET", f"{api_base}/game/versions", headers=headers)
    versions_list = json.loads(v_raw)
    want = set(mc_versions)
    matched: List[int] = []
    if isinstance(versions_list, list):
        for entry in versions_list:
            if not isinstance(entry, dict):
                continue
            v_name = str(entry.get("name", ""))
            v_type = int(entry.get("gameVersionTypeID", -1))
            if v_name in want and v_type == 1:
                matched.append(int(entry["id"]))
        if not matched:
            for entry in versions_list:
                if isinstance(entry, dict) and str(entry.get("name", "")) in want:
                    matched.append(int(entry["id"]))
    return matched


def _build_curseforge_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, CURSEFORGE_MAX_FILE_BYTES, "curseforge")

    cf_cfg = bundle.publish_config.get("targets", {}).get("curseforge", {})
    project_id = int(cf_cfg.get("project_id") or bundle.metadata.get("curseforge_project_id") or 0)
    release_type = str(cf_cfg.get("release_type") or bundle.publish_config.get("channel") or "release").lower()
    if release_type not in {"release", "beta", "alpha"}:
        issues.append(PolicyIssue("CF-RELEASE-TYPE", "error", f"Invalid CurseForge releaseType '{release_type}'."))

    game_version_ids = _resolve_curseforge_version_ids(bundle, dry_run=dry_run, token=token)
    if not game_version_ids:
        issues.append(PolicyIssue("CF-VERSIONS", "error", "CurseForge requires at least one numeric gameVersion ID."))

    relations_raw = cf_cfg.get("relations", [{"slug": "vault", "type": "optionalDependency"}])
    relations_projects = [
        {"slug": str(r["slug"]), "type": str(r["type"])}
        for r in relations_raw
        if isinstance(r, dict) and r.get("slug") and r.get("type")
    ]

    metadata_payload: Dict[str, Any] = {
        "changelog": bundle.changelog_md.strip(),
        "changelogType": "markdown",
        "displayName": f"{bundle.name} {bundle.version}",
        "gameVersions": game_version_ids,
        "releaseType": release_type,
        "relations": {"projects": relations_projects},
    }

    for viol in omni_lint.lint_text(metadata_payload["changelog"], "curseforge_changelog.md"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"changelog line {viol.line}: {viol.message}"))

    builder = MultipartFormBuilder()
    builder.add_json_part("metadata", metadata_payload)
    if art is not None:
        builder.add_file(
            name="file",
            filename=art.filename,
            file_bytes=art.path.read_bytes() if not dry_run else b"",
            content_type=_artifact_mime_type(art.filename),
            sha256=art.sha256,
        )
        if dry_run:
            builder._parts[-1]["size_bytes"] = art.size_bytes

    api_base = os.environ.get("CURSEFORGE_API_BASE", CURSEFORGE_API_BASE).rstrip("/")
    pid_display = str(project_id) if project_id > 0 else "<CURSEFORGE_PROJECT_ID>"
    requests_plan = [
        {
            "step": "resolve_game_versions",
            "method": "GET",
            "url": f"{api_base}/game/versions",
            "headers": {"X-Api-Token": "<ENV:CURSEFORGE_TOKEN>", "User-Agent": HTTP_USER_AGENT},
            "note": "Injects legacy Bukkit version-type {id: 1, name: 'Bukkit', slug: 'bukkit'} locally.",
        },
        {
            "step": "upload_file",
            "method": "POST",
            "url": f"{api_base}/projects/{pid_display}/upload-file",
            "headers": {
                "X-Api-Token": "<ENV:CURSEFORGE_TOKEN>",
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": f"multipart/form-data; boundary={builder.boundary}",
            },
            "multipart_parts": builder.describe_parts(),
        },
    ]

    warnings: List[PolicyIssue] = []
    if project_id <= 0:
        warnings.append(
            PolicyIssue(
                "CF-PROJECT-ID-UNSET",
                "warning",
                "curseforge_project_id not set in metadata.json/publish.json; placeholder used in dry-run URL.",
            )
        )

    return {
        "target": "curseforge",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [asdict(w) for w in warnings],
        },
        "_builder": builder,
        "_api_base": api_base,
        "_project_id": project_id,
    }


def _build_polymart_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
    api_key: str = "<ENV:POLYMART_API_KEY>",
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, POLYMART_MAX_FILE_BYTES, "polymart")

    pm_cfg = bundle.publish_config.get("targets", {}).get("polymart", {})
    resource_id = str(pm_cfg.get("resource_id") or bundle.metadata.get("polymart_resource_id") or "").strip()
    is_beta = bool(pm_cfg.get("beta", False))
    update_title = f"v{bundle.version} - {bundle.title}"
    message = bundle.changelog_md.strip()

    for viol in omni_lint.lint_text(message, "polymart_changelog.md"):
        issues.append(PolicyIssue(viol.rule_id, "error", f"changelog line {viol.line}: {viol.message}"))

    builder = MultipartFormBuilder()
    builder.add_field("api_key", api_key)
    builder.add_field("resource_id", resource_id or "<POLYMART_RESOURCE_ID>")
    builder.add_field("version", bundle.version)
    builder.add_field("title", update_title)
    builder.add_field("message", message)
    builder.add_field("beta", "1" if is_beta else "0")
    if art is not None:
        builder.add_file(
            name="file",
            filename=art.filename,
            file_bytes=art.path.read_bytes() if not dry_run else b"",
            content_type=_artifact_mime_type(art.filename),
            sha256=art.sha256,
        )
        if dry_run:
            builder._parts[-1]["size_bytes"] = art.size_bytes

    api_base = str(pm_cfg.get("api_base") or os.environ.get("POLYMART_API_BASE") or POLYMART_API_BASE).rstrip("/")
    requests_plan = [
        {
            "step": "post_update",
            "method": "POST",
            "url": f"{api_base}/postUpdate",
            "headers": {
                "User-Agent": HTTP_USER_AGENT,
                "Content-Type": f"multipart/form-data; boundary={builder.boundary}",
            },
            "multipart_parts": builder.describe_parts(redact_fields=("api_key",)),
        }
    ]

    warnings: List[PolicyIssue] = []
    if not resource_id:
        warnings.append(
            PolicyIssue(
                "POLYMART-RESOURCE-ID-UNSET",
                "warning",
                "polymart_resource_id not set in metadata.json/publish.json; placeholder used in dry-run.",
            )
        )

    return {
        "target": "polymart",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [asdict(w) for w in warnings],
        },
        "_builder": builder,
        "_api_base": api_base,
        "_resource_id": resource_id,
    }


def _build_github_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, GITHUB_MAX_FILE_BYTES, "github", check_all_artifacts=True)
    issues.extend(compiled.issues.get("github_release", []))
    upload_artifacts = _resolve_upload_artifacts(bundle)

    gh_cfg = bundle.publish_config.get("targets", {}).get("github", {})
    explicit_repo = gh_cfg.get("repo") or bundle.metadata.get("github_repo")
    repo = str(explicit_repo).strip() if explicit_repo else _default_github_repo(bundle)
    if not _is_valid_github_repo(repo):
        issues.append(
            PolicyIssue(
                "GITHUB-REPO",
                "error",
                f"Invalid GitHub repo '{repo}'. Must match ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ with no spaces.",
            )
        )

    tag_prefix = str(gh_cfg.get("tag_prefix", "v"))
    tag_name = f"{tag_prefix}{bundle.version}" if not bundle.version.startswith(tag_prefix) else bundle.version
    is_prerelease = any(tok in bundle.version.lower() for tok in ("alpha", "beta", "rc"))

    release_body = {
        "tag_name": tag_name,
        "target_commitish": str(gh_cfg.get("target_commitish", "main")),
        "name": f"{bundle.name} {tag_name}",
        "body": compiled.github_release_md,
        "draft": bool(gh_cfg.get("draft", False)),
        "prerelease": is_prerelease,
        "generate_release_notes": False,
    }

    api_base = os.environ.get("GITHUB_API_BASE", GITHUB_API_BASE).rstrip("/")
    requests_plan: List[Dict[str, Any]] = [
        {
            "step": "create_release",
            "method": "POST",
            "url": f"{api_base}/repos/{repo}/releases",
            "headers": {
                "Accept": "application/vnd.github+json",
                "Authorization": "Bearer <ENV:GITHUB_TOKEN>",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": HTTP_USER_AGENT,
            },
            "json_body": release_body,
        }
    ]
    for item in upload_artifacts:
        asset_name = urllib.parse.quote(item.filename)
        requests_plan.append(
            {
                "step": "upload_asset",
                "method": "POST",
                "url": f"https://uploads.github.com/repos/{repo}/releases/{{release_id}}/assets?name={asset_name}",
                "headers": {
                    "Accept": "application/vnd.github+json",
                    "Authorization": "Bearer <ENV:GITHUB_TOKEN>",
                    "X-GitHub-Api-Version": "2022-11-28",
                    "Content-Type": _artifact_mime_type(item.filename),
                    "Content-Length": str(item.size_bytes),
                    "User-Agent": HTTP_USER_AGENT,
                },
                "raw_binary": {
                    "filename": item.filename,
                    "size_bytes": item.size_bytes,
                    "sha256": item.sha256,
                },
            }
        )

    return {
        "target": "github",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "repo": repo,
        "tag_name": tag_name,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "artifacts": [a.filename for a in upload_artifacts],
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [],
        },
        "_repo": repo,
        "_release_body": release_body,
        "_api_base": api_base,
        "_upload_artifacts": upload_artifacts,
    }


def _build_bbb_plan(
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    dry_run: bool,
) -> Dict[str, Any]:
    art, issues = _validate_common_artifact(bundle, BBB_MAX_V2_RAW_BYTES, "bbb")
    issues.extend(compiled.issues.get("builtbybit", []))

    for b_issue in bundle.validation_report.issues:
        issues.append(PolicyIssue(b_issue.code, b_issue.severity, b_issue.message))

    bbb_cfg = bundle.publish_config.get("targets", {}).get("builtbybit", {})
    resource_id = bbb_cfg.get("resource_id") or bundle.bbb_resource_id
    if resource_id is None:
        issues.append(PolicyIssue("BBB-RESOURCE-ID", "error", "Missing bbb_resource_id in metadata.json/publish.json."))

    changelog_ast = parse_markdown_ast(bundle.changelog_md)
    changelog_bbcode = _render_blocks_bbcode(
        changelog_ast,
        "builtbybit",
        bundle,
        center_hero=False,
        append_sample_yaml=False,
        append_tos_spoiler=False,
    )
    update_title = f"v{bundle.version} - {bundle.title}"[:100]

    api_v1 = os.environ.get("BBB_API_BASE", bbb_publisher.DEFAULT_BBB_API_BASE).rstrip("/")
    api_root = api_v1[:-3] if api_v1.endswith("/v1") else api_v1
    rid_str = str(resource_id) if resource_id is not None else "<BBB_RESOURCE_ID>"

    estimated_b64_bytes = ((art.size_bytes + 2) // 3) * 4 if art else 0
    v2_update_payload: Dict[str, Any] = {
        "resource_id": int(resource_id) if resource_id is not None else 0,
        "version_name": bundle.version.lstrip("v"),
        "file": {
            "name": art.filename if art else "",
            "size_bytes": art.size_bytes if art else 0,
            "sha256": art.sha256 if art else "",
            "base64_length": estimated_b64_bytes,
            "data": "<BASE64_BINARY_OMITTED_IN_DRYRUN>",
        },
        "update": {
            "post": bool(bbb_cfg.get("post_update", True)),
            "title": update_title,
            "message": changelog_bbcode,
        },
    }

    requests_plan: List[Dict[str, Any]] = [
        {
            "step": "update_resource_v1",
            "method": "PATCH",
            "url": f"{api_v1}/resources/{rid_str}",
            "headers": {
                "Authorization": "Private <ENV:BBB_API_TOKEN>",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": bbb_publisher.HTTP_USER_AGENT,
            },
            "json_body": {
                "title": bundle.title,
                "tag_line": bundle.tag_line,
                "description": compiled.builtbybit_bbcode,
            },
        },
        {
            "step": "publish_update_v2",
            "method": "POST",
            "url": f"{api_root}/v2/resources/creator/update",
            "headers": {
                "Authorization": "Private <ENV:BBB_API_TOKEN>",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": bbb_publisher.HTTP_USER_AGENT,
            },
            "json_body": v2_update_payload,
        },
    ]

    return {
        "target": "bbb",
        "mode": "dry-run" if dry_run else "live",
        "product": bundle.name,
        "resource_id": resource_id,
        "version": bundle.version,
        "artifact": art.filename if art else None,
        "sha256": art.sha256 if art else None,
        "size_bytes": art.size_bytes if art else 0,
        "requests": requests_plan,
        "validation": {
            "ok": all(i.severity != "error" for i in issues),
            "error_count": sum(1 for i in issues if i.severity == "error"),
            "errors": [asdict(i) for i in issues if i.severity == "error"],
            "warnings": [],
        },
        "_resource_id": resource_id,
        "_update_title": update_title,
        "_changelog_bbcode": changelog_bbcode,
    }


def _strip_internal_keys(plan: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in plan.items() if not k.startswith("_")}


def _execute_live_target(
    target: str,
    plan: Dict[str, Any],
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    *,
    checkpoint: Optional[Dict[str, Any]] = None,
    flush_checkpoint: Optional[Any] = None,
    resume_probe: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    cp: Dict[str, Any] = checkpoint if checkpoint is not None else {}

    def _save_step(step_name: str) -> None:
        cp["last_completed_step"] = step_name
        cp["updated_at"] = _utc_now_iso()
        if flush_checkpoint is not None:
            flush_checkpoint()

    if target == "modrinth":
        token = os.environ.get("MODRINTH_TOKEN", "").strip()
        if not token:
            raise ValueError("Missing MODRINTH_TOKEN environment variable.")
        live_plan = _build_modrinth_plan(bundle, compiled, dry_run=False)
        api_base = live_plan["_api_base"]
        project_id = live_plan["_project_id"]
        upload_artifacts = _resolve_upload_artifacts(bundle)
        primary_art = bundle.primary_artifact or (upload_artifacts[0] if upload_artifacts else None)
        local_primary_sha512 = _sha512_file(primary_art.path).lower() if primary_art is not None else ""
        cp["project_id"] = project_id

        def _lookup_or_adopt_modrinth_version() -> Optional[Dict[str, Any]]:
            try:
                _, list_raw, _ = _http_request(
                    "GET",
                    f"{api_base}/project/{project_id}/version",
                    headers={"Authorization": token, "Accept": "application/json"},
                )
            except HttpStatusError as err:
                if err.status_code == 404:
                    raise PublishAbortError(
                        "MODRINTH-PROJECT-NOT-FOUND",
                        f"Modrinth project '{project_id}' was not found (HTTP 404).",
                        step="lookup_version",
                        http_status=404,
                    ) from err
                raise

            parsed = json.loads(list_raw) if list_raw else []
            if not isinstance(parsed, list):
                return None
            for ver in parsed:
                if not isinstance(ver, dict):
                    continue
                if str(ver.get("version_number", "")).strip() != bundle.version:
                    continue
                files = [f for f in (ver.get("files") or []) if isinstance(f, dict)]
                primary_file = next(
                    (
                        f
                        for f in files
                        if f.get("primary") is True
                        or (primary_art is not None and f.get("filename") == primary_art.filename)
                    ),
                    files[0] if files else None,
                )
                remote_sha512 = (
                    str((primary_file.get("hashes") or {}).get("sha512", "")).lower()
                    if isinstance(primary_file, dict)
                    else ""
                )
                if local_primary_sha512 and remote_sha512 == local_primary_sha512:
                    cp["release_created"] = True
                    cp["release_id"] = ver.get("id") or bundle.version
                    cp["status"] = "in_progress"
                    up_map = cp.setdefault("uploaded_assets", {})
                    for art in upload_artifacts:
                        up_map[art.filename] = {
                            "sha256": art.sha256,
                            "sha512": _sha512_file(art.path).lower(),
                            "asset_id": ver.get("id"),
                            "size_bytes": art.size_bytes,
                            "status": "uploaded",
                            "uploaded_at": _utc_now_iso(),
                        }
                    _save_step("adopt_version")
                    return ver

                if force and ver.get("id"):
                    try:
                        _http_request(
                            "DELETE",
                            f"{api_base}/version/{ver['id']}",
                            headers={"Authorization": token},
                        )
                    except HttpStatusError as del_err:
                        if del_err.status_code != 404:
                            raise
                    return None

                raise PublishAbortError(
                    "MODRINTH-VERSION-HASH-CONFLICT",
                    f"Modrinth version {bundle.version} already exists (id={ver.get('id')}) with a different SHA-512 "
                    f"({remote_sha512[:16] or 'missing'} != {local_primary_sha512[:16]}); bump version or pass --force.",
                    step="lookup_version",
                )
            return None

        version_status = 200
        version_obj: Dict[str, Any] = {}
        adopted_version = False
        if cp.get("release_created") and cp.get("release_id") and not force:
            adopted_version = True
            version_obj = {"id": cp["release_id"], "adopted_from_checkpoint": True}
        else:
            existing_ver = _lookup_or_adopt_modrinth_version() if (resume_probe or force) else None
            if existing_ver is not None:
                version_obj = existing_ver
                adopted_version = True
            else:
                builder: MultipartFormBuilder = live_plan["_builder"]
                body, ctype = builder.build_bytes()
                try:
                    version_status, raw, _ = _http_request(
                        "POST",
                        f"{api_base}/version",
                        headers={"Authorization": token, "Content-Type": ctype},
                        body=body,
                    )
                    version_obj = json.loads(raw) if raw else {}
                    cp["release_created"] = True
                    cp["release_id"] = version_obj.get("id") or bundle.version
                    cp["status"] = "in_progress"
                    up_map = cp.setdefault("uploaded_assets", {})
                    for art in upload_artifacts:
                        up_map[art.filename] = {
                            "sha256": art.sha256,
                            "sha512": _sha512_file(art.path).lower(),
                            "asset_id": version_obj.get("id"),
                            "size_bytes": art.size_bytes,
                            "status": "uploaded",
                            "uploaded_at": _utc_now_iso(),
                        }
                    _save_step("create_version")
                except HttpStatusError as err:
                    if err.status_code in (400, 409, 422):
                        existing_ver = _lookup_or_adopt_modrinth_version()
                        if existing_ver is not None:
                            version_obj = existing_ver
                            adopted_version = True
                        else:
                            raise
                    else:
                        raise

        desired_body_sha = _sha256_text(
            json.dumps(live_plan["_project_body_payload"], sort_keys=True, ensure_ascii=True)
        )
        sync_status = 204
        sync_obj: Dict[str, Any] = {"skipped": True}
        if not cp.get("body_synced") or cp.get("body_sha256") != desired_body_sha or force:
            sync_body = json.dumps(live_plan["_project_body_payload"], ensure_ascii=True).encode("utf-8")
            sync_status, sync_raw, _ = _http_request(
                "PATCH",
                f"{api_base}/project/{project_id}",
                headers={"Authorization": token, "Content-Type": "application/json"},
                body=sync_body,
            )
            sync_obj = json.loads(sync_raw) if sync_raw else {}
            cp["body_synced"] = True
            cp["body_sha256"] = desired_body_sha
            _save_step("sync_project_body")

        return {
            "http_status": version_status,
            "response": version_obj,
            "adopted_version": adopted_version,
            "sync_project_body": {
                "http_status": sync_status,
                "response": sync_obj,
            },
        }

    if target == "hangar":
        api_key = os.environ.get("HANGAR_API_TOKEN", "").strip()
        if not api_key:
            raise ValueError("Missing HANGAR_API_TOKEN environment variable.")
        live_plan = _build_hangar_plan(bundle, compiled, dry_run=False)
        api_base = live_plan["_api_base"]
        slug = live_plan["_slug"]
        cp["slug"] = slug
        auth_url = f"{api_base}/authenticate?apiKey={urllib.parse.quote(api_key)}"
        _, auth_raw, _ = _http_request("POST", auth_url, headers={"Accept": "application/json"})
        jwt = json.loads(auth_raw)["token"]

        def _lookup_hangar_version() -> Optional[Dict[str, Any]]:
            try:
                _, ver_raw, _ = _http_request(
                    "GET",
                    f"{api_base}/projects/{slug}/versions/{urllib.parse.quote(bundle.version, safe='')}",
                    headers={"Authorization": f"HangarAuth {jwt}", "Accept": "application/json"},
                )
            except HttpStatusError as err:
                if err.status_code == 404:
                    return None
                raise
            parsed = json.loads(ver_raw) if ver_raw else {}
            if not isinstance(parsed, dict) or str(parsed.get("name", "")).strip() != bundle.version:
                return None
            # Verify SHA-256 against downloads metadata if Hangar returned download hashes.
            downloads = parsed.get("downloads")
            if isinstance(downloads, dict) and bundle.primary_artifact is not None:
                remote_hashes: List[str] = []
                for entry in downloads.values():
                    if isinstance(entry, dict):
                        finfo = entry.get("fileInfo")
                        if isinstance(finfo, dict) and finfo.get("sha256Hash"):
                            remote_hashes.append(str(finfo["sha256Hash"]).lower())
                if remote_hashes and bundle.primary_artifact.sha256.lower() not in remote_hashes:
                    raise PublishAbortError(
                        "HANGAR-VERSION-HASH-CONFLICT",
                        f"Hangar version {bundle.version} already exists with a different SHA-256.",
                        step="lookup_version",
                    )
            return parsed

        status = 200
        upload_obj: Dict[str, Any] = {}
        adopted_version = False
        if cp.get("release_created") and not force:
            adopted_version = True
            upload_obj = {"version": cp.get("release_id") or bundle.version, "adopted_from_checkpoint": True}
        else:
            existing_hg = _lookup_hangar_version() if (resume_probe or force) else None
            if existing_hg is not None and not force:
                adopted_version = True
                upload_obj = existing_hg
                cp["release_created"] = True
                cp["release_id"] = bundle.version
                cp["status"] = "in_progress"
                if bundle.primary_artifact is not None:
                    cp.setdefault("uploaded_assets", {})[bundle.primary_artifact.filename] = {
                        "sha256": bundle.primary_artifact.sha256,
                        "asset_id": bundle.version,
                        "size_bytes": bundle.primary_artifact.size_bytes,
                        "status": "uploaded",
                        "uploaded_at": _utc_now_iso(),
                    }
                _save_step("adopt_version")
            else:
                builder = live_plan["_builder"]
                body, ctype = builder.build_bytes()
                status, raw, _ = _http_request(
                    "POST",
                    f"{api_base}/projects/{slug}/upload",
                    headers={"Authorization": f"HangarAuth {jwt}", "Content-Type": ctype},
                    body=body,
                )
                upload_obj = json.loads(raw) if raw else {}
                cp["release_created"] = True
                cp["release_id"] = bundle.version
                cp["status"] = "in_progress"
                if bundle.primary_artifact is not None:
                    cp.setdefault("uploaded_assets", {})[bundle.primary_artifact.filename] = {
                        "sha256": bundle.primary_artifact.sha256,
                        "asset_id": bundle.version,
                        "size_bytes": bundle.primary_artifact.size_bytes,
                        "status": "uploaded",
                        "uploaded_at": _utc_now_iso(),
                    }
                _save_step("upload_version")

        desired_body_sha = _sha256_text(compiled.hangar_md)
        page_status = 200
        page_obj: Dict[str, Any] = {"skipped": True}
        if not cp.get("body_synced") or cp.get("body_sha256") != desired_body_sha or force:
            page_body = json.dumps(live_plan["_main_page_payload"], ensure_ascii=True).encode("utf-8")
            page_status, page_raw, _ = _http_request(
                "PATCH",
                f"{api_base}/pages/editmain/{slug}",
                headers={"Authorization": f"HangarAuth {jwt}", "Content-Type": "application/json"},
                body=page_body,
            )
            page_obj = json.loads(page_raw) if page_raw else {}
            cp["body_synced"] = True
            cp["body_sha256"] = desired_body_sha
            _save_step("sync_main_page")

        return {
            "http_status": status,
            "response": upload_obj,
            "adopted_version": adopted_version,
            "sync_main_page": {
                "http_status": page_status,
                "response": page_obj,
            },
        }

    if target == "curseforge":
        token = os.environ.get("CURSEFORGE_TOKEN", "").strip()
        if not token:
            raise ValueError("Missing CURSEFORGE_TOKEN environment variable.")
        project_id = int(plan["_project_id"])
        if project_id <= 0:
            raise ValueError("Missing curseforge_project_id in bundle metadata/publish.json.")
        live_plan = _build_curseforge_plan(bundle, compiled, dry_run=False, token=token)
        builder = live_plan["_builder"]
        body, ctype = builder.build_bytes()
        status, raw, _ = _http_request(
            "POST",
            f"{live_plan['_api_base']}/projects/{project_id}/upload-file",
            headers={"X-Api-Token": token, "Content-Type": ctype},
            body=body,
        )
        parsed = json.loads(raw) if raw else {}
        cp["release_created"] = True
        cp["release_id"] = parsed.get("id")
        cp["body_synced"] = True
        if bundle.primary_artifact is not None:
            cp.setdefault("uploaded_assets", {})[bundle.primary_artifact.filename] = {
                "sha256": bundle.primary_artifact.sha256,
                "asset_id": parsed.get("id"),
                "size_bytes": bundle.primary_artifact.size_bytes,
                "status": "uploaded",
                "uploaded_at": _utc_now_iso(),
            }
        _save_step("upload_file")
        return {"http_status": status, "response": parsed}

    if target == "polymart":
        api_key = os.environ.get("POLYMART_API_KEY", "").strip()
        if not api_key:
            raise ValueError("Missing POLYMART_API_KEY environment variable.")
        if not plan["_resource_id"]:
            raise ValueError("Missing polymart_resource_id in bundle metadata/publish.json.")
        live_plan = _build_polymart_plan(bundle, compiled, dry_run=False, api_key=api_key)
        builder = live_plan["_builder"]
        body, ctype = builder.build_bytes()
        status, raw, _ = _http_request(
            "POST",
            f"{live_plan['_api_base']}/postUpdate",
            headers={"Content-Type": ctype},
            body=body,
        )
        parsed = json.loads(raw) if raw else {}
        cp["release_created"] = True
        cp["release_id"] = (parsed.get("response") or {}).get("update_id") if isinstance(parsed, dict) else None
        cp["body_synced"] = True
        if bundle.primary_artifact is not None:
            cp.setdefault("uploaded_assets", {})[bundle.primary_artifact.filename] = {
                "sha256": bundle.primary_artifact.sha256,
                "asset_id": cp["release_id"],
                "size_bytes": bundle.primary_artifact.size_bytes,
                "status": "uploaded",
                "uploaded_at": _utc_now_iso(),
            }
        _save_step("post_update")
        return {"http_status": status, "response": parsed}

    if target == "github":
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not token:
            raise ValueError("Missing GITHUB_TOKEN environment variable.")
        repo = plan["_repo"]
        if not _is_valid_github_repo(repo):
            raise ValueError(f"Invalid GitHub repository '{repo}'.")
        api_base = plan["_api_base"]
        release_body = plan["_release_body"]
        tag_name = str(release_body["tag_name"])
        gh_auth_headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        gh_json_headers = dict(gh_auth_headers, **{"Content-Type": "application/json"})

        def _lookup_github_release() -> Optional[Dict[str, Any]]:
            tag_quoted = urllib.parse.quote(tag_name, safe="")
            try:
                _, tag_raw, _ = _http_request(
                    "GET",
                    f"{api_base}/repos/{repo}/releases/tags/{tag_quoted}",
                    headers=gh_auth_headers,
                )
                tag_obj = json.loads(tag_raw) if tag_raw else {}
                if isinstance(tag_obj, dict) and tag_obj.get("id") is not None:
                    return tag_obj
            except HttpStatusError as err:
                if err.status_code != 404:
                    raise

            # GitHub /releases/tags/{tag} returns 404 for draft releases; fall back to listing recent releases.
            try:
                _, list_raw, _ = _http_request(
                    "GET",
                    f"{api_base}/repos/{repo}/releases?per_page=30",
                    headers=gh_auth_headers,
                )
                rel_list = json.loads(list_raw) if list_raw else []
                if isinstance(rel_list, list):
                    for candidate in rel_list:
                        if not isinstance(candidate, dict):
                            continue
                        if candidate.get("tag_name") == tag_name or (
                            cp.get("release_id") is not None and candidate.get("id") == cp.get("release_id")
                        ):
                            return candidate
            except HttpStatusError as err:
                if err.status_code != 404:
                    raise

            if cp.get("release_id") is not None:
                try:
                    _, id_raw, _ = _http_request(
                        "GET",
                        f"{api_base}/repos/{repo}/releases/{cp['release_id']}",
                        headers=gh_auth_headers,
                    )
                    id_obj = json.loads(id_raw) if id_raw else {}
                    if isinstance(id_obj, dict) and id_obj.get("id") is not None:
                        return id_obj
                except HttpStatusError as err:
                    if err.status_code != 404:
                        raise
            return None

        remote_release: Optional[Dict[str, Any]] = None
        was_preexisting = False
        status = 200
        should_probe = bool(
            resume_probe or force or cp.get("release_created") or cp.get("release_id") is not None
        )
        if should_probe:
            remote_release = _lookup_github_release()
            if remote_release is not None:
                was_preexisting = True

        if remote_release is None:
            rel_bytes = json.dumps(release_body).encode("utf-8")
            try:
                status, raw, _ = _http_request(
                    "POST",
                    f"{api_base}/repos/{repo}/releases",
                    headers=gh_json_headers,
                    body=rel_bytes,
                )
                remote_release = json.loads(raw)
                was_preexisting = False
            except HttpStatusError as err:
                if err.status_code == 422 and "already_exists" in err.response_body.lower():
                    remote_release = _lookup_github_release()
                    if remote_release is None:
                        raise
                    was_preexisting = True
                else:
                    raise

        upload_template = str(remote_release["upload_url"]).split("{", 1)[0]
        cp["release_created"] = True
        cp["release_id"] = remote_release.get("id")
        cp["tag_name"] = tag_name
        cp["repo"] = repo
        cp["upload_url"] = upload_template
        cp["status"] = "in_progress"
        _save_step("adopt_release" if was_preexisting else "create_release")

        desired_body_sha = _sha256_text(compiled.github_release_md)
        body_patched = False
        if was_preexisting and (
            not cp.get("body_synced")
            or cp.get("body_sha256") != desired_body_sha
            or remote_release.get("body") != release_body["body"]
            or force
        ):
            patch_payload = {
                "name": release_body["name"],
                "body": release_body["body"],
                "draft": release_body["draft"],
                "prerelease": release_body["prerelease"],
            }
            _http_request(
                "PATCH",
                f"{api_base}/repos/{repo}/releases/{cp['release_id']}",
                headers=gh_json_headers,
                body=json.dumps(patch_payload).encode("utf-8"),
            )
            body_patched = True
        cp["body_synced"] = True
        cp["body_sha256"] = desired_body_sha
        _save_step("sync_release_body")

        upload_artifacts: List[ArtifactInfo] = plan.get("_upload_artifacts") or _resolve_upload_artifacts(bundle)
        remote_by_name: Dict[str, Dict[str, Any]] = {
            str(a.get("name", "")): a
            for a in (remote_release.get("assets") or [])
            if isinstance(a, dict) and a.get("name")
        }
        local_assets: Dict[str, Dict[str, Any]] = cp.setdefault("uploaded_assets", {})
        uploaded_results: List[Dict[str, Any]] = []
        skipped_assets: List[str] = []
        deleted_orphans: List[Dict[str, Any]] = []

        def _delete_remote_asset(asset_obj: Dict[str, Any], filename: str) -> None:
            aid = asset_obj.get("id")
            if aid is None:
                return
            try:
                _http_request(
                    "DELETE",
                    f"{api_base}/repos/{repo}/releases/assets/{aid}",
                    headers=gh_auth_headers,
                )
            except HttpStatusError as del_err:
                if del_err.status_code != 404:
                    raise
            deleted_orphans.append({"name": filename, "asset_id": aid, "state": asset_obj.get("state")})

        def _upload_single_asset(art_item: ArtifactInfo) -> Dict[str, Any]:
            art_bytes = art_item.path.read_bytes()
            up_url = f"{upload_template}?name={urllib.parse.quote(art_item.filename)}"
            _, up_raw, _ = _http_request(
                "POST",
                up_url,
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {token}",
                    "X-GitHub-Api-Version": "2022-11-28",
                    "Content-Type": _artifact_mime_type(art_item.filename),
                    "Content-Length": str(len(art_bytes)),
                },
                body=art_bytes,
            )
            return json.loads(up_raw) if up_raw else {"name": art_item.filename, "state": "uploaded"}

        for art in upload_artifacts:
            remote_asset = remote_by_name.get(art.filename)
            local_rec = local_assets.get(art.filename)
            remote_state = str(remote_asset.get("state", "")) if remote_asset is not None else ""
            remote_size = (
                int(remote_asset["size"])
                if (remote_asset is not None and remote_asset.get("size") is not None)
                else -1
            )
            local_hash_ok = (local_rec is None) or (local_rec.get("sha256") == art.sha256)

            if (
                remote_asset is not None
                and remote_state == "uploaded"
                and remote_size == art.size_bytes
                and local_hash_ok
                and not force
            ):
                local_assets[art.filename] = {
                    "sha256": art.sha256,
                    "asset_id": remote_asset.get("id"),
                    "size_bytes": art.size_bytes,
                    "status": "uploaded",
                    "uploaded_at": (local_rec or {}).get("uploaded_at") or _utc_now_iso(),
                }
                uploaded_results.append(remote_asset)
                skipped_assets.append(art.filename)
                _save_step(f"skip_verified_asset:{art.filename}")
                continue

            if remote_asset is not None:
                _delete_remote_asset(remote_asset, art.filename)
                local_assets.pop(art.filename, None)
                _save_step(f"delete_orphan_asset:{art.filename}")

            try:
                up_obj = _upload_single_asset(art)
            except HttpStatusError as err:
                if err.status_code == 422 and "already_exists" in err.response_body.lower():
                    refreshed = _lookup_github_release()
                    ref_asset = next(
                        (
                            a
                            for a in ((refreshed or {}).get("assets") or [])
                            if isinstance(a, dict) and a.get("name") == art.filename
                        ),
                        None,
                    )
                    if ref_asset is None:
                        raise
                    ref_size = int(ref_asset["size"]) if ref_asset.get("size") is not None else -1
                    if ref_asset.get("state") == "uploaded" and ref_size == art.size_bytes and not force:
                        up_obj = ref_asset
                    else:
                        _delete_remote_asset(ref_asset, art.filename)
                        up_obj = _upload_single_asset(art)
                else:
                    raise

            local_assets[art.filename] = {
                "sha256": art.sha256,
                "asset_id": up_obj.get("id"),
                "size_bytes": art.size_bytes,
                "status": str(up_obj.get("state") or "uploaded"),
                "uploaded_at": _utc_now_iso(),
            }
            uploaded_results.append(up_obj)
            _save_step(f"upload_asset:{art.filename}")

        return {
            "http_status": status,
            "release": remote_release,
            "resumed": was_preexisting,
            "body_patched": body_patched,
            "skipped_assets": skipped_assets,
            "deleted_orphans": deleted_orphans,
            "asset": uploaded_results[0] if uploaded_results else {},
            "assets": uploaded_results,
        }

    if target == "bbb":
        client = bbb_publisher.BuiltByBitClient()
        rid = plan["_resource_id"]
        cp["resource_id"] = rid
        desired_body_sha = _sha256_text(
            json.dumps(
                {
                    "title": bundle.title,
                    "tag_line": bundle.tag_line,
                    "description": compiled.builtbybit_bbcode,
                },
                sort_keys=True,
                ensure_ascii=True,
            )
        )
        v1_already_synced = bool(
            cp.get("v1_listing_synced") and cp.get("body_sha256") == desired_body_sha and not force
        )
        if not v1_already_synced:
            try:
                upd = client.update_resource(
                    resource_id=rid,
                    title=bundle.title,
                    tag_line=bundle.tag_line,
                    description=compiled.builtbybit_bbcode,
                )
            except bbb_publisher.BuiltByBitApiError as err:
                if err.status_code == 403:
                    cp["status"] = "deferred_moderation"
                    cp["last_error"] = {
                        "step": "update_resource_v1",
                        "http_status": 403,
                        "code": "BBB-DEFERRED-MODERATION",
                        "message": str(err),
                        "occurred_at": _utc_now_iso(),
                    }
                    _save_step("update_resource_v1_deferred")
                    return {
                        "status": "deferred_moderation",
                        "http_status": 403,
                        "message": str(err),
                        "v1_listing_synced": False,
                    }
                raise
            cp["v1_listing_synced"] = True
            cp["body_synced"] = True
            cp["body_sha256"] = desired_body_sha
            cp["status"] = "in_progress"
            _save_step("update_resource_v1")
        else:
            upd = {"skipped": True, "reason": "v1_listing_already_synced"}

        v2_resp: Dict[str, Any] = {}
        if bundle.primary_artifact is not None:
            try:
                v2_resp = client.publish_update_v2(
                    resource_id=rid,
                    version_name=bundle.version,
                    artifact_path=bundle.primary_artifact.path,
                    post_update=True,
                    update_title=plan["_update_title"],
                    update_message=plan["_changelog_bbcode"],
                )
            except bbb_publisher.BuiltByBitApiError as err:
                if err.status_code == 403:
                    cp["status"] = "deferred_moderation"
                    cp["last_error"] = {
                        "step": "publish_update_v2",
                        "http_status": 403,
                        "code": "BBB-DEFERRED-MODERATION",
                        "message": str(err),
                        "occurred_at": _utc_now_iso(),
                    }
                    _save_step("update_resource_v1")
                    return {
                        "status": "deferred_moderation",
                        "http_status": 403,
                        "message": str(err),
                        "v1_listing_synced": True,
                        "update_v1": upd,
                    }
                raise
            art = bundle.primary_artifact
            release_id = v2_resp.get("version_id") or v2_resp.get("update_id") or bundle.version
            cp["release_created"] = True
            cp["release_id"] = release_id
            cp.setdefault("uploaded_assets", {})[art.filename] = {
                "sha256": art.sha256,
                "asset_id": release_id,
                "size_bytes": art.size_bytes,
                "status": "uploaded",
                "uploaded_at": _utc_now_iso(),
            }
            _save_step("publish_update_v2")
        return {
            "status": "published",
            "v1_listing_synced": True,
            "update_v1": upd,
            "update_v2": v2_resp,
        }

    raise ValueError(f"Unknown publish target: {target}")


def _build_plan_for_target(
    target: str,
    bundle: ReleaseBundle,
    compiled: CompiledBundle,
    *,
    dry_run: bool,
) -> Dict[str, Any]:
    if target == "modrinth":
        return _build_modrinth_plan(bundle, compiled, dry_run=dry_run)
    if target == "hangar":
        return _build_hangar_plan(bundle, compiled, dry_run=dry_run)
    if target == "curseforge":
        return _build_curseforge_plan(bundle, compiled, dry_run=dry_run)
    if target == "polymart":
        return _build_polymart_plan(bundle, compiled, dry_run=dry_run)
    if target == "github":
        return _build_github_plan(bundle, compiled, dry_run=dry_run)
    if target == "bbb":
        return _build_bbb_plan(bundle, compiled, dry_run=dry_run)
    raise ValueError(f"Unhandled target: {target}")


def _normalize_uploaded_assets(raw: Any) -> Dict[str, Dict[str, Any]]:
    if isinstance(raw, dict):
        out: Dict[str, Dict[str, Any]] = {}
        for name, rec in raw.items():
            if isinstance(rec, dict):
                out[str(name)] = dict(rec)
        return out
    if isinstance(raw, list):
        out = {}
        for rec in raw:
            if isinstance(rec, dict) and rec.get("name"):
                entry = dict(rec)
                name = str(entry.pop("name"))
                if "state" in entry and "status" not in entry:
                    entry["status"] = entry.pop("state")
                out[name] = entry
        return out
    return {}


def _normalize_target_state(entry: Any) -> Dict[str, Any]:
    if not isinstance(entry, dict):
        return {}
    norm = dict(entry)
    is_pub = norm.get("status") == "published"
    norm.setdefault("release_created", is_pub)
    norm.setdefault("release_id", None)
    norm.setdefault("upload_url", None)
    norm["uploaded_assets"] = _normalize_uploaded_assets(norm.get("uploaded_assets"))
    norm.setdefault("body_synced", is_pub)
    norm.setdefault("v1_listing_synced", bool(norm.get("body_synced", is_pub)))
    norm.setdefault("body_sha256", None)
    norm.setdefault("last_completed_step", None)
    norm.setdefault("last_error", None)
    norm.setdefault("attempts", 1 if norm.get("mode") == "live" else 0)
    return norm


def _load_publish_state(state_path: Path) -> Dict[str, Any]:
    if not state_path.is_file():
        return {}
    try:
        parsed = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            return {}
        raw_targets = parsed.get("targets")
        if isinstance(raw_targets, dict):
            parsed["targets"] = {
                str(k): _normalize_target_state(v) for k, v in raw_targets.items() if isinstance(v, dict)
            }
        return parsed
    except (OSError, json.JSONDecodeError):
        return {}


def _write_publish_state(state_path: Path, state: Dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, ensure_ascii=True) + "\n"
    tmp_path = state_path.with_name(f".{state_path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with tmp_path.open("w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, state_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _init_target_checkpoint(
    prev_entry: Optional[Dict[str, Any]],
    target: str,
    bundle: ReleaseBundle,
    primary_sha: Optional[str],
    plan: Dict[str, Any],
) -> Tuple[Dict[str, Any], bool]:
    now_ts = _utc_now_iso()
    same_artifact = (
        isinstance(prev_entry, dict)
        and prev_entry.get("mode") == "live"
        and prev_entry.get("version") == bundle.version
        and prev_entry.get("sha256") == primary_sha
    )
    if same_artifact and prev_entry is not None:
        norm = _normalize_target_state(prev_entry)
        checkpoint: Dict[str, Any] = {
            "mode": "live",
            "status": "in_progress",
            "version": bundle.version,
            "sha256": primary_sha,
            "release_created": bool(norm.get("release_created", False)),
            "release_id": norm.get("release_id"),
            "upload_url": norm.get("upload_url"),
            "uploaded_assets": _normalize_uploaded_assets(norm.get("uploaded_assets")),
            "body_synced": bool(norm.get("body_synced", False)),
            "v1_listing_synced": bool(norm.get("v1_listing_synced", False)),
            "body_sha256": norm.get("body_sha256"),
            "last_completed_step": norm.get("last_completed_step"),
            "last_error": norm.get("last_error"),
            "attempts": int(norm.get("attempts", 0)) + 1,
            "updated_at": now_ts,
        }
        for opt_key in ("tag_name", "repo", "project_id", "slug", "resource_id"):
            if norm.get(opt_key) is not None:
                checkpoint[opt_key] = norm[opt_key]
        has_prior_live_state = prev_entry.get("status") in (
            "in_progress",
            "failed",
            "deferred_moderation",
            "published",
        ) or bool(checkpoint["release_created"]) or bool(checkpoint["v1_listing_synced"])
        return checkpoint, has_prior_live_state

    checkpoint = {
        "mode": "live",
        "status": "in_progress",
        "version": bundle.version,
        "sha256": primary_sha,
        "release_created": False,
        "release_id": None,
        "upload_url": None,
        "uploaded_assets": {},
        "body_synced": False,
        "v1_listing_synced": False,
        "body_sha256": None,
        "last_completed_step": None,
        "last_error": None,
        "attempts": 1,
        "updated_at": now_ts,
    }
    if target == "github":
        checkpoint["repo"] = plan.get("_repo")
        checkpoint["tag_name"] = plan.get("tag_name")
    elif target == "modrinth":
        checkpoint["project_id"] = plan.get("_project_id")
    elif target == "hangar":
        checkpoint["slug"] = plan.get("_slug")
    elif target == "bbb":
        checkpoint["resource_id"] = plan.get("_resource_id")
    return checkpoint, False


def publish_bundle(
    bundle: ReleaseBundle,
    targets: Sequence[str],
    *,
    dry_run: bool,
    out_dir: Optional[Path] = None,
    force: bool = False,
    resume: bool = False,
) -> Tuple[Dict[str, Any], int]:
    normalized_targets: List[str] = []
    for raw_t in targets:
        key = raw_t.strip().lower()
        if not key:
            continue
        if key == "all":
            for t in ALL_TARGETS:
                if t not in normalized_targets:
                    normalized_targets.append(t)
            continue
        mapped = TARGET_ALIASES.get(key)
        if not mapped:
            raise ValueError(f"Unsupported publish target '{raw_t}'. Allowed: {', '.join(ALL_TARGETS)}")
        if mapped not in normalized_targets:
            normalized_targets.append(mapped)

    if not normalized_targets:
        raise ValueError(f"No publish targets specified. Allowed: {', '.join(ALL_TARGETS)} or all.")

    compiled = compile_bundle(bundle)
    dest_dir = (
        out_dir.resolve()
        if out_dir
        else (bundle.bundle_dir / (".publish_dryrun" if dry_run else ".publish_state"))
    )
    dest_dir.mkdir(parents=True, exist_ok=True)
    state_path = dest_dir / "publish_state.json"

    prev_state = _load_publish_state(state_path)
    prev_targets = prev_state.get("targets", {}) if isinstance(prev_state.get("targets"), dict) else {}
    primary_sha = bundle.primary_artifact.sha256 if bundle.primary_artifact else None
    upload_artifacts = _resolve_upload_artifacts(bundle)

    state: Dict[str, Any] = {
        "schema_version": PUBLISH_STATE_SCHEMA_VERSION,
        "bundle": str(bundle.bundle_dir),
        "product": bundle.name,
        "version": bundle.version,
        "primary_sha256": primary_sha,
        "artifacts": [a.filename for a in upload_artifacts],
        "mode": "dry-run" if dry_run else "live",
        "updated_at": _utc_now_iso(),
        "targets": dict(prev_targets),
    }

    # Build offline plans for every requested target before making any network calls.
    plans: Dict[str, Dict[str, Any]] = {}
    preflight_errors: Dict[str, List[Dict[str, Any]]] = {}
    already_published: set[str] = set()

    for target in normalized_targets:
        prev_entry = prev_targets.get(target)
        if (
            not dry_run
            and not force
            and isinstance(prev_entry, dict)
            and prev_entry.get("status") == "published"
            and prev_entry.get("mode") == "live"
            and prev_entry.get("version") == bundle.version
            and prev_entry.get("sha256") == primary_sha
            and bool(prev_entry.get("body_synced", True))
        ):
            already_published.add(target)
            continue

        plan = _build_plan_for_target(target, bundle, compiled, dry_run=True)
        plans[target] = plan

        t_errors: List[Dict[str, Any]] = list(plan["validation"]["errors"])
        if not dry_run:
            env_name = TARGET_TOKEN_ENV[target]
            if not os.environ.get(env_name, "").strip():
                t_errors.append(
                    asdict(
                        PolicyIssue(
                            "PREFLIGHT-MISSING-TOKEN",
                            "error",
                            f"Missing {env_name} environment variable required for live target '{target}'.",
                        )
                    )
                )
            if target == "curseforge" and int(plan["_project_id"]) <= 0:
                t_errors.append(
                    asdict(
                        PolicyIssue(
                            "CF-PROJECT-ID-UNSET",
                            "error",
                            "Missing curseforge_project_id in bundle metadata/publish.json for live publish.",
                        )
                    )
                )
            if target == "polymart" and not str(plan["_resource_id"]).strip():
                t_errors.append(
                    asdict(
                        PolicyIssue(
                            "POLYMART-RESOURCE-ID-UNSET",
                            "error",
                            "Missing polymart_resource_id in bundle metadata/publish.json for live publish.",
                        )
                    )
                )
        if t_errors:
            preflight_errors[target] = t_errors

    results: Dict[str, Any] = {}
    any_error = False

    if dry_run:
        for target in normalized_targets:
            plan = plans[target]
            public_manifest = _strip_internal_keys(plan)
            valid_ok = bool(public_manifest["validation"]["ok"])
            if not valid_ok:
                any_error = True
            manifest_path = dest_dir / f"dryrun_{target}.json"
            manifest_path.write_text(
                json.dumps(public_manifest, indent=2, ensure_ascii=True) + "\n",
                encoding="utf-8",
            )
            results[target] = {
                "ok": valid_ok,
                "status": "dryrun_ready" if valid_ok else "blocked_validation",
                "manifest_path": str(manifest_path),
                "error_count": public_manifest["validation"]["error_count"],
                "errors": public_manifest["validation"]["errors"],
            }
            if state["targets"].get(target, {}).get("status") != "published":
                state["targets"][target] = {
                    "mode": "dry-run",
                    "status": results[target]["status"],
                    "version": bundle.version,
                    "sha256": primary_sha,
                    "updated_at": state["updated_at"],
                }
        _write_publish_state(state_path, state)
    else:
        # Strict pre-flight gate: if any live target fails token/config/validation checks,
        # abort before executing any HTTP calls so no partial release occurs.
        if preflight_errors:
            any_error = True
            for target in normalized_targets:
                if target in already_published:
                    results[target] = {
                        "ok": True,
                        "status": "skipped_already_published",
                        "previous": prev_targets[target],
                    }
                    continue
                errs = preflight_errors.get(target, [])
                status_label = "preflight_failed" if errs else "aborted_preflight"
                results[target] = {
                    "ok": False,
                    "status": status_label,
                    "error_count": len(errs),
                    "errors": errs,
                }
                state["targets"][target] = {
                    "mode": "live",
                    "status": status_label,
                    "version": bundle.version,
                    "sha256": primary_sha,
                    "errors": errs,
                    "updated_at": state["updated_at"],
                }
            _write_publish_state(state_path, state)
        else:
            for target in normalized_targets:
                if target in already_published:
                    results[target] = {
                        "ok": True,
                        "status": "skipped_already_published",
                        "previous": prev_targets[target],
                    }
                    continue

                plan = plans[target]
                target_state, has_prior_live_state = _init_target_checkpoint(
                    prev_targets.get(target), target, bundle, primary_sha, plan
                )
                state["targets"][target] = target_state

                def _flush_state() -> None:
                    state["updated_at"] = _utc_now_iso()
                    _write_publish_state(state_path, state)

                try:
                    live_resp = _execute_live_target(
                        target,
                        plan,
                        bundle,
                        compiled,
                        checkpoint=target_state,
                        flush_checkpoint=_flush_state,
                        resume_probe=bool(resume or has_prior_live_state),
                        force=force,
                    )
                    now_ts = _utc_now_iso()
                    live_status = (
                        str(live_resp.get("status") or "published")
                        if isinstance(live_resp, dict)
                        else "published"
                    )
                    if live_status == "deferred_moderation":
                        any_error = True
                        msg = str(
                            live_resp.get("message")
                            or "BuiltByBit returned HTTP 403 (deferred moderation); retry required."
                        )
                        err_dict = {
                            "code": "BBB-DEFERRED-MODERATION",
                            "severity": "error",
                            "message": msg,
                        }
                        results[target] = {
                            "ok": False,
                            "status": "deferred_moderation",
                            "response": live_resp,
                            "error_count": 1,
                            "errors": [err_dict],
                        }
                        target_state["status"] = "deferred_moderation"
                        target_state["http_status"] = live_resp.get("http_status", 403)
                        target_state["message"] = msg
                        target_state["updated_at"] = now_ts
                    else:
                        results[target] = {"ok": True, "status": "published", "response": live_resp}
                        target_state["status"] = "published"
                        target_state["release_created"] = True
                        target_state["body_synced"] = True
                        target_state["last_error"] = None
                        target_state["artifacts"] = [a.filename for a in upload_artifacts]
                        target_state["updated_at"] = now_ts
                except PublishAbortError as exc:
                    any_error = True
                    now_ts = _utc_now_iso()
                    err_dict = {
                        "code": exc.code,
                        "severity": "error",
                        "message": str(exc),
                    }
                    results[target] = {
                        "ok": False,
                        "status": "failed",
                        "error": str(exc),
                        "error_count": 1,
                        "errors": [err_dict],
                    }
                    target_state["status"] = "failed"
                    target_state["error"] = str(exc)
                    target_state["last_error"] = {
                        "step": exc.step or target_state.get("last_completed_step") or "execute",
                        "http_status": exc.http_status,
                        "code": exc.code,
                        "message": str(exc),
                        "occurred_at": now_ts,
                    }
                    target_state["updated_at"] = now_ts
                except Exception as exc:
                    any_error = True
                    now_ts = _utc_now_iso()
                    err_dict = {
                        "code": "LIVE-EXECUTION-ERROR",
                        "severity": "error",
                        "message": str(exc),
                    }
                    results[target] = {
                        "ok": False,
                        "status": "failed",
                        "error": str(exc),
                        "error_count": 1,
                        "errors": [err_dict],
                    }
                    target_state["status"] = "failed"
                    target_state["error"] = str(exc)
                    target_state["last_error"] = {
                        "step": target_state.get("last_completed_step") or "execute",
                        "http_status": getattr(exc, "status_code", None),
                        "code": "LIVE-EXECUTION-ERROR",
                        "message": str(exc),
                        "occurred_at": now_ts,
                    }
                    target_state["updated_at"] = now_ts
                _flush_state()

    summary = {
        "bundle": str(bundle.bundle_dir),
        "product": bundle.name,
        "version": bundle.version,
        "mode": "dry-run" if dry_run else "live",
        "targets": normalized_targets,
        "preflight_ok": len(preflight_errors) == 0,
        "all_ok": not any_error,
        "state_path": str(state_path),
        "results": results,
    }
    if dry_run:
        summary_path = dest_dir / "dryrun_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        summary["summary_path"] = str(summary_path)

    return summary, (0 if not any_error else 1)


def verify_spigot_resource(
    resource_id: int | str,
    *,
    expected_version: Optional[str] = None,
    timeout: float = 15.0,
) -> Tuple[Dict[str, Any], int]:
    """Read-only verification against SpigotMC legacy update API and Spiget API v2."""
    rid = str(resource_id).strip()
    report: Dict[str, Any] = {
        "resource_id": rid,
        "expected_version": expected_version,
        "spigot_legacy_url": f"{SPIGOT_LEGACY_UPDATE_URL}?resource={rid}",
        "spiget_resource_url": f"{SPIGET_API_BASE}/resources/{rid}",
        "spiget_latest_url": f"{SPIGET_API_BASE}/resources/{rid}/versions/latest",
        "legacy_version": None,
        "spiget_resource": None,
        "spiget_latest_version": None,
        "errors": [],
    }

    try:
        status, raw, _ = _http_request("GET", report["spigot_legacy_url"], timeout=timeout, max_retries=1)
        if status == 200 and raw.strip():
            report["legacy_version"] = raw.strip()
    except Exception as exc:
        report["errors"].append(f"spigot_legacy: {exc}")

    try:
        status, raw, _ = _http_request(
            "GET",
            report["spiget_resource_url"],
            headers={"Accept": "application/json"},
            timeout=timeout,
            max_retries=1,
        )
        if status == 200 and raw.strip():
            parsed = json.loads(raw)
            report["spiget_resource"] = {
                "id": parsed.get("id"),
                "name": parsed.get("name"),
                "tag": parsed.get("tag"),
                "downloads": parsed.get("downloads"),
                "testedVersions": parsed.get("testedVersions"),
                "updateDate": parsed.get("updateDate"),
                "premium": parsed.get("premium"),
            }
    except Exception as exc:
        report["errors"].append(f"spiget_resource: {exc}")

    try:
        status, raw, _ = _http_request(
            "GET",
            report["spiget_latest_url"],
            headers={"Accept": "application/json"},
            timeout=timeout,
            max_retries=1,
        )
        if status == 200 and raw.strip():
            parsed = json.loads(raw)
            report["spiget_latest_version"] = {
                "id": parsed.get("id"),
                "name": parsed.get("name"),
                "releaseDate": parsed.get("releaseDate"),
            }
    except Exception as exc:
        report["errors"].append(f"spiget_latest: {exc}")

    live_version = report["legacy_version"] or (
        report["spiget_latest_version"]["name"] if isinstance(report["spiget_latest_version"], dict) else None
    )
    report["live_version"] = live_version

    if live_version is None:
        report["ok"] = False
        return report, 1
    if expected_version and live_version.lstrip("v") != expected_version.lstrip("v"):
        report["ok"] = False
        report["errors"].append(f"Version mismatch: expected '{expected_version}', live '{live_version}'.")
        return report, 1

    report["ok"] = True
    return report, 0


# ---------------------------------------------------------------------------
# Marketplace Listing SEO & Conversion Auditor (0-100) + Discord Announcer
# ---------------------------------------------------------------------------

BBCODE_IMG_RE = re.compile(r"\[IMG\](.*?)\[/IMG\]", re.IGNORECASE | re.DOTALL)
BBCODE_SPOILER_RE = re.compile(
    r"\[SPOILER(?:=[\"']?([^\]\"']+)[\"']?)?\](.*?)\[/SPOILER\]",
    re.IGNORECASE | re.DOTALL,
)
BBCODE_COUPON_RE = re.compile(
    r"(?:\b\d{4,8}-[A-Z0-9]{4,}\b|\bLAUNCH\d{2}\b|\b(?:promo|coupon|discount)\s+code\b)",
    re.IGNORECASE,
)
BBCODE_URL_RE = re.compile(r"\[URL(?:=[\"']?(https?://[^\]\"']+)[\"']?)?\]", re.IGNORECASE)
DISCORD_WEBHOOK_URL_RE = re.compile(
    r"^https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api(?:/v\d+)?/webhooks/\d+/[A-Za-z0-9._-]+(?:\?.*)?$"
)

_BBCODE_WRAPPER_ONLY_RE = re.compile(
    r"^(?:\s*\[/?(?:CENTER|LEFT|RIGHT|B|I|U|SIZE(?:=[^\]]+)?|COLOR(?:=[^\]]+)?|FONT(?:=[^\]]+)?|HR)\]\s*)+$",
    re.IGNORECASE,
)
_CLICKBAIT_PUNCT_RE = re.compile(r"[!?$]{2,}")


def _seo_grade(score: int) -> str:
    if score >= 95:
        return "A+"
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _is_all_caps_spam(text: str, min_alpha: int = 4) -> bool:
    alpha = [c for c in text if c.isalpha()]
    if len(alpha) < min_alpha:
        return False
    return (sum(1 for c in alpha if c.isupper()) / len(alpha)) >= 0.75


def _is_keyword_stuffed(words: Sequence[str]) -> bool:
    if len(words) < 3:
        return False
    lowered = [w.lower() for w in words]
    counts: Dict[str, int] = {}
    for tok in lowered:
        counts[tok] = counts.get(tok, 0) + 1
    max_rep = max(counts.values())
    unique_ratio = len(counts) / len(lowered)
    if max_rep >= 3:
        return True
    if max_rep >= 2 and unique_ratio < 0.75:
        return True
    return False


def _detect_duplicate_leading_cover(bbcode: str, cover_image: str) -> Tuple[bool, str]:
    """Scan past leading formatting wrappers like [CENTER] to inspect the first image line."""
    cover_name = Path(urllib.parse.urlparse(cover_image).path).name.lower() if cover_image else ""
    cover_raw = cover_image.strip().lower()

    for raw_line in bbcode.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if _BBCODE_WRAPPER_ONLY_RE.match(line):
            continue

        # Inspect the first substantive line for [IMG]...[/IMG] or Markdown ![...](...) image embeds.
        img_urls = [u.strip() for u in BBCODE_IMG_RE.findall(line) if u.strip()]
        if not img_urls:
            img_urls = [m.group(2).strip() for m in MD_IMAGE_RE.finditer(line)]
        if img_urls:
            for url in img_urls:
                lowered_url = url.lower()
                fname = Path(urllib.parse.urlparse(url).path).name.lower()
                if (
                    "_cover." in fname
                    or "_cover." in lowered_url
                    or (cover_name and (fname == cover_name or cover_name in lowered_url))
                    or (cover_raw and cover_raw in lowered_url)
                ):
                    return True, line[:120]
        # Only the leading hero media line counts as a duplicate Line-1 cover image.
        break
    return False, ""


def audit_seo_bundle(
    bundle_dir: str | Path,
    *,
    showcase_dir: Optional[str | Path] = None,
    source: str = "compiled",
) -> Dict[str, Any]:
    """Compute a quantitative 0-100 Marketplace Listing SEO & Conversion audit."""
    bundle = load_bundle(bundle_dir)
    bdir = bundle.bundle_dir
    local_showcase = Path(showcase_dir).resolve() if showcase_dir else DEFAULT_SHOWCASE_DIR
    compiled = compile_bundle(bundle, showcase_dir=local_showcase)

    bb_path = bdir / "listing.bbcode"
    legacy_drift = False
    if bb_path.is_file():
        legacy_bbcode = bb_path.read_text(encoding="utf-8", errors="replace")
        legacy_drift = legacy_bbcode.strip() != compiled.builtbybit_bbcode.strip()
    else:
        legacy_bbcode = ""

    if source == "bbcode" and bb_path.is_file():
        bbcode = legacy_bbcode
        bb_source = str(bb_path)
    else:
        bbcode = compiled.builtbybit_bbcode
        bb_source = "compiled_from_listing_md"

    checks: List[Dict[str, Any]] = []
    issues: List[Dict[str, Any]] = []

    def _record(
        check_id: str,
        label: str,
        earned: int,
        max_points: int,
        passed: bool,
        detail: str,
        severity: str = "warn",
    ) -> None:
        checks.append(
            {
                "id": check_id,
                "label": label,
                "earned": earned,
                "max_points": max_points,
                "passed": passed,
                "detail": detail,
            }
        )
        if not passed:
            issues.append(
                {
                    "code": check_id,
                    "severity": severity,
                    "message": detail,
                }
            )

    # 1. Title length (3..40 chars) [10 pts] & anti-spam keyword quality [5 pts]
    title = bundle.title.strip()
    title_len = len(title)
    title_len_ok = 3 <= title_len <= 40
    _record(
        "SEO-TITLE-LEN",
        "Title length 3..40 chars",
        10 if title_len_ok else (5 if 40 < title_len <= 50 else 0),
        10,
        title_len_ok,
        f"Title '{title}' is {title_len} chars (BuiltByBit bounds 3..40).",
        severity="error",
    )

    title_words = [w for w in re.findall(r"[A-Za-z0-9+]+", title) if len(w) >= 2]
    unique_title_words = {w.lower() for w in title_words}
    has_separator = ("|" in title) or (" - " in title)
    title_all_caps = _is_all_caps_spam(title, min_alpha=4)
    title_stuffed = _is_keyword_stuffed(title_words)
    title_clickbait = bool(_CLICKBAIT_PUNCT_RE.search(title))
    product_tokens = [tok.lower() for tok in re.findall(r"[A-Za-z0-9]+", bundle.name) if len(tok) >= 3]
    has_product_name = (
        bundle.name.lower() in title.lower()
        or (bool(product_tokens) and any(tok in title.lower() for tok in product_tokens))
    )

    spam_reasons: List[str] = []
    if title_all_caps:
        spam_reasons.append("ALL-CAPS shouting")
    if title_stuffed:
        spam_reasons.append("repeated-token keyword stuffing")
    if title_clickbait:
        spam_reasons.append("clickbait punctuation")

    if spam_reasons:
        kw_density_ok = False
        kw_pts = 0
        kw_severity = "error"
        kw_detail = f"Rejected spam title '{title}': {', '.join(spam_reasons)}."
    else:
        kw_density_ok = len(unique_title_words) >= 3 and has_separator and has_product_name
        kw_pts = 5 if kw_density_ok else (3 if len(unique_title_words) >= 3 else 0)
        kw_severity = "warn"
        kw_detail = (
            f"Title has {len(unique_title_words)} unique keywords, separator={has_separator}, "
            f"product_name_present={has_product_name}."
        )

    _record(
        "SEO-TITLE-KW",
        "Title keyword quality & anti-spam",
        kw_pts,
        5,
        kw_density_ok,
        kw_detail,
        severity=kw_severity,
    )

    # 2. Tagline length (10..100 chars) & anti-spam [5 pts]
    tagline = (bundle.tag_line or str(bundle.metadata.get("tagline") or "")).strip()
    tagline_len = len(tagline)
    tagline_words = [w for w in re.findall(r"[A-Za-z0-9+]+", tagline) if len(w) >= 2]
    tagline_spam_reasons: List[str] = []
    if _is_all_caps_spam(tagline, min_alpha=8):
        tagline_spam_reasons.append("ALL-CAPS shouting")
    if _CLICKBAIT_PUNCT_RE.search(tagline):
        tagline_spam_reasons.append("clickbait punctuation")
    if len(tagline_words) >= 4 and len({w.lower() for w in tagline_words}) / len(tagline_words) < 0.6:
        tagline_spam_reasons.append("keyword stuffing")

    tagline_bounds_ok = 10 <= tagline_len <= 100
    if tagline_spam_reasons:
        tagline_ok = False
        tagline_pts = 0
        tagline_sev = "error"
        tagline_detail = f"Rejected spam tagline: {', '.join(tagline_spam_reasons)}."
    else:
        tagline_ok = tagline_bounds_ok
        tagline_pts = 5 if tagline_ok else (2 if 10 <= tagline_len <= 120 else 0)
        tagline_sev = "warn"
        tagline_detail = f"Tagline length is {tagline_len} chars (target 10..100)."

    _record(
        "SEO-TAGLINE-LEN",
        "Tagline length 10..100 chars & anti-spam",
        tagline_pts,
        5,
        tagline_ok,
        tagline_detail,
        severity=tagline_sev,
    )

    # 3. Zero duplicate Line-1 cover PNG (scans past [CENTER] and layout wrappers) [6 pts]
    cover_name = str(bundle.metadata.get("cover_image") or "").strip()
    dup_cover, dup_line = _detect_duplicate_leading_cover(bbcode, cover_name)
    _record(
        "MEDIA-NO-DUP-COVER",
        "Zero duplicate Line-1 cover PNG",
        6 if not dup_cover else 0,
        6,
        not dup_cover,
        "Hero media is clean of duplicate cover image."
        if not dup_cover
        else f"Leading hero image duplicates cover image: {dup_line}",
        severity="error",
    )

    # 4. Zero raw Markdown backticks in BBCode [7 pts]
    bb_no_code = _strip_bbcode_code_blocks(bbcode)
    raw_backticks = bb_no_code.count("`")
    _record(
        "BBCODE-NO-BACKTICKS",
        "Zero raw Markdown backticks in BBCode",
        7 if raw_backticks == 0 else 0,
        7,
        raw_backticks == 0,
        "Zero raw Markdown backticks found."
        if raw_backticks == 0
        else f"Found {raw_backticks} raw backtick characters outside [CODE] blocks.",
        severity="error",
    )

    # 5. Zero coupon codes in BuiltByBit BBCode [7 pts]
    coupon_matches = BBCODE_COUPON_RE.findall(bbcode)
    _record(
        "BBCODE-NO-COUPONS",
        "Zero coupon codes in BBB BBCode",
        7 if not coupon_matches else 0,
        7,
        not coupon_matches,
        "Zero coupon codes in BuiltByBit BBCode."
        if not coupon_matches
        else f"Found coupon/promo match in BBCode: {coupon_matches[:3]}",
        severity="error",
    )

    # 6. BuiltByBit 5.2.1/5.2.2 DRM-Free & Dependencies disclosure [10 pts]
    bb_lower = bbcode.lower()
    has_521_522 = ("5.2.1" in bb_lower or "5.2.2" in bb_lower)
    has_drm_disclosure = ("drm-free" in bb_lower or "license key" in bb_lower or "no drm" in bb_lower)
    has_deps_section = ("dependenc" in bb_lower or "required server software" in bb_lower)
    url_count = len(BBCODE_URL_RE.findall(bbcode))
    bbb_52x_ok = has_521_522 and has_drm_disclosure and has_deps_section and url_count >= 2
    bbb_52x_pts = 0
    if has_drm_disclosure:
        bbb_52x_pts += 4
    if has_deps_section and url_count >= 2:
        bbb_52x_pts += 4
    if has_521_522:
        bbb_52x_pts += 2
    _record(
        "BBB-521-522-DISCLOSURE",
        "BuiltByBit 5.2.1/5.2.2 DRM-Free & Dependencies disclosure",
        bbb_52x_pts,
        10,
        bbb_52x_ok,
        f"5.2.1/5.2.2 ref={has_521_522}, drm_free={has_drm_disclosure}, deps={has_deps_section}, links={url_count}.",
        severity="error",
    )

    # 7. Spoilers: FAQ [5 pts], YAML Config Preview [5 pts], Friendly ToS [5 pts]
    spoilers = BBCODE_SPOILER_RE.findall(bbcode)
    spoiler_titles = [t.strip() for t, _ in spoilers]

    has_faq_spoiler = any(("faq" in t.lower() or "frequently asked" in t.lower()) for t, _ in spoilers)
    _record(
        "CONV-SPOILER-FAQ",
        "FAQ spoiler present",
        5 if has_faq_spoiler else 0,
        5,
        has_faq_spoiler,
        "FAQ spoiler verified." if has_faq_spoiler else "Missing [SPOILER] section for FAQ.",
    )

    has_yaml_spoiler = any(
        (("yaml" in t.lower() or "config" in t.lower()) and ("[code=yaml]" in body.lower() or ":" in body))
        for t, body in spoilers
    )
    _record(
        "CONV-SPOILER-YAML",
        "YAML Config Preview spoiler present",
        5 if has_yaml_spoiler else 0,
        5,
        has_yaml_spoiler,
        "YAML Config Preview spoiler verified."
        if has_yaml_spoiler
        else "Missing [SPOILER] with YAML config preview.",
    )

    has_tos_spoiler = any(
        ("terms of service" in t.lower() or "refund" in t.lower() or "tos" in t.lower())
        for t, _ in spoilers
    )
    _record(
        "CONV-SPOILER-TOS",
        "Friendly Terms of Service spoiler present",
        5 if has_tos_spoiler else 0,
        5,
        has_tos_spoiler,
        "Friendly ToS/Refund spoiler verified."
        if has_tos_spoiler
        else "Missing [SPOILER] for Terms of Service / Refund Policy.",
    )

    # 8. Referenced showcase WebP/PNG file sizes (<= 1.85 MB proxy-safe check) [15 pts]
    img_urls = [u.strip() for u in BBCODE_IMG_RE.findall(bbcode) if u.strip()]
    media_audit: List[Dict[str, Any]] = []
    oversized_media: List[str] = []
    missing_local_media: List[str] = []
    checked_local_count = 0

    for url in img_urls:
        parsed_url = urllib.parse.urlparse(url)
        fname = Path(parsed_url.path).name
        candidate = None
        if local_showcase.is_dir() and (local_showcase / fname).is_file():
            candidate = local_showcase / fname
        elif (bdir / fname).is_file():
            candidate = bdir / fname

        if candidate is not None:
            checked_local_count += 1
            sz = candidate.stat().st_size
            mb = round(sz / (1024 * 1024), 3)
            proxy_ok = sz <= PROXY_SAFE_MAX_BYTES
            media_audit.append(
                {
                    "url": url,
                    "filename": fname,
                    "local_path": str(candidate),
                    "size_bytes": sz,
                    "size_mb": mb,
                    "proxy_safe": proxy_ok,
                }
            )
            if not proxy_ok:
                oversized_media.append(f"{fname} ({mb} MB > 1.85 MB)")
        else:
            missing_local_media.append(fname)
            media_audit.append(
                {
                    "url": url,
                    "filename": fname,
                    "local_path": None,
                    "size_bytes": None,
                    "size_mb": None,
                    "proxy_safe": None,
                }
            )

    media_ok = len(img_urls) >= 2 and len(oversized_media) == 0 and len(missing_local_media) == 0
    media_pts = 0
    if len(img_urls) > 0:
        if len(img_urls) >= 2:
            media_pts += 5
        elif len(img_urls) == 1:
            media_pts += 2
        if len(oversized_media) == 0 and checked_local_count > 0:
            media_pts += 10
        elif len(oversized_media) == 0:
            media_pts += 6
        else:
            media_pts += max(0, 10 - 3 * len(oversized_media))
        if missing_local_media and media_pts > 12:
            media_pts -= min(3, len(missing_local_media))

    _record(
        "MEDIA-PROXY-WEIGHT",
        "Showcase WebP/PNG proxy-safe <= 1.85 MB",
        media_pts,
        15,
        media_ok,
        (
            f"Checked {checked_local_count}/{len(img_urls)} showcase assets; oversized={len(oversized_media)}, "
            f"missing_local={len(missing_local_media)}"
            + (f" ({', '.join(oversized_media[:3])})" if oversized_media else "")
            + "."
        ),
        severity="error" if (oversized_media or len(img_urls) == 0) else "warn",
    )

    # 9. Zero AI Footprint via omni_lint.py [15 pts]
    lint_violations: List[Dict[str, Any]] = []
    for fname, content in (
        ("builtbybit.bbcode", bbcode),
        ("listing.md", bundle.listing_md),
        ("metadata.json", json.dumps(bundle.metadata, indent=2, ensure_ascii=False)),
    ):
        for v in omni_lint.lint_text(content, str(bdir / fname)):
            lint_violations.append(
                {
                    "file": fname,
                    "line": v.line,
                    "rule_id": v.rule_id,
                    "message": v.message,
                }
            )
    lint_ok = len(lint_violations) == 0
    lint_pts = 15 if lint_ok else max(0, 15 - 3 * len(lint_violations))
    _record(
        "LINT-ZERO-AI-FOOTPRINT",
        "Zero AI Footprint (omni_lint.py)",
        lint_pts,
        15,
        lint_ok,
        "0 omni_lint violations across builtbybit.bbcode, listing.md, and metadata.json."
        if lint_ok
        else f"Found {len(lint_violations)} omni_lint violations.",
        severity="error",
    )

    # 10. Hangar policy guard pre-check against compiled Hangar-sanitized body [5 pts]
    hangar_issues = compiled.issues.get("hangar", [])
    hangar_eligible = bundle.price <= 0.0
    is_setup = _is_server_setup(bundle)
    exempt_hangar_codes: set[str] = set()
    if not hangar_eligible:
        exempt_hangar_codes.add("HANGAR-PAYWALL-PRICE")
        if is_setup:
            exempt_hangar_codes.update({"HANGAR-FILE-SIZE", "HANGAR-TOTAL-SIZE"})
    relevant_hangar_errors = [
        i
        for i in hangar_issues
        if i.severity == "error" and i.code not in exempt_hangar_codes
    ]
    hangar_ok = len(relevant_hangar_errors) == 0
    _record(
        "HANGAR-POLICY-GUARD",
        "Hangar policy guard pre-check (compiled hangar.md)",
        5 if hangar_ok else 2,
        5,
        hangar_ok,
        f"hangar_eligible={hangar_eligible}, is_setup={is_setup}, blocking_errors={len(relevant_hangar_errors)}.",
    )

    total_score = sum(c["earned"] for c in checks)
    max_score = sum(c["max_points"] for c in checks)
    return {
        "bundle": bdir.name,
        "bundle_dir": str(bdir),
        "bbcode_source": bb_source,
        "legacy_listing_bbcode_drift": legacy_drift,
        "product": bundle.name,
        "title": title,
        "version": bundle.version,
        "price": bundle.price,
        "score": total_score,
        "max_score": max_score,
        "grade": _seo_grade(total_score),
        "passed": total_score >= 85 and all(i["severity"] != "error" for i in issues),
        "checks": checks,
        "spoiler_titles": spoiler_titles,
        "media_summary": {
            "total_images": len(img_urls),
            "checked_local": checked_local_count,
            "oversized_count": len(oversized_media),
            "missing_local_count": len(missing_local_media),
            "max_proxy_bytes": PROXY_SAFE_MAX_BYTES,
            "assets": media_audit,
        },
        "lint_violation_count": len(lint_violations),
        "lint_violations": lint_violations,
        "hangar_eligible": hangar_eligible,
        "hangar_issues": [asdict(i) for i in hangar_issues],
        "issues": issues,
    }


def _parse_discord_429_wait(headers: Any, err_body: str, attempt: int) -> float:
    """Compute wait duration in seconds from Discord 429 headers or JSON body."""
    wait_sec = 1.5 * (attempt + 1)
    try:
        parsed = json.loads(err_body)
        if isinstance(parsed, dict) and "retry_after" in parsed:
            val = float(parsed["retry_after"])
            return min(max((val / 1000.0) if val > 60.0 else val, 0.25), 30.0)
    except (ValueError, TypeError):
        pass

    if headers:
        for hdr_name in ("X-RateLimit-Reset-After", "Retry-After"):
            raw = headers.get(hdr_name)
            if raw:
                try:
                    val = float(raw)
                    return min(max((val / 1000.0) if val > 60.0 else val, 0.25), 30.0)
                except ValueError:
                    continue
    return min(max(wait_sec, 0.5), 30.0)


def _post_discord_webhook(
    webhook_url: str,
    payload: Dict[str, Any],
    *,
    timeout: float = 20.0,
    max_retries: int = 3,
) -> Dict[str, Any]:
    """POST JSON payload to a Discord Webhook with full HTTP 429 Retry-After handling."""
    if not DISCORD_WEBHOOK_URL_RE.match(webhook_url):
        raise ValueError("Invalid Discord webhook URL format. Expected https://discord.com/api/webhooks/<id>/<token>.")

    body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
    headers = {
        "User-Agent": HTTP_USER_AGENT,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    retries_performed = 0
    attempt = 0
    while True:
        req = urllib.request.Request(webhook_url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return {
                    "ok": resp.status in (200, 204),
                    "http_status": resp.status,
                    "retries": retries_performed,
                    "response_excerpt": raw[:300],
                }
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                wait_sec = _parse_discord_429_wait(err.headers, err_body, attempt)
                time.sleep(wait_sec)
                attempt += 1
                retries_performed += 1
                continue
            raise RuntimeError(f"Discord Webhook HTTP {err.code}: {err_body[:400]}") from err


def build_discord_announcement(
    bundle: ReleaseBundle,
    *,
    coupon: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Build a <= 6,000 char Discord release embed with optional Discord-only launch coupon."""
    payload, base_issues = _compile_discord_embed(bundle, run_lint=False)
    issues: List[PolicyIssue] = [i for i in base_issues if i.code != "DISCORD-CHAR-LIMIT"]
    embed = payload["embeds"][0]

    # Attach showcase image when cover_image is declared in metadata, preserving absolute URLs.
    cover_image = str(bundle.metadata.get("cover_image") or "").strip()
    if cover_image:
        if re.match(r"^https?://", cover_image, re.IGNORECASE):
            embed["image"] = {"url": cover_image}
        else:
            embed["image"] = {"url": f"https://omnisamp.github.io/showcase/{cover_image.lstrip('/')}"}

    coupon_clean = coupon.strip() if coupon else ""
    if coupon_clean:
        if len(embed["fields"]) >= DISCORD_MAX_FIELDS:
            embed["fields"] = embed["fields"][: DISCORD_MAX_FIELDS - 1]
        embed["fields"].insert(
            1,
            {
                "name": "Launch Coupon (Discord Exclusive)",
                "value": _truncate_markdown_safe(
                    f"Use code `{coupon_clean}` at checkout on BuiltByBit.",
                    DISCORD_MAX_FIELD_VALUE,
                ),
                "inline": False,
            },
        )

    # Auto-budget after optional coupon injection so embeds always fit <= 6,000 chars cleanly.
    auto_trimmed = _auto_budget_discord_embed(embed, DISCORD_MAX_TOTAL_CHARS)
    total_chars = sum(_discord_embed_char_count(e) for e in payload["embeds"])
    if total_chars > DISCORD_MAX_TOTAL_CHARS:
        issues.append(
            PolicyIssue(
                "DISCORD-CHAR-LIMIT",
                "error",
                f"Discord embed total characters {total_chars} exceeds {DISCORD_MAX_TOTAL_CHARS}.",
            )
        )

    # Verify the coupon does not leak into the bundle's BuiltByBit listing (compiled or legacy).
    bbb_coupon_leak = False
    if coupon_clean:
        needle = coupon_clean.lower()
        compiled_bb = compile_bundle(bundle).builtbybit_bbcode
        bb_path = bundle.bundle_dir / "listing.bbcode"
        legacy_bb = bb_path.read_text(encoding="utf-8", errors="replace") if bb_path.is_file() else ""
        if needle in compiled_bb.lower() or needle in legacy_bb.lower():
            bbb_coupon_leak = True
            issues.append(
                PolicyIssue(
                    "DISCORD-COUPON-LEAK",
                    "error",
                    f"Coupon '{coupon_clean}' must only appear in Discord announcements, not in BuiltByBit listings.",
                )
            )

    serialized = json.dumps(payload, indent=2, ensure_ascii=True)
    lint_viols = omni_lint.lint_text(serialized, "discord_announcement.json")
    for viol in lint_viols:
        issues.append(PolicyIssue(viol.rule_id, "error", f"line {viol.line}: {viol.message}"))

    deduped_issues = _dedupe_policy_issues(issues)
    ok = all(i.severity != "error" for i in deduped_issues)
    meta = {
        "ok": ok,
        "bundle": bundle.bundle_dir.name,
        "product": bundle.name,
        "version": bundle.version,
        "total_chars": total_chars,
        "max_chars": DISCORD_MAX_TOTAL_CHARS,
        "within_char_limit": total_chars <= DISCORD_MAX_TOTAL_CHARS,
        "auto_trimmed": auto_trimmed,
        "field_count": len(embed["fields"]),
        "max_fields": DISCORD_MAX_FIELDS,
        "coupon_included": bool(coupon_clean),
        "coupon_code": coupon_clean or None,
        "bbb_coupon_leak": bbb_coupon_leak,
        "lint_violations": len(lint_viols),
        "retry_429_policy": {
            "handles_http_429": True,
            "reads_json_retry_after": True,
            "reads_header_x_ratelimit_reset_after": True,
            "reads_header_retry_after": True,
            "max_retries": 3,
            "max_backoff_seconds": 30.0,
        },
        "issues": [asdict(i) for i in deduped_issues],
    }
    return payload, meta


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_publish",
        description="Single-source marketplace compiler and multi-platform publisher for OmniSMP.",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output.")

    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    p_comp = subparsers.add_parser(
        "compile",
        help="Compile listing.md, metadata.json, and tags.json into platform-native outputs.",
    )
    p_comp.add_argument("--bundle", required=True, help="Path to release bundle directory.")
    p_comp.add_argument("--out", required=True, help="Output directory for compiled files.")
    p_comp.add_argument(
        "--strict-hangar",
        action="store_true",
        help="Fail compile with non-zero exit code when Hangar policy validation reports errors.",
    )
    p_comp.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    p_pub = subparsers.add_parser(
        "publish",
        help="Publish release bundle or emit schema-verified --dry-run HTTP manifests.",
    )
    p_pub.add_argument("--bundle", required=True, help="Path to release bundle directory.")
    p_pub.add_argument(
        "--targets",
        required=True,
        help="Comma-separated targets (modrinth,hangar,curseforge,polymart,github,bbb or all).",
    )
    p_pub.add_argument(
        "--dry-run",
        action="store_true",
        help="Write inspectable dryrun_<target>.json manifests without touching live tokens.",
    )
    p_pub.add_argument(
        "--force",
        action="store_true",
        help="Re-publish targets even if publish_state.json records this version/SHA-256 as published.",
    )
    p_pub.add_argument(
        "--resume",
        action="store_true",
        help="Probe remote releases/versions before creating new ones to resume statelessly without duplicates.",
    )
    p_pub.add_argument(
        "--out",
        help="Optional directory for dryrun_<target>.json manifests and publish_state.json.",
    )
    p_pub.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    p_sp = subparsers.add_parser(
        "verify-spigot",
        help="Read-only post-publish check via SpigotMC legacy update API and Spiget v2.",
    )
    p_sp.add_argument("--resource-id", required=True, help="SpigotMC numeric resource ID.")
    p_sp.add_argument("--expected-version", help="Optional expected version string to assert.")
    p_sp.add_argument("--timeout", type=float, default=15.0, help="HTTP request timeout in seconds.")
    p_sp.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    p_vh = subparsers.add_parser(
        "validate-hangar",
        help="Run strict Paper Hangar policy audit against compiled hangar.md or a raw Markdown file.",
    )
    p_vh.add_argument("--bundle", required=True, help="Path to release bundle directory.")
    p_vh.add_argument("--file", dest="markdown_file", help="Optional specific Markdown file to audit raw.")
    p_vh.add_argument("--raw", action="store_true", help="Audit raw listing.md instead of compiled hangar.md.")
    p_vh.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    p_seo = subparsers.add_parser(
        "audit-seo",
        help="Run quantitative 0-100 Marketplace Listing SEO & Conversion audit on a release bundle.",
    )
    p_seo.add_argument("--bundle", required=True, help="Path to release bundle directory.")
    p_seo.add_argument("--out", help="Optional output JSON report path.")
    p_seo.add_argument(
        "--showcase-dir",
        help="Optional local showcase assets directory (default: /root/omnisamp/wiki/site/showcase).",
    )
    p_seo.add_argument(
        "--source",
        choices=("compiled", "bbcode"),
        default="compiled",
        help="Listing source to audit (default: compiled single-source builtbybit.bbcode).",
    )
    p_seo.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    p_disc = subparsers.add_parser(
        "announce-discord",
        help="Build or post a Discord Webhook release announcement embed (with optional Discord-only coupon).",
    )
    p_disc.add_argument("--bundle", required=True, help="Path to release bundle directory.")
    p_disc.add_argument("--coupon", help="Optional Discord-exclusive launch coupon code.")
    p_disc.add_argument(
        "--webhook-env",
        default="DISCORD_WEBHOOK_URL",
        help="Environment variable holding the Discord Webhook URL (default: DISCORD_WEBHOOK_URL).",
    )
    p_disc.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and verify payload without sending an HTTP POST.",
    )
    p_disc.add_argument("--out", help="Optional output JSON file path for the announcement payload and report.")
    p_disc.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    use_json = bool(args.json or getattr(args, "sub_json", False))

    try:
        if args.subcommand == "compile":
            bundle = load_bundle(args.bundle)
            compiled = compile_bundle(bundle)
            written = write_compiled_outputs(compiled, Path(args.out).resolve())

            blocking_errors: List[str] = []
            for key, issue_list in compiled.issues.items():
                if key == "hangar" and not args.strict_hangar:
                    # Paid commercial bundles are ineligible for Hangar; policy issues remain in
                    # compile_report.json and are enforced under --strict-hangar or publish --targets hangar.
                    if bundle.price > 0:
                        continue
                    non_price_errs = [
                        i for i in issue_list if i.severity == "error" and i.code != "HANGAR-PAYWALL-PRICE"
                    ]
                    for err in non_price_errs:
                        blocking_errors.append(f"{key}:{err.code}: {err.message}")
                    continue
                for err in issue_list:
                    if err.severity == "error":
                        blocking_errors.append(f"{key}:{err.code}: {err.message}")

            payload = {
                "ok": len(blocking_errors) == 0,
                "bundle": str(bundle.bundle_dir),
                "out_dir": str(Path(args.out).resolve()),
                "files": written,
                "metrics": compiled.metrics,
                "sanitized_notes": compiled.sanitized_notes,
                "issues": {k: [asdict(i) for i in v] for k, v in compiled.issues.items()},
                "blocking_errors": blocking_errors,
            }
            if use_json:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
            else:
                status = "PASS" if payload["ok"] else "FAIL"
                print(
                    f"[omni_publish:compile] {status}: {bundle.name} v{bundle.version} -> {args.out} "
                    f"(files={len(written)}, blocking_errors={len(blocking_errors)})"
                )
                for note in compiled.sanitized_notes:
                    print(f"  [sanitize] {note}")
                for target_key, issue_list in compiled.issues.items():
                    for issue in issue_list:
                        print(f"  - [{target_key}:{issue.code}] ({issue.severity}) {issue.message}")
            return 0 if payload["ok"] else 1

        if args.subcommand == "publish":
            bundle = load_bundle(args.bundle)
            target_list = [t.strip() for t in args.targets.split(",") if t.strip()]
            out_dir = Path(args.out).resolve() if args.out else None
            summary, rc = publish_bundle(
                bundle,
                target_list,
                dry_run=bool(args.dry_run),
                out_dir=out_dir,
                force=bool(args.force),
                resume=bool(args.resume),
            )
            if use_json:
                print(json.dumps(summary, indent=2, ensure_ascii=True))
            else:
                status = "PASS" if summary["all_ok"] else "FAIL"
                print(
                    f"[omni_publish:publish] {status}: {bundle.name} v{bundle.version} "
                    f"mode={summary['mode']} targets={','.join(summary['targets'])}"
                )
                for tgt, res in summary["results"].items():
                    print(f"  - {tgt}: {res['status']} (ok={res['ok']})")
                    for err in res.get("errors", []):
                        print(f"      * [{err['code']}] {err['message']}")
            return rc

        if args.subcommand == "verify-spigot":
            report, rc = verify_spigot_resource(
                args.resource_id,
                expected_version=args.expected_version,
                timeout=args.timeout,
            )
            if use_json:
                print(json.dumps(report, indent=2, ensure_ascii=True))
            else:
                status = "PASS" if report["ok"] else "FAIL"
                print(
                    f"[omni_publish:verify-spigot] {status}: resource_id={report['resource_id']} "
                    f"live_version={report['live_version']}"
                )
                for err in report["errors"]:
                    print(f"  - {err}")
            return rc

        if args.subcommand == "validate-hangar":
            bundle = load_bundle(args.bundle)
            if args.markdown_file:
                md_path = Path(args.markdown_file).resolve()
                md_text = md_path.read_text(encoding="utf-8")
                label = str(md_path)
            elif args.raw:
                md_text = bundle.listing_md
                label = str(bundle.bundle_dir / "listing.md")
            else:
                md_text, _ = _compile_hangar_markdown(bundle)
                label = f"{bundle.bundle_dir / 'listing.md'} (compiled:hangar.md)"

            upload_artifacts = _resolve_upload_artifacts(bundle)
            total_art_bytes = sum(a.size_bytes for a in upload_artifacts) if upload_artifacts else None
            issues = validate_hangar_policy(
                md_text,
                slug=bundle.slug,
                version=bundle.version,
                short_description=bundle.tag_line,
                price=bundle.price,
                artifact_size_bytes=bundle.primary_artifact.size_bytes if bundle.primary_artifact else None,
                total_artifacts_bytes=total_art_bytes,
                changelog=bundle.changelog_md,
                file_label=label,
            )
            ok = all(i.severity != "error" for i in issues)
            payload = {
                "ok": ok,
                "bundle": str(bundle.bundle_dir),
                "file": label,
                "slug": bundle.slug,
                "external_links": _extract_external_page_links(md_text),
                "issues": [asdict(i) for i in issues],
            }
            if use_json:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
            else:
                status = "PASS" if ok else "FAIL"
                print(f"[omni_publish:validate-hangar] {status}: {label} (issues={len(issues)})")
                for issue in issues:
                    print(f"  - [{issue.code}] ({issue.severity}) {issue.message}")
            return 0 if ok else 1

        if args.subcommand == "audit-seo":
            report = audit_seo_bundle(
                args.bundle,
                showcase_dir=args.showcase_dir,
                source=args.source,
            )
            serialized = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
            if args.out:
                out_path = Path(args.out).resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            if use_json:
                print(serialized, end="")
            else:
                status = "PASS" if report["passed"] else "WARN"
                print(
                    f"[omni_publish:audit-seo] {status}: {report['product']} "
                    f"score={report['score']}/{report['max_score']} (grade={report['grade']}, "
                    f"images={report['media_summary']['checked_local']}/{report['media_summary']['total_images']}, "
                    f"lint_violations={report['lint_violation_count']})"
                )
                for iss in report["issues"]:
                    print(f"  - [{iss['code']}] ({iss['severity']}) {iss['message']}")
            return 0 if report["passed"] else 1

        if args.subcommand == "announce-discord":
            bundle = load_bundle(args.bundle)
            payload, meta = build_discord_announcement(bundle, coupon=args.coupon)
            delivery: Dict[str, Any]
            if args.dry_run:
                delivery = {
                    "mode": "dry-run",
                    "posted": False,
                    "webhook_env": args.webhook_env,
                    "webhook_env_present": bool(os.environ.get(args.webhook_env)),
                }
            else:
                if not meta["ok"]:
                    raise RuntimeError("Discord announcement failed validation; refusing to post.")
                webhook_url = os.environ.get(args.webhook_env, "").strip()
                if not webhook_url:
                    raise RuntimeError(f"Environment variable '{args.webhook_env}' is not set.")
                delivery = _post_discord_webhook(webhook_url, payload)
                delivery["mode"] = "live"
                delivery["posted"] = bool(delivery.get("ok"))

            result = {
                "ok": bool(meta["ok"]) and (True if args.dry_run else bool(delivery.get("ok"))),
                "validation": meta,
                "delivery": delivery,
                "payload": payload,
            }
            serialized = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
            if args.out:
                out_path = Path(args.out).resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            if use_json:
                print(serialized, end="")
            else:
                status = "PASS" if result["ok"] else "FAIL"
                print(
                    f"[omni_publish:announce-discord] {status}: {bundle.name} v{bundle.version} "
                    f"mode={delivery['mode']} chars={meta['total_chars']}/{meta['max_chars']} "
                    f"fields={meta['field_count']} coupon={meta['coupon_code'] or 'none'}"
                )
                for iss in meta["issues"]:
                    print(f"  - [{iss['code']}] ({iss['severity']}) {iss['message']}")
            return 0 if result["ok"] else 1

    except (FileNotFoundError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
