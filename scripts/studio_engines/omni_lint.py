#!/usr/bin/env python3
"""Source tree, Zero-AI-Footprint, localization, hardcoding, and clean-room setup auditor."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Collection, Iterable, List, Optional, Sequence
import zipfile

import yaml

DEFAULT_SCAN_EXTENSIONS: tuple[str, ...] = (
    ".java",
    ".kt",
    ".yml",
    ".yaml",
    ".md",
    ".html",
    ".json",
    ".gradle",
    ".kts",
)

SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".gradle",
        ".idea",
        ".kotlin",
        "__pycache__",
        "node_modules",
        ".pytest_cache",
        "quarantine",
        ".quarantine",
    }
)

DEFAULT_SETUP_ALLOWLIST: tuple[str, ...] = (
    "LuckPerms",
    "Vault",
    "PlaceholderAPI",
    "packetevents",
    "ViaVersion",
    "ViaBackwards",
    "WorldGuard",
    "WorldEdit",
    "FastAsyncWorldEdit",
    "FancyHolograms",
    "FancyNpcs",
    "DecentHolograms",
    "spark",
    "Geyser-Spigot",
    "floodgate",
)

VANILLA_PEARL_MASK_RE = re.compile(
    r"(?:thrown[_-]?)?ender[_\s-]?pearls?|pearlescent(?:[_\s-]?froglights?)?",
    re.IGNORECASE,
)

PEARL_BRAND_RE = re.compile(r"\b(?:is|get)?pearl[a-z0-9_-]*\b", re.IGNORECASE)

LEGACY_BRAND_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ledat", re.compile(r"(?i:(?<![a-z0-9])ledat[a-z0-9_]*)|LeDat[A-Za-z0-9_]*")),
    ("vylon", re.compile(r"(?i:(?<![a-z0-9])vylon[a-z0-9_]*)|VyLon[A-Za-z0-9_]*")),
    ("is7mc", re.compile(r"is7mc", re.IGNORECASE)),
    ("minerua", re.compile(r"(?i:(?<![a-z0-9])minerua[a-z0-9_]*)|MineRua[A-Za-z0-9_]*")),
    ("zonecluck", re.compile(r"zonecluck", re.IGNORECASE)),
    ("sieunhanngao", re.compile(r"sieunhanngao", re.IGNORECASE)),
    ("thanhviet", re.compile(r"thanhviet", re.IGNORECASE)),
    ("mineturtlevn", re.compile(r"(?<![a-z0-9])mineturtle(?:vn)?[a-z0-9_]*", re.IGNORECASE)),
)

VIETNAMESE_DIACRITIC_RE = re.compile(
    "["
    "\u00c0-\u00c3\u00c8-\u00ca\u00cc-\u00cd\u00d2-\u00d5\u00d9-\u00da\u00dd"
    "\u00e0-\u00e3\u00e8-\u00ea\u00ec-\u00ed\u00f2-\u00f5\u00f9-\u00fa\u00fd"
    "\u0102\u0103\u0110\u0111\u0128\u0129\u0168\u0169\u01a0\u01a1\u01af\u01b0"
    "\u1ea0-\u1ef9"
    "\u0300\u0301\u0302\u0303\u0306\u0309\u031b\u0323"
    "]"
)

VIETNAMESE_STRICT_RE = re.compile(
    "["
    "\u00c0\u00c2\u00c3\u00c8\u00ca\u00cc\u00d2\u00d4\u00d5\u00d9\u00dd"
    "\u00e0\u00e2\u00e3\u00e8\u00ea\u00ec\u00f2\u00f4\u00f5\u00f9\u00fd"
    "\u0102\u0103\u0110\u0111\u0128\u0129\u0168\u0169\u01a0\u01a1\u01af\u01b0"
    "\u1ea0-\u1ef9"
    "\u0300\u0301\u0302\u0303\u0306\u0309\u031b\u0323"
    "]"
)

VN_PAYMENT_RE = re.compile(
    r"(?i:(?<![a-z0-9])(?:payos|napthe|chuyenxu)[a-z0-9_]*)"
    r"|(?:PayOS|NapThe|ChuyenXu)[A-Za-z0-9_]*"
)

EM_DASH_RE = re.compile("\u2014")
EN_DASH_RE = re.compile("\u2013")
EMOJI_RE = re.compile("[\U0001f300-\U0001faff\u2600-\u27bf]")
DECORATIVE_BOX_RE = re.compile("[\u2500-\u259f]")

AI_CLICHE_RE = re.compile(
    r"\b(?:delve(?:s|d|ing)?|unleash(?:es|ed|ing)?|seamless(?:ly)?|game[- ]changer(?:s)?|testament|elevate\s+your)\b",
    re.IGNORECASE,
)

AI_META_COMMENT_RE = re.compile(
    r"(?:STAGING\s+ONLY|Generated\s+by\s+AI|Do\s+not\s+modify\s+this|Phase\s+\d+\s+addition)",
    re.IGNORECASE,
)

SECTION_SIGN_CHAR_RE = re.compile("\u00a7")
SECTION_SIGN_ESCAPE_RE = re.compile(r"\\u00[aA]7")
RAW_CREATE_INVENTORY_RE = re.compile(r"\b(?:Bukkit|getServer\(\)|server)\.createInventory\s*\(")
PACKAGE_DECL_RE = re.compile(r"^\s*package\s+([A-Za-z0-9_.]+)\s*;?", re.MULTILINE)

HASH_STEM_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^[0-9a-fA-F]{8,}$"),
    re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$"),
    re.compile(r"^[0-9a-fA-F]{16,}[-_].+$"),
)


@dataclass(frozen=True)
class LintViolation:
    file_path: str
    line: int
    column: int
    rule_id: str
    category: str
    message: str
    snippet: str


@dataclass(frozen=True)
class SetupJarFinding:
    jar_path: str
    jar_name: str
    plugin_name: Optional[str]
    main_class: Optional[str]
    allowed: bool
    reason_code: str
    message: str
    quarantined_to: Optional[str] = None


@dataclass(frozen=True)
class SetupAuditReport:
    setup_dir: str
    ok: bool
    checked_jars: int
    allowed_jars: List[SetupJarFinding]
    flagged_jars: List[SetupJarFinding]
    quarantined_jars: List[SetupJarFinding]


def _is_core_kit_test_fixture(file_path: str) -> bool:
    normalized = file_path.replace("\\", "/").lower()
    parts = [p for p in normalized.split("/") if p]
    if "omni-core-kit" not in parts:
        return False
    return any(p in {"test", "tests", "fixtures", "testfixtures"} for p in parts)


def _is_core_kit_router_source(file_path: str, declared_package: Optional[str]) -> bool:
    normalized = file_path.replace("\\", "/").lower()
    parts = [p for p in normalized.split("/") if p]
    if "omni-core-kit" in parts:
        return True
    if declared_package and (
        declared_package == "gg.omnisamp.core"
        or declared_package.startswith("gg.omnisamp.core.")
        or declared_package == "gg.omnisamp.corekit"
        or declared_package.startswith("gg.omnisamp.corekit.")
    ):
        return True
    return False


def _is_spanish_locale_file(file_path: str) -> bool:
    normalized = file_path.replace("\\", "/").lower()
    p = Path(normalized)
    if p.suffix not in {".yml", ".yaml"}:
        return False
    name = p.name
    if name in {"es.yml", "es.yaml", "es_es.yml", "es_es.yaml"}:
        return True
    if name.endswith(("-es.yml", "-es.yaml", "_es.yml", "_es.yaml")):
        return True
    parts = [part for part in normalized.split("/") if part]
    return "es" in parts[:-1]


def _mask_vanilla_pearls(line_text: str) -> str:
    return VANILLA_PEARL_MASK_RE.sub(lambda m: " " * len(m.group(0)), line_text)


def _trim_snippet(line_text: str, max_len: int = 120) -> str:
    stripped = line_text.strip()
    if len(stripped) <= max_len:
        return stripped
    return stripped[: max_len - 3] + "..."


def lint_text(text: str, file_path: str = "<memory>") -> List[LintViolation]:
    violations: List[LintViolation] = []
    suffix = Path(file_path).suffix.lower()
    is_jvm_source = suffix in {".java", ".kt"}

    declared_package: Optional[str] = None
    if is_jvm_source:
        pkg_match = PACKAGE_DECL_RE.search(text)
        if pkg_match:
            declared_package = pkg_match.group(1)

    skip_hardcode = is_jvm_source and _is_core_kit_test_fixture(file_path)
    allow_raw_inventory = is_jvm_source and _is_core_kit_router_source(file_path, declared_package)
    locale_pattern = VIETNAMESE_STRICT_RE if _is_spanish_locale_file(file_path) else VIETNAMESE_DIACRITIC_RE

    lines = text.splitlines()
    for line_idx, raw_line in enumerate(lines, start=1):
        snippet = _trim_snippet(raw_line)

        for brand_name, pattern in LEGACY_BRAND_PATTERNS:
            match = pattern.search(raw_line)
            if match:
                violations.append(
                    LintViolation(
                        file_path=file_path,
                        line=line_idx,
                        column=match.start() + 1,
                        rule_id="OMNI-BRAND-001",
                        category="legacy-brand",
                        message=f"Legacy brand/author identifier '{match.group(0)}' ({brand_name}) is forbidden.",
                        snippet=snippet,
                    )
                )

        masked_line = _mask_vanilla_pearls(raw_line)
        pearl_match = PEARL_BRAND_RE.search(masked_line)
        if pearl_match:
            actual_token = raw_line[pearl_match.start() : pearl_match.end()]
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=pearl_match.start() + 1,
                    rule_id="OMNI-BRAND-002",
                    category="legacy-brand",
                    message=f"Legacy Pearl brand/package token '{actual_token}' is forbidden.",
                    snippet=snippet,
                )
            )

        vn_char_match = locale_pattern.search(raw_line)
        if vn_char_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=vn_char_match.start() + 1,
                    rule_id="OMNI-LOCALE-001",
                    category="vietnamese",
                    message="Vietnamese diacritic character detected; non-English/Spanish localization is forbidden.",
                    snippet=snippet,
                )
            )

        vn_pay_match = VN_PAYMENT_RE.search(raw_line)
        if vn_pay_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=vn_pay_match.start() + 1,
                    rule_id="OMNI-LOCALE-002",
                    category="vn-payment",
                    message=f"Legacy Vietnam payment keyword '{vn_pay_match.group(0)}' is forbidden.",
                    snippet=snippet,
                )
            )

        em_match = EM_DASH_RE.search(raw_line)
        if em_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=em_match.start() + 1,
                    rule_id="OMNI-AI-001",
                    category="zero-ai-footprint",
                    message="Em-dash (U+2014) is forbidden by Zero AI Footprint Policy.",
                    snippet=snippet,
                )
            )

        en_match = EN_DASH_RE.search(raw_line)
        if en_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=en_match.start() + 1,
                    rule_id="OMNI-AI-002",
                    category="zero-ai-footprint",
                    message="En-dash (U+2013) is forbidden by Zero AI Footprint Policy.",
                    snippet=snippet,
                )
            )

        emoji_match = EMOJI_RE.search(raw_line)
        if emoji_match:
            codepoint = f"U+{ord(emoji_match.group(0)):04X}"
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=emoji_match.start() + 1,
                    rule_id="OMNI-AI-003",
                    category="zero-ai-footprint",
                    message=f"Emoji or dingbat symbol ({codepoint}) is forbidden by Zero AI Footprint Policy.",
                    snippet=snippet,
                )
            )

        box_match = DECORATIVE_BOX_RE.search(raw_line)
        if box_match:
            codepoint = f"U+{ord(box_match.group(0)):04X}"
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=box_match.start() + 1,
                    rule_id="OMNI-AI-004",
                    category="zero-ai-footprint",
                    message=f"Decorative box-drawing Unicode ({codepoint}) is forbidden by Zero AI Footprint Policy.",
                    snippet=snippet,
                )
            )

        cliche_match = AI_CLICHE_RE.search(raw_line)
        if cliche_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=cliche_match.start() + 1,
                    rule_id="OMNI-AI-005",
                    category="zero-ai-footprint",
                    message=f"Marketing cliche '{cliche_match.group(0)}' is forbidden.",
                    snippet=snippet,
                )
            )

        meta_match = AI_META_COMMENT_RE.search(raw_line)
        if meta_match:
            violations.append(
                LintViolation(
                    file_path=file_path,
                    line=line_idx,
                    column=meta_match.start() + 1,
                    rule_id="OMNI-AI-006",
                    category="zero-ai-footprint",
                    message=f"AI meta-comment '{meta_match.group(0)}' is forbidden.",
                    snippet=snippet,
                )
            )

        if is_jvm_source and not skip_hardcode:
            sec_char = SECTION_SIGN_CHAR_RE.search(raw_line)
            sec_esc = SECTION_SIGN_ESCAPE_RE.search(raw_line)
            sec_match = sec_char or sec_esc
            if sec_match:
                violations.append(
                    LintViolation(
                        file_path=file_path,
                        line=line_idx,
                        column=sec_match.start() + 1,
                        rule_id="OMNI-HARDCODE-001",
                        category="hardcoding",
                        message="Legacy section-sign color literal (U+00A7) in JVM source is forbidden; use config-driven MiniMessage.",
                        snippet=snippet,
                    )
                )

            if not allow_raw_inventory:
                inv_match = RAW_CREATE_INVENTORY_RE.search(raw_line)
                if inv_match:
                    violations.append(
                        LintViolation(
                            file_path=file_path,
                            line=line_idx,
                            column=inv_match.start() + 1,
                            rule_id="OMNI-HARDCODE-002",
                            category="hardcoding",
                            message="Raw Bukkit.createInventory call in feature package is forbidden; route via omni-core-kit Menu/Dialog routers.",
                            snippet=snippet,
                        )
                    )

    return violations


def lint_file(path: Path | str) -> List[LintViolation]:
    file_obj = Path(path)
    try:
        content = file_obj.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        content = file_obj.read_text(encoding="utf-8", errors="replace")
    return lint_text(content, str(file_obj))


def iter_scannable_files(
    target: Path,
    extensions: Collection[str] = DEFAULT_SCAN_EXTENSIONS,
) -> Iterable[Path]:
    normalized_exts = {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions}
    if target.is_file():
        yield target
        return

    for child in sorted(target.rglob("*")):
        if not child.is_file():
            continue
        rel_parts = child.relative_to(target).parts[:-1]
        if any(part in SKIP_DIR_NAMES for part in rel_parts):
            continue
        if child.suffix.lower() in normalized_exts:
            yield child


def lint_path(
    target: Path | str,
    extensions: Optional[Collection[str]] = None,
) -> List[LintViolation]:
    root = Path(target)
    if not root.exists():
        raise FileNotFoundError(f"Scan target does not exist: {root}")
    exts = tuple(extensions) if extensions is not None else DEFAULT_SCAN_EXTENSIONS
    all_violations: List[LintViolation] = []
    for file_obj in iter_scannable_files(root, exts):
        all_violations.extend(lint_file(file_obj))
    return all_violations


def is_hash_named_jar(jar_filename: str) -> bool:
    stem = Path(jar_filename).stem
    return any(pattern.match(stem) is not None for pattern in HASH_STEM_PATTERNS)


def _read_jar_descriptor(jar_path: Path) -> tuple[Optional[dict], Optional[str]]:
    try:
        with zipfile.ZipFile(jar_path, "r") as archive:
            names = set(archive.namelist())
            descriptor_name = None
            if "paper-plugin.yml" in names:
                descriptor_name = "paper-plugin.yml"
            elif "plugin.yml" in names:
                descriptor_name = "plugin.yml"
            if descriptor_name is None:
                return None, "Missing paper-plugin.yml or plugin.yml inside JAR."
            raw_yaml = archive.read(descriptor_name).decode("utf-8", errors="replace")
            parsed = yaml.safe_load(raw_yaml)
            if not isinstance(parsed, dict):
                return None, f"{descriptor_name} root is not a YAML mapping."
            return parsed, None
    except zipfile.BadZipFile:
        return None, "Corrupt or non-ZIP JAR file."
    except yaml.YAMLError as exc:
        return None, f"Invalid YAML in plugin descriptor: {exc}"


def _jar_has_legacy_entries(jar_path: Path) -> Optional[str]:
    try:
        with zipfile.ZipFile(jar_path, "r") as archive:
            for entry in archive.namelist():
                lower_entry = entry.lower()
                if lower_entry.startswith(("org/ledat/", "org/nexus/")) or "pearlstartupbanner" in lower_entry:
                    return entry
    except zipfile.BadZipFile:
        return None
    return None


def audit_setup(
    setup_dir: Path | str,
    allowlist: Optional[Collection[str]] = None,
    quarantine: bool = True,
    quarantine_dir: Optional[Path | str] = None,
) -> SetupAuditReport:
    setup_root = Path(setup_dir)
    if not setup_root.is_dir():
        raise FileNotFoundError(f"Setup directory does not exist: {setup_root}")

    plugins_dir = setup_root / "plugins"
    effective_allowlist = {
        name.strip().lower()
        for name in (allowlist if allowlist is not None else DEFAULT_SETUP_ALLOWLIST)
        if name.strip()
    }
    q_dir = Path(quarantine_dir) if quarantine_dir is not None else (setup_root / "quarantine")

    allowed_findings: List[SetupJarFinding] = []
    flagged_findings: List[SetupJarFinding] = []
    quarantined_findings: List[SetupJarFinding] = []

    if not plugins_dir.is_dir():
        return SetupAuditReport(
            setup_dir=str(setup_root),
            ok=True,
            checked_jars=0,
            allowed_jars=[],
            flagged_jars=[],
            quarantined_jars=[],
        )

    jar_files = sorted(p for p in plugins_dir.iterdir() if p.is_file() and p.suffix.lower() == ".jar")
    for jar_path in jar_files:
        jar_name = jar_path.name
        descriptor, err = _read_jar_descriptor(jar_path)
        plugin_name = str(descriptor.get("name", "")).strip() if descriptor else None
        main_class = str(descriptor.get("main", "")).strip() if descriptor else None
        plugin_name = plugin_name or None
        main_class = main_class or None

        allowed = False
        reason_code = "PROPRIETARY_OR_UNAPPROVED_JAR"
        message = ""

        if is_hash_named_jar(jar_name):
            reason_code = "HASH_NAMED_JAR"
            message = f"JAR '{jar_name}' uses an obfuscated/hash filename and is disallowed."
        elif err is not None:
            reason_code = "INVALID_PLUGIN_JAR"
            message = f"JAR '{jar_name}' failed descriptor inspection: {err}"
        elif not plugin_name or not main_class:
            reason_code = "INVALID_PLUGIN_JAR"
            message = f"JAR '{jar_name}' descriptor is missing required 'name' or 'main' field."
        else:
            legacy_entry = _jar_has_legacy_entries(jar_path)
            if legacy_entry is not None:
                reason_code = "LEGACY_BRAND_JAR"
                message = f"JAR '{jar_name}' contains forbidden legacy entry '{legacy_entry}'."
            elif plugin_name.startswith("Omni") and main_class.startswith("gg.omnisamp."):
                allowed = True
                reason_code = "ALLOWED_OMNI_PLUGIN"
                message = f"First-party OmniSMP plugin '{plugin_name}' ({main_class})."
            elif plugin_name.lower() in effective_allowlist:
                allowed = True
                reason_code = "ALLOWED_FREE_DEPENDENCY"
                message = f"Approved redistributable dependency '{plugin_name}'."
            else:
                reason_code = "PROPRIETARY_OR_UNAPPROVED_JAR"
                message = (
                    f"Third-party or unapproved plugin '{plugin_name}' (main='{main_class}') "
                    "is forbidden by clean-room packaging rules."
                )

        if allowed:
            allowed_findings.append(
                SetupJarFinding(
                    jar_path=str(jar_path),
                    jar_name=jar_name,
                    plugin_name=plugin_name,
                    main_class=main_class,
                    allowed=True,
                    reason_code=reason_code,
                    message=message,
                )
            )
        else:
            quarantined_target: Optional[str] = None
            if quarantine:
                q_dir.mkdir(parents=True, exist_ok=True)
                dest = q_dir / jar_name
                suffix_idx = 1
                while dest.exists():
                    dest = q_dir / f"{jar_path.stem}.{suffix_idx}{jar_path.suffix}"
                    suffix_idx += 1
                shutil.move(str(jar_path), str(dest))
                quarantined_target = str(dest)

            finding = SetupJarFinding(
                jar_path=str(jar_path),
                jar_name=jar_name,
                plugin_name=plugin_name,
                main_class=main_class,
                allowed=False,
                reason_code=reason_code,
                message=message,
                quarantined_to=quarantined_target,
            )
            flagged_findings.append(finding)
            if quarantined_target is not None:
                quarantined_findings.append(finding)

    return SetupAuditReport(
        setup_dir=str(setup_root),
        ok=len(flagged_findings) == 0,
        checked_jars=len(jar_files),
        allowed_jars=allowed_findings,
        flagged_jars=flagged_findings,
        quarantined_jars=quarantined_findings,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_lint",
        description="Audit OmniSMP source trees and server setups for clean-room, localization, and Zero-AI-Footprint compliance.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Source files or directories to scan.",
    )
    parser.add_argument(
        "--audit-setup",
        dest="audit_setup_dir",
        metavar="SETUP_DIR",
        help="Inspect plugins/*.jar inside a Minecraft server setup directory and quarantine unapproved JARs.",
    )
    parser.add_argument(
        "--allowlist",
        help="Comma-separated list of allowed redistributable plugin names (overrides default allowlist).",
    )
    parser.add_argument(
        "--allow-plugin",
        action="append",
        default=[],
        help="Additional plugin name to allow alongside the active allowlist (repeatable).",
    )
    parser.add_argument(
        "--no-quarantine",
        action="store_true",
        help="Report disallowed setup JARs without moving them into the quarantine directory.",
    )
    parser.add_argument(
        "--quarantine-dir",
        help="Custom directory where disallowed setup JARs are moved.",
    )
    parser.add_argument(
        "--extensions",
        help="Comma-separated file extensions to scan (default: .java,.kt,.yml,.yaml,.md,.html,.json,.gradle,.kts).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON report.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if not args.paths and not args.audit_setup_dir:
        parser.error("Provide at least one path to scan or --audit-setup <setup_dir>.")

    extensions: Optional[List[str]] = None
    if args.extensions:
        extensions = [item.strip() for item in args.extensions.split(",") if item.strip()]

    all_violations: List[LintViolation] = []
    scanned_targets: List[str] = []

    try:
        for raw_target in args.paths:
            scanned_targets.append(raw_target)
            all_violations.extend(lint_path(raw_target, extensions=extensions))

        setup_report: Optional[SetupAuditReport] = None
        if args.audit_setup_dir:
            base_allowlist = (
                [p.strip() for p in args.allowlist.split(",") if p.strip()]
                if args.allowlist is not None
                else list(DEFAULT_SETUP_ALLOWLIST)
            )
            base_allowlist.extend(args.allow_plugin)
            setup_report = audit_setup(
                args.audit_setup_dir,
                allowlist=base_allowlist,
                quarantine=not args.no_quarantine,
                quarantine_dir=args.quarantine_dir,
            )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    ok = len(all_violations) == 0 and (setup_report is None or setup_report.ok)

    if args.json:
        payload = {
            "ok": ok,
            "targets": scanned_targets,
            "violation_count": len(all_violations),
            "violations": [asdict(v) for v in all_violations],
            "setup_audit": asdict(setup_report) if setup_report is not None else None,
        }
        print(json.dumps(payload, indent=2))
    else:
        for v in all_violations:
            print(f"{v.file_path}:{v.line}:{v.column}: [{v.rule_id}] ({v.category}) {v.message}")
            if v.snippet:
                print(f"    {v.snippet}")
        if scanned_targets:
            status = "PASS" if len(all_violations) == 0 else "FAIL"
            print(f"[omni_lint] {status}: {len(all_violations)} violation(s) across {len(scanned_targets)} target(s).")
        if setup_report is not None:
            s_status = "PASS" if setup_report.ok else "FAIL"
            print(
                f"[omni_lint:setup] {s_status}: checked={setup_report.checked_jars} "
                f"allowed={len(setup_report.allowed_jars)} "
                f"flagged={len(setup_report.flagged_jars)} "
                f"quarantined={len(setup_report.quarantined_jars)}"
            )
            for finding in setup_report.flagged_jars:
                q_suffix = f" -> quarantined to {finding.quarantined_to}" if finding.quarantined_to else ""
                print(f"  - [{finding.reason_code}] {finding.jar_name}: {finding.message}{q_suffix}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
