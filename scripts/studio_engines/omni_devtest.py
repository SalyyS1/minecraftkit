#!/usr/bin/env python3
"""Static JVM bytecode, packaging, descriptor auditor and test scaffold generator for Minecraft plugins and mods."""

from __future__ import annotations

import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
import difflib
import fnmatch
import functools
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
import zipfile
import zlib

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    import omni_lint  # type: ignore
except ImportError:  # pragma: no cover
    omni_lint = None


TOOL_NAME = "omni-devtest"
TOOL_VERSION = "3.0.0"
SARIF_SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
MRJAR_PREFIX_RE = re.compile(r"^META-INF/versions/\d+/")
JAR_VERSION_SUFFIX_RE = re.compile(
    r"-[vV]?\d+(?:\.\d+)*(?:[-+._][A-Za-z0-9._-]+)?$"
)
TRAILING_LINE_RE = re.compile(r":(\d+)$")

SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".gradle",
        ".idea",
        "__pycache__",
        "quarantine",
        ".quarantine",
    }
)


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    name: str
    category: str
    default_severity: str
    short_description: str
    remediation: str
    tags: Tuple[str, ...]


RULE_CATALOG: Dict[str, RuleSpec] = {
    "FOLIA-001": RuleSpec(
        rule_id="FOLIA-001",
        name="FoliaLegacyBukkitSchedulerLookup",
        category="folia",
        default_severity="ERROR",
        short_description="Direct Bukkit.getScheduler() or Server.getScheduler() call throws UnsupportedOperationException on Folia.",
        remediation="Replace with RegionScheduler, EntityScheduler, GlobalRegionScheduler, AsyncScheduler, or a verified Folia/Paper dispatcher.",
        tags=("folia", "threading", "scheduler"),
    ),
    "FOLIA-002": RuleSpec(
        rule_id="FOLIA-002",
        name="FoliaLegacyBukkitSchedulerDispatch",
        category="folia",
        default_severity="ERROR",
        short_description="Direct BukkitScheduler or BukkitRunnable scheduling is incompatible with Folia regionized multithreading.",
        remediation="Migrate scheduled tasks to RegionScheduler, EntityScheduler, GlobalRegionScheduler, or AsyncScheduler.",
        tags=("folia", "threading", "scheduler"),
    ),
    "FOLIA-003": RuleSpec(
        rule_id="FOLIA-003",
        name="FoliaSynchronousEntityTeleport",
        category="folia",
        default_severity="ERROR",
        short_description="Synchronous Entity.teleport() throws UnsupportedOperationException on Folia.",
        remediation="Use Entity.teleportAsync(Location) or Entity.teleportAsync(Location, TeleportCause).",
        tags=("folia", "threading", "teleport"),
    ),
    "FOLIA-004": RuleSpec(
        rule_id="FOLIA-004",
        name="FoliaGlobalScoreboardApi",
        category="folia",
        default_severity="ERROR",
        short_description="Bukkit global ScoreboardManager and Player.setScoreboard are unsupported on Folia.",
        remediation="Use packet-based per-player scoreboards via PacketEvents or FastBoard.",
        tags=("folia", "scoreboard"),
    ),
    "FOLIA-005": RuleSpec(
        rule_id="FOLIA-005",
        name="FoliaLegacyAsyncPlayerChatEvent",
        category="folia",
        default_severity="WARN",
        short_description="Legacy AsyncPlayerChatEvent usage detected; mutating world or entity state inside it breaks Folia thread ownership.",
        remediation="Migrate to Paper AsyncChatEvent and dispatch entity or world mutations via EntityScheduler or RegionScheduler.",
        tags=("folia", "events", "chat"),
    ),
    "FOLIA-006": RuleSpec(
        rule_id="FOLIA-006",
        name="FoliaCrossRegionWorldOrEntityAccess",
        category="folia",
        default_severity="WARN",
        short_description="World, chunk, or block access detected inside an async, global, or packet context without region ownership guard.",
        remediation="Dispatch via Bukkit.getRegionScheduler().execute(...) or verify Bukkit.isOwnedByCurrentRegion(location).",
        tags=("folia", "threading", "region"),
    ),
    "FOLIA-007": RuleSpec(
        rule_id="FOLIA-007",
        name="FoliaBlockingOfflinePlayerLookup",
        category="folia",
        default_severity="ERROR",
        short_description="Bukkit.getOfflinePlayer(String) performs blocking profile resolution on the calling thread.",
        remediation="Use Bukkit.getOfflinePlayerIfCached(String) or run profile resolution on AsyncScheduler.",
        tags=("folia", "io", "blocking"),
    ),
    "FOLIA-008": RuleSpec(
        rule_id="FOLIA-008",
        name="FoliaNonRegionGetCurrentTick",
        category="folia",
        default_severity="ERROR",
        short_description="Bukkit.getCurrentTick() or Server.getCurrentTick() called from a Folia GlobalRegionScheduler or AsyncScheduler context throws IllegalStateException: No currently ticking region.",
        remediation="Track ticks with an AtomicLong counter inside GlobalRegionScheduler or move the call onto a RegionScheduler/EntityScheduler task.",
        tags=("folia", "threading", "region"),
    ),
    "IO-001": RuleSpec(
        rule_id="IO-001",
        name="SyncThreadJdbcExecution",
        category="io",
        default_severity="ERROR",
        short_description="Blocking JDBC/SQLite database call executed directly inside an event handler, command, or Netty packet listener.",
        remediation="Move all JDBC calls to AsyncScheduler or a single-writer executor and hop back via EntityScheduler or RegionScheduler.",
        tags=("io", "jdbc", "performance"),
    ),
    "IO-002": RuleSpec(
        rule_id="IO-002",
        name="SyncThreadBlockingHttpCall",
        category="io",
        default_severity="ERROR",
        short_description="Blocking HTTP or URL stream I/O executed on a tick, command, or Netty packet thread.",
        remediation="Use HttpClient.sendAsync() or execute network calls on AsyncScheduler.",
        tags=("io", "http", "performance"),
    ),
    "IO-003": RuleSpec(
        rule_id="IO-003",
        name="SyncThreadBlockingSleepOrFutureJoin",
        category="io",
        default_severity="ERROR",
        short_description="Thread.sleep or blocking CompletableFuture.join()/get() invoked inside a tick, command, or Netty handler.",
        remediation="Chain non-blocking CompletableFuture callbacks with EntityScheduler or RegionScheduler handoffs.",
        tags=("io", "blocking", "concurrency"),
    ),
    "IO-004": RuleSpec(
        rule_id="IO-004",
        name="SqliteConcurrencyConfiguration",
        category="io",
        default_severity="WARN",
        short_description="SQLite usage detected with multi-connection pool size > 1 or without WAL journal mode configuration.",
        remediation="Pin SQLite writer pool size to 1 or serialize writes and enable PRAGMA journal_mode=WAL and PRAGMA busy_timeout=5000.",
        tags=("io", "sqlite", "concurrency"),
    ),
    "SEC-001": RuleSpec(
        rule_id="SEC-001",
        name="DialogCustomClickMissingIdentifierCheck",
        category="security",
        default_severity="ERROR",
        short_description="PlayerCustomClickEvent handler reads dialog payload without checking getIdentifier() first.",
        remediation="Verify exact namespaced Key via event.getIdentifier() before reading getDialogResponseView() or getTag().",
        tags=("security", "dialog", "paper"),
    ),
    "SEC-002": RuleSpec(
        rule_id="SEC-002",
        name="DialogResponseMissingInputValidation",
        category="security",
        default_severity="WARN",
        short_description="DialogResponseView field read without visible null, range, or permission validation in handler.",
        remediation="Validate nullability, string length, numeric bounds (NaN/Infinity), player permissions, and per-UUID cooldowns server-side.",
        tags=("security", "dialog", "validation"),
    ),
    "SEC-003": RuleSpec(
        rule_id="SEC-003",
        name="CommandOrSqlInterpolationHeuristic",
        category="security",
        default_severity="ERROR",
        short_description="Dynamic string concatenation passed into Bukkit.dispatchCommand, Player.performCommand, or SQL execution.",
        remediation="Never interpolate client input into commands or SQL; use typed parameters and PreparedStatement.",
        tags=("security", "injection", "command"),
    ),
    "SEC-004": RuleSpec(
        rule_id="SEC-004",
        name="PacketEventsNettyThreadBukkitMutation",
        category="security",
        default_severity="ERROR",
        short_description="PacketEvents listener invokes Bukkit world, entity, or inventory mutators directly on the Netty thread.",
        remediation="Keep PacketEvents listeners read/cancel only on Netty and offload game-state mutations to EntityScheduler or RegionScheduler.",
        tags=("security", "packetevents", "netty"),
    ),
    "PKG-001": RuleSpec(
        rule_id="PKG-001",
        name="ShadedServerPlatformClasses",
        category="packaging",
        default_severity="ERROR",
        short_description="Server platform classes (Bukkit, Paper, Minecraft) are shaded inside the plugin JAR.",
        remediation="Change server API dependencies from implementation to compileOnly.",
        tags=("packaging", "shading"),
    ),
    "PKG-002": RuleSpec(
        rule_id="PKG-002",
        name="UnrelocatedRuntimeLibrary",
        category="packaging",
        default_severity="ERROR",
        short_description="Server-provided runtime library (Adventure, Gson, Guava, SnakeYAML, SLF4J, Netty) is bundled unrelocated.",
        remediation="Exclude server-provided libraries from shadowJar or relocate them under the plugin namespace.",
        tags=("packaging", "relocation"),
    ),
    "PKG-003": RuleSpec(
        rule_id="PKG-003",
        name="UnrelocatedThirdPartyLibrary",
        category="packaging",
        default_severity="ERROR",
        short_description="Third-party library (HikariCP, SQL driver, PacketEvents, bStats, FoliaLib, CommandAPI) is shaded without relocation.",
        remediation="Relocate shaded third-party libraries into <plugin_package>.libs.<lib> via Gradle Shadow.",
        tags=("packaging", "relocation"),
    ),
    "PKG-004": RuleSpec(
        rule_id="PKG-004",
        name="UnrelocatedKotlinStdlib",
        category="packaging",
        default_severity="WARN",
        short_description="Unrelocated kotlin/ or kotlinx/ classes bundled in JAR may collide with sibling Kotlin plugins.",
        remediation="Load Kotlin via Paper libraries/PluginLoader or relocate with reflection metadata verification.",
        tags=("packaging", "kotlin"),
    ),
    "PKG-005": RuleSpec(
        rule_id="PKG-005",
        name="DuplicateEntriesOrUnmergedJdbcServices",
        category="packaging",
        default_severity="WARN",
        short_description="Duplicate JAR entry paths or shaded JDBC driver missing META-INF/services/java.sql.Driver registration.",
        remediation="Deduplicate archive entries and enable mergeServiceFiles() in shadowJar.",
        tags=("packaging", "services"),
    ),
    "PKG-006": RuleSpec(
        rule_id="PKG-006",
        name="ShadedSignatureFileLeak",
        category="packaging",
        default_severity="WARN",
        short_description="Signed dependency metadata (META-INF/*.SF, *.DSA, *.RSA) leaked into the fat JAR.",
        remediation="Exclude META-INF/*.SF, META-INF/*.DSA, and META-INF/*.RSA in shadowJar.",
        tags=("packaging", "signature"),
    ),
    "PKG-CORRUPT": RuleSpec(
        rule_id="PKG-CORRUPT",
        name="CorruptJarOrClassBytecode",
        category="packaging",
        default_severity="ERROR",
        short_description="JAR archive or embedded .class bytecode is truncated or malformed and cannot be parsed.",
        remediation="Rebuild the artifact cleanly and verify archive integrity before distribution.",
        tags=("packaging", "integrity", "corrupt"),
    ),
    "DESC-000": RuleSpec(
        rule_id="DESC-000",
        name="MissingPlatformDescriptor",
        category="descriptor",
        default_severity="WARN",
        short_description="JAR archive has no recognized Minecraft plugin or mod descriptor (plugin.yml, paper-plugin.yml, fabric.mod.json, or neoforge.mods.toml).",
        remediation="Include a valid platform descriptor in the JAR root or META-INF directory.",
        tags=("descriptor", "packaging"),
    ),
    "DESC-001": RuleSpec(
        rule_id="DESC-001",
        name="PluginDescriptorMissingFieldsOrMainClass",
        category="descriptor",
        default_severity="ERROR",
        short_description="plugin.yml or paper-plugin.yml is missing required keys or declared main class is absent from the JAR.",
        remediation="Ensure name, version, main, and api-version are set and main class matches a compiled .class inside the JAR.",
        tags=("descriptor", "paper", "bukkit"),
    ),
    "DESC-002": RuleSpec(
        rule_id="DESC-002",
        name="PaperPluginLoaderOrBootstrapperInvalid",
        category="descriptor",
        default_severity="ERROR",
        short_description="paper-plugin.yml loader or bootstrapper class is missing or does not implement the required Paper interface.",
        remediation="Verify loader implements PluginLoader and bootstrapper implements PluginBootstrap inside the JAR.",
        tags=("descriptor", "paper"),
    ),
    "DESC-003": RuleSpec(
        rule_id="DESC-003",
        name="FoliaSupportedManifestMismatch",
        category="descriptor",
        default_severity="WARN",
        short_description="folia-supported manifest flag is missing or contradicts Folia bytecode errors found in the JAR.",
        remediation="Set folia-supported: true only after resolving all FOLIA-001..004 bytecode violations.",
        tags=("descriptor", "folia"),
    ),
    "DESC-004": RuleSpec(
        rule_id="DESC-004",
        name="DualDescriptorFieldMismatch",
        category="descriptor",
        default_severity="WARN",
        short_description="Both plugin.yml and paper-plugin.yml exist in the JAR with mismatched metadata fields.",
        remediation="Synchronize name, version, main, and folia-supported across both descriptors or ship a single descriptor.",
        tags=("descriptor", "paper"),
    ),
    "DESC-005": RuleSpec(
        rule_id="DESC-005",
        name="LibraryDeclaredAndShadedDuplicate",
        category="descriptor",
        default_severity="WARN",
        short_description="plugin.yml libraries declares an artifact whose classes are also shaded inside the JAR.",
        remediation="Either download via Paper libraries or shade and relocate, never both.",
        tags=("descriptor", "packaging"),
    ),
    "DESC-006": RuleSpec(
        rule_id="DESC-006",
        name="FabricModJsonSchemaInvalid",
        category="descriptor",
        default_severity="ERROR",
        short_description="fabric.mod.json has missing/invalid schemaVersion (!= 1) or contains forbidden root $schema key.",
        remediation="Set schemaVersion to 1 and strip any IDE $schema key before packaging.",
        tags=("descriptor", "fabric"),
    ),
    "DESC-007": RuleSpec(
        rule_id="DESC-007",
        name="FabricEntrypointOrMixinInvalid",
        category="descriptor",
        default_severity="ERROR",
        short_description="fabric.mod.json entrypoint class or mixin config is missing from JAR, or server entrypoint references client classes.",
        remediation="Include all declared entrypoints and mixin JSON files and isolate client-only code under the client entrypoint.",
        tags=("descriptor", "fabric"),
    ),
    "DESC-008": RuleSpec(
        rule_id="DESC-008",
        name="FabricDependencyRangeOrSelfBreak",
        category="descriptor",
        default_severity="WARN",
        short_description="fabric.mod.json has an overly strict exact Minecraft version pin or self-referencing breaks entry.",
        remediation="Use a semver range (such as '>=1.21.4' or '~1.21') for depends.minecraft and remove self-breaks.",
        tags=("descriptor", "fabric"),
    ),
    "DESC-009": RuleSpec(
        rule_id="DESC-009",
        name="NeoForgeModsTomlInvalid",
        category="descriptor",
        default_severity="ERROR",
        short_description="META-INF/neoforge.mods.toml is missing required metadata keys or contains unexpanded placeholder tokens.",
        remediation="Configure processResources token expansion and set modLoader, loaderVersion, license, modId, and version.",
        tags=("descriptor", "neoforge"),
    ),
    "DESC-010": RuleSpec(
        rule_id="DESC-010",
        name="OmniSmpBrandAndLocalizationPolicy",
        category="descriptor",
        default_severity="ERROR",
        short_description="Legacy brand identifier, forbidden payment token, or non-English diacritic leaked into JAR resources or descriptors.",
        remediation="Scrub all legacy identifiers and localize all shipped YAML/JSON/strings to natural English (or es.yml for Spanish).",
        tags=("descriptor", "policy", "omnisamp"),
    ),
}


@dataclass
class Finding:
    rule_id: str
    severity: str
    category: str
    jar_name: str
    jar_path: str
    location: str
    message: str
    remediation: str
    class_name: Optional[str] = None
    method_name: Optional[str] = None
    evidence: Optional[str] = None
    line: Optional[int] = None
    suppressed: bool = False
    suppressions: List[Dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class MethodHandleInfo:
    reference_kind: int
    owner: str
    name: str
    descriptor: str


@dataclass(frozen=True)
class BootstrapMethodEntry:
    index: int
    bootstrap_method: Optional[MethodHandleInfo]
    argument_indices: Tuple[int, ...]


@dataclass(frozen=True)
class LambdaTarget:
    offset: int
    sam_interface: str
    sam_method: str
    impl_ref_kind: int
    impl_owner: str
    impl_name: str
    impl_descriptor: str
    factory_descriptor: str


@dataclass(frozen=True)
class _AnonClassRef:
    class_internal: str


@dataclass
class MethodMeta:
    name: str
    descriptor: str
    access_flags: int
    annotations: List[str] = field(default_factory=list)
    suppress_rules: List[Tuple[Tuple[str, ...], str]] = field(default_factory=list)


@dataclass(frozen=True)
class ExceptionHandler:
    start_pc: int
    end_pc: int
    handler_pc: int
    catch_type: Optional[str]


@dataclass
class CallSite:
    offset: int
    opcode: str
    owner: str
    name: str
    descriptor: str
    lambda_targets: Tuple[LambdaTarget, ...] = ()


@dataclass
class JavapMethod:
    class_internal: str
    name: str
    signature: str
    calls: List[CallSite] = field(default_factory=list)
    exception_handlers: List[ExceptionHandler] = field(default_factory=list)
    has_null_check: bool = False
    has_string_concat: bool = False
    string_ldcs: List[str] = field(default_factory=list)
    int_before_call: Dict[Tuple[str, str], List[int]] = field(default_factory=dict)
    non_literal_before_call: Set[Tuple[str, str]] = field(default_factory=set)
    line_numbers: Dict[int, int] = field(default_factory=dict)
    escaped_lambdas: List[LambdaTarget] = field(default_factory=list)
    unattached_lambdas: List[LambdaTarget] = field(default_factory=list)


@dataclass
class ClassSummary:
    internal_name: str
    super_name: str
    interfaces: List[str]
    major_version: int
    minor_version: int
    access_flags: int
    method_refs: List[Tuple[str, str, str]] = field(default_factory=list)
    field_refs: List[Tuple[str, str, str]] = field(default_factory=list)
    string_literals: List[str] = field(default_factory=list)
    utf8_strings: List[str] = field(default_factory=list)
    int_constants: List[int] = field(default_factory=list)
    methods: List[MethodMeta] = field(default_factory=list)
    method_bodies: List[JavapMethod] = field(default_factory=list)
    bootstrap_methods: List[BootstrapMethodEntry] = field(default_factory=list)
    annotations: List[str] = field(default_factory=list)
    suppress_rules: List[Tuple[Tuple[str, ...], str]] = field(default_factory=list)
    entry_name: str = ""


@dataclass
class JarAuditSummary:
    jar_name: str
    jar_path: str
    size_bytes: int
    platform: str
    plugin_name: Optional[str]
    plugin_version: Optional[str]
    main_class: Optional[str]
    folia_supported: Optional[bool]
    class_count: int
    max_major_version: int
    tier2_inspected_classes: int
    elapsed_ms: float
    error_count: int
    warn_count: int
    findings: List[Finding] = field(default_factory=list)
    suppressed_count: int = 0
    raw_error_count: int = 0
    raw_warn_count: int = 0


def _require_bytes(data: bytes, offset: int, size: int, context: str) -> None:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError(
            f"Truncated JVM classfile in {context}: need {size} byte(s) at offset {offset}, total={len(data)}"
        )


def _build_jvm_opcode_lengths() -> Tuple[int, ...]:
    # 0 marks variable-length opcodes (tableswitch, lookupswitch, wide); -1 marks reserved/unused.
    lengths = [-1] * 256
    for op in range(0x00, 0x10):
        lengths[op] = 1
    lengths[0x10] = 2  # bipush
    lengths[0x11] = 3  # sipush
    lengths[0x12] = 2  # ldc
    lengths[0x13] = 3  # ldc_w
    lengths[0x14] = 3  # ldc2_w
    for op in range(0x15, 0x1A):
        lengths[op] = 2  # iload..aload
    for op in range(0x1A, 0x36):
        lengths[op] = 1  # iload_0..saload
    for op in range(0x36, 0x3B):
        lengths[op] = 2  # istore..astore
    for op in range(0x3B, 0x84):
        lengths[op] = 1  # istore_0..lxor
    lengths[0x84] = 3  # iinc
    for op in range(0x85, 0x99):
        lengths[op] = 1  # i2l..dcmpg
    for op in range(0x99, 0xA9):
        lengths[op] = 3  # ifeq..jsr
    lengths[0xA9] = 2  # ret
    lengths[0xAA] = 0  # tableswitch
    lengths[0xAB] = 0  # lookupswitch
    for op in range(0xAC, 0xB2):
        lengths[op] = 1  # ireturn..return
    for op in range(0xB2, 0xB9):
        lengths[op] = 3  # getstatic..invokestatic
    lengths[0xB9] = 5  # invokeinterface
    lengths[0xBA] = 5  # invokedynamic
    lengths[0xBB] = 3  # new
    lengths[0xBC] = 2  # newarray
    lengths[0xBD] = 3  # anewarray
    lengths[0xBE] = 1  # arraylength
    lengths[0xBF] = 1  # athrow
    lengths[0xC0] = 3  # checkcast
    lengths[0xC1] = 3  # instanceof
    lengths[0xC2] = 1  # monitorenter
    lengths[0xC3] = 1  # monitorexit
    lengths[0xC4] = 0  # wide
    lengths[0xC5] = 4  # multianewarray
    lengths[0xC6] = 3  # ifnull
    lengths[0xC7] = 3  # ifnonnull
    lengths[0xC8] = 5  # goto_w
    lengths[0xC9] = 5  # jsr_w
    return tuple(lengths)


_JVM_OPCODE_LENGTHS: Tuple[int, ...] = _build_jvm_opcode_lengths()
_INVOKE_OPCODE_NAMES: Dict[int, str] = {
    0xB6: "invokevirtual",
    0xB7: "invokespecial",
    0xB8: "invokestatic",
    0xB9: "invokeinterface",
}
_FOLIA_GUARD_CATCH_TYPES: frozenset[str] = frozenset(
    {
        "java/lang/UnsupportedOperationException",
        "java/lang/RuntimeException",
        "java/lang/Exception",
        "java/lang/Throwable",
    }
)


def _field_desc_width(desc: str) -> int:
    return 2 if desc in ("J", "D") else 1


def _parse_descriptor_sig(desc: str) -> Tuple[List[int], int]:
    """Parse a JVM method descriptor into (param_widths, return_width)."""
    if not desc.startswith("(") or ")" not in desc:
        return [], 0
    params_part, _, ret_part = desc[1:].partition(")")
    widths: List[int] = []
    i = 0
    n = len(params_part)
    while i < n:
        ch = params_part[i]
        if ch in ("J", "D"):
            widths.append(2)
            i += 1
        elif ch in ("B", "C", "F", "I", "S", "Z"):
            widths.append(1)
            i += 1
        elif ch == "L":
            semi = params_part.find(";", i + 1)
            if semi < 0:
                break
            widths.append(1)
            i = semi + 1
        elif ch == "[":
            while i < n and params_part[i] == "[":
                i += 1
            if i < n and params_part[i] == "L":
                semi = params_part.find(";", i + 1)
                if semi < 0:
                    break
                i = semi + 1
            elif i < n:
                i += 1
            widths.append(1)
        else:
            i += 1
    if not ret_part or ret_part == "V":
        ret_width = 0
    elif ret_part in ("J", "D"):
        ret_width = 2
    else:
        ret_width = 1
    return widths, ret_width


def _extract_return_class(desc: str) -> str:
    if ")" not in desc:
        return ""
    ret = desc.rsplit(")", 1)[1]
    if ret.startswith("L") and ret.endswith(";"):
        return ret[1:-1]
    return ret


def _parse_code_attribute(
    data: bytes,
    attr_start: int,
    attr_len: int,
    class_internal: str,
    method_name: str,
    method_desc: str,
    cp: Dict[int, Tuple[int, Any]],
    resolve_utf8,
    resolve_class,
    resolve_nat,
    bootstrap_methods: Sequence[BootstrapMethodEntry] = (),
    resolve_method_handle=None,
    resolve_method_type=None,
) -> JavapMethod:
    del resolve_method_type
    attr_end = attr_start + attr_len
    _require_bytes(data, attr_start, attr_len, "Code attribute")
    _require_bytes(data, attr_start, 8, "Code header")
    _max_stack, _max_locals, code_len = struct.unpack_from(">HHI", data, attr_start)
    code_start = attr_start + 8
    code_end = code_start + code_len
    if code_end > attr_end:
        raise ValueError(f"Code attribute code_length ({code_len}) exceeds attribute bounds")

    body = JavapMethod(
        class_internal=class_internal,
        name=method_name,
        signature=method_desc,
    )

    code = data[code_start:code_end]
    pc = 0
    recent_int: Optional[int] = None
    recent_non_literal = False

    # Lightweight abstract value stack: (value_or_None, category_width 1|2).
    val_stack: List[Tuple[Any, int]] = []
    local_lambdas: Dict[int, Any] = {}
    created_lambdas: List[LambdaTarget] = []
    attached_lambda_ids: Set[int] = set()
    escaped_lambda_ids: Set[int] = set()

    def _pop_val() -> Tuple[Any, int]:
        if val_stack:
            return val_stack.pop()
        return (None, 1)

    def _pop_n(count: int) -> List[Tuple[Any, int]]:
        if count <= 0:
            return []
        popped = [_pop_val() for _ in range(count)]
        popped.reverse()
        return popped

    def _mark_escaped(val: Any) -> None:
        if isinstance(val, LambdaTarget) and id(val) not in escaped_lambda_ids:
            escaped_lambda_ids.add(id(val))
            body.escaped_lambdas.append(val)

    while pc < code_len:
        op = code[pc]
        op_len = _JVM_OPCODE_LENGTHS[op]
        if op_len < 0:
            break

        if op == 0xAA:  # tableswitch
            pad = (4 - ((pc + 1) % 4)) % 4
            pos = pc + 1 + pad
            if pos + 12 > code_len:
                break
            _def, low, high = struct.unpack_from(">iii", code, pos)
            pos += 12
            if high < low:
                break
            next_pc = pos + (high - low + 1) * 4
            val_stack.clear()
            recent_int = None
            recent_non_literal = False
            pc = next_pc
            continue

        if op == 0xAB:  # lookupswitch
            pad = (4 - ((pc + 1) % 4)) % 4
            pos = pc + 1 + pad
            if pos + 8 > code_len:
                break
            _def, npairs = struct.unpack_from(">ii", code, pos)
            pos += 8
            if npairs < 0:
                break
            next_pc = pos + npairs * 8
            val_stack.clear()
            recent_int = None
            recent_non_literal = False
            pc = next_pc
            continue

        if op == 0xC4:  # wide
            if pc + 1 >= code_len:
                break
            sub_op = code[pc + 1]
            step = 6 if sub_op == 0x84 else 4
            if pc + step <= code_len:
                if sub_op == 0x19:  # wide aload
                    (slot,) = struct.unpack_from(">H", code, pc + 2)
                    val_stack.append((local_lambdas.get(slot), 1))
                elif sub_op == 0x3A:  # wide astore
                    (slot,) = struct.unpack_from(">H", code, pc + 2)
                    v, _w = _pop_val()
                    if isinstance(v, (LambdaTarget, _AnonClassRef)):
                        local_lambdas[slot] = v
                    else:
                        local_lambdas.pop(slot, None)
                elif sub_op in (0x15, 0x17):
                    val_stack.append((None, 1))
                elif sub_op in (0x16, 0x18):
                    val_stack.append((None, 2))
                elif sub_op in (0x36, 0x37, 0x38, 0x39):
                    _pop_val()
            recent_int = None
            recent_non_literal = sub_op == 0x15
            pc += step
            continue

        if pc + op_len > code_len:
            break

        if op in (0xC6, 0xC7):  # ifnull, ifnonnull
            body.has_null_check = True
            _pop_val()
            recent_int = None
            recent_non_literal = False
        elif op == 0x00:  # nop
            pass
        elif op == 0x01:  # aconst_null
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        elif 0x02 <= op <= 0x08:  # iconst_m1 .. iconst_5
            val_stack.append((None, 1))
            recent_int = op - 0x03
            recent_non_literal = False
        elif op in (0x09, 0x0A, 0x0E, 0x0F):  # lconst_0..1, dconst_0..1
            val_stack.append((None, 2))
            recent_int = None
            recent_non_literal = False
        elif op in (0x0B, 0x0C, 0x0D):  # fconst_0..2
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        elif op == 0x10:  # bipush
            (val_b,) = struct.unpack_from(">b", code, pc + 1)
            val_stack.append((None, 1))
            recent_int = int(val_b)
            recent_non_literal = False
        elif op == 0x11:  # sipush
            (val_s,) = struct.unpack_from(">h", code, pc + 1)
            val_stack.append((None, 1))
            recent_int = int(val_s)
            recent_non_literal = False
        elif op in (0x12, 0x13):  # ldc, ldc_w
            cp_idx = code[pc + 1] if op == 0x12 else struct.unpack_from(">H", code, pc + 1)[0]
            cp_entry = cp.get(cp_idx)
            val_stack.append((None, 1))
            if cp_entry and cp_entry[0] == 3:
                recent_int = int(cp_entry[1])
                recent_non_literal = False
            elif cp_entry and cp_entry[0] == 8:
                sval = resolve_utf8(int(cp_entry[1]))
                if sval:
                    body.string_ldcs.append(sval)
                recent_int = None
                recent_non_literal = False
            else:
                recent_int = None
                recent_non_literal = False
        elif op == 0x14:  # ldc2_w
            val_stack.append((None, 2))
            recent_int = None
            recent_non_literal = False
        elif op == 0x19:  # aload
            slot = code[pc + 1]
            val_stack.append((local_lambdas.get(slot), 1))
        elif 0x2A <= op <= 0x2D:  # aload_0..3
            slot = op - 0x2A
            val_stack.append((local_lambdas.get(slot), 1))
        elif op == 0x3A:  # astore
            slot = code[pc + 1]
            v, _w = _pop_val()
            if isinstance(v, (LambdaTarget, _AnonClassRef)):
                local_lambdas[slot] = v
            else:
                local_lambdas.pop(slot, None)
            recent_int = None
            recent_non_literal = False
        elif 0x4B <= op <= 0x4E:  # astore_0..3
            slot = op - 0x4B
            v, _w = _pop_val()
            if isinstance(v, (LambdaTarget, _AnonClassRef)):
                local_lambdas[slot] = v
            else:
                local_lambdas.pop(slot, None)
            recent_int = None
            recent_non_literal = False
        elif op in (0x15, 0x1A, 0x1B, 0x1C, 0x1D):  # iload*
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = True
        elif op in (0x16, 0x18, 0x1E, 0x1F, 0x20, 0x21, 0x26, 0x27, 0x28, 0x29):  # lload*, dload*
            val_stack.append((None, 2))
            recent_int = None
            recent_non_literal = False
        elif op in (0x17, 0x22, 0x23, 0x24, 0x25):  # fload*
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        elif op == 0x2E:  # iaload
            _pop_n(2)
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = True
        elif 0x2F <= op <= 0x35:  # *aload (array loads)
            _pop_n(2)
            val_stack.append((None, 2 if op in (0x2F, 0x31) else 1))
            recent_int = None
            recent_non_literal = False
        elif 0x36 <= op <= 0x39 or 0x3B <= op <= 0x4A:  # istore..dstore
            _pop_val()
            recent_int = None
            recent_non_literal = False
        elif 0x4F <= op <= 0x56:  # *astore (array stores)
            _pop_n(3)
            recent_int = None
            recent_non_literal = False
        elif op == 0x57:  # pop
            _pop_val()
            recent_int = None
            recent_non_literal = False
        elif op == 0x58:  # pop2
            top = _pop_val()
            if top[1] == 1:
                _pop_val()
            recent_int = None
            recent_non_literal = False
        elif op == 0x59:  # dup
            if val_stack:
                val_stack.append(val_stack[-1])
        elif op == 0x5A:  # dup_x1
            if len(val_stack) >= 2:
                v1 = val_stack.pop()
                v2 = val_stack.pop()
                val_stack.extend([v1, v2, v1])
            recent_int = None
            recent_non_literal = False
        elif op == 0x5B:  # dup_x2
            if len(val_stack) >= 2:
                v1 = val_stack.pop()
                v2 = val_stack.pop()
                if v2[1] == 2 or not val_stack:
                    val_stack.extend([v1, v2, v1])
                else:
                    v3 = val_stack.pop()
                    val_stack.extend([v1, v3, v2, v1])
            recent_int = None
            recent_non_literal = False
        elif op == 0x5C:  # dup2
            if val_stack:
                if val_stack[-1][1] == 2:
                    val_stack.append(val_stack[-1])
                elif len(val_stack) >= 2:
                    val_stack.extend([val_stack[-2], val_stack[-1]])
            recent_int = None
            recent_non_literal = False
        elif op == 0x5D:  # dup2_x1
            if len(val_stack) >= 2:
                v1 = val_stack.pop()
                if v1[1] == 2:
                    v2 = val_stack.pop()
                    val_stack.extend([v1, v2, v1])
                elif len(val_stack) >= 2:
                    v2 = val_stack.pop()
                    v3 = val_stack.pop()
                    val_stack.extend([v2, v1, v3, v2, v1])
            recent_int = None
            recent_non_literal = False
        elif op == 0x5E:  # dup2_x2
            if len(val_stack) >= 2:
                v1 = val_stack.pop()
                val_stack.append(v1)
            recent_int = None
            recent_non_literal = False
        elif op == 0x5F:  # swap
            if len(val_stack) >= 2:
                val_stack[-1], val_stack[-2] = val_stack[-2], val_stack[-1]
            recent_int = None
            recent_non_literal = False
        elif op == 0xB2:  # getstatic
            (cp_idx,) = struct.unpack_from(">H", code, pc + 1)
            cp_entry = cp.get(cp_idx)
            fw = 1
            if cp_entry and cp_entry[0] == 9:
                _, fdesc = resolve_nat(cp_entry[1][1])
                fw = _field_desc_width(fdesc)
            val_stack.append((None, fw))
            recent_int = None
            recent_non_literal = True
        elif op == 0xB3:  # putstatic
            v, _w = _pop_val()
            _mark_escaped(v)
            recent_int = None
            recent_non_literal = False
        elif op == 0xB4:  # getfield
            (cp_idx,) = struct.unpack_from(">H", code, pc + 1)
            cp_entry = cp.get(cp_idx)
            fw = 1
            if cp_entry and cp_entry[0] == 9:
                _, fdesc = resolve_nat(cp_entry[1][1])
                fw = _field_desc_width(fdesc)
            _pop_val()
            val_stack.append((None, fw))
            recent_int = None
            recent_non_literal = True
        elif op == 0xB5:  # putfield
            v, _w = _pop_val()
            _pop_val()
            _mark_escaped(v)
            recent_int = None
            recent_non_literal = False
        elif op == 0xBA:  # invokedynamic
            (cp_idx,) = struct.unpack_from(">H", code, pc + 1)
            cp_entry = cp.get(cp_idx)
            pushed_val: Any = None
            ret_w = 1
            if cp_entry and cp_entry[0] == 18:
                bsm_idx, nat_idx = cp_entry[1]
                dyn_name, dyn_desc = resolve_nat(nat_idx)
                param_widths, ret_w = _parse_descriptor_sig(dyn_desc)
                _pop_n(len(param_widths))
                bsm = (
                    bootstrap_methods[bsm_idx]
                    if 0 <= bsm_idx < len(bootstrap_methods)
                    else None
                )
                bm = bsm.bootstrap_method if bsm is not None else None
                if (
                    bm is not None
                    and bm.owner == "java/lang/invoke/StringConcatFactory"
                    and bm.name in ("makeConcat", "makeConcatWithConstants")
                ) or dyn_name == "makeConcatWithConstants":
                    body.has_string_concat = True
                elif (
                    bm is not None
                    and bm.owner == "java/lang/invoke/LambdaMetafactory"
                    and bm.name in ("metafactory", "altMetafactory")
                    and bsm is not None
                    and len(bsm.argument_indices) >= 3
                    and resolve_method_handle is not None
                ):
                    impl_mh = resolve_method_handle(bsm.argument_indices[1])
                    if impl_mh is not None:
                        lt = LambdaTarget(
                            offset=pc,
                            sam_interface=_extract_return_class(dyn_desc),
                            sam_method=dyn_name,
                            impl_ref_kind=impl_mh.reference_kind,
                            impl_owner=impl_mh.owner,
                            impl_name=impl_mh.name,
                            impl_descriptor=impl_mh.descriptor,
                            factory_descriptor=dyn_desc,
                        )
                        pushed_val = lt
                        created_lambdas.append(lt)
            if ret_w > 0:
                val_stack.append((pushed_val, ret_w))
            recent_int = None
            recent_non_literal = False
        elif op in _INVOKE_OPCODE_NAMES:
            (cp_idx,) = struct.unpack_from(">H", code, pc + 1)
            cp_entry = cp.get(cp_idx)
            if cp_entry and cp_entry[0] in (10, 11):
                c_idx, nat_idx = cp_entry[1]
                owner = resolve_class(c_idx) or class_internal
                cname, cdesc = resolve_nat(nat_idx)
                param_widths, ret_w = _parse_descriptor_sig(cdesc)
                popped_args = _pop_n(len(param_widths))
                if op != 0xB8:  # non-static pops receiver
                    _pop_val()
                attached: List[LambdaTarget] = []
                for arg_val, _aw in popped_args:
                    if isinstance(arg_val, LambdaTarget):
                        attached.append(arg_val)
                        attached_lambda_ids.add(id(arg_val))
                    elif isinstance(arg_val, _AnonClassRef) and cname != "<init>":
                        attached.append(
                            LambdaTarget(
                                offset=pc,
                                sam_interface="java/lang/Runnable",
                                sam_method="run",
                                impl_ref_kind=5,
                                impl_owner=arg_val.class_internal,
                                impl_name="run",
                                impl_descriptor="()V",
                                factory_descriptor="()Ljava/lang/Runnable;",
                            )
                        )
                if ret_w > 0:
                    val_stack.append((None, ret_w))
                body.calls.append(
                    CallSite(
                        offset=pc,
                        opcode=_INVOKE_OPCODE_NAMES[op],
                        owner=owner,
                        name=cname,
                        descriptor=cdesc,
                        lambda_targets=tuple(attached),
                    )
                )
                if (owner == "java/lang/StringBuilder" and cname == "append") or (
                    owner == "java/lang/String" and cname == "format"
                ):
                    body.has_string_concat = True
                if recent_int is not None:
                    body.int_before_call.setdefault((owner, cname), []).append(recent_int)
                elif recent_non_literal:
                    body.non_literal_before_call.add((owner, cname))
                recent_int = None
                recent_non_literal = cdesc.endswith(")I")
            else:
                recent_int = None
                recent_non_literal = False
        elif op == 0xBB:  # new
            (cp_idx,) = struct.unpack_from(">H", code, pc + 1)
            new_cls = resolve_class(cp_idx)
            val_stack.append((_AnonClassRef(new_cls) if new_cls else None, 1))
            recent_int = None
            recent_non_literal = False
        elif op == 0xC0:  # checkcast (preserves top value)
            recent_int = None
            recent_non_literal = False
        elif op in (0xBC, 0xBD, 0xBE, 0xC1):  # newarray, anewarray, arraylength, instanceof
            _pop_val()
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        elif op == 0xC5:  # multianewarray
            dims = code[pc + 3]
            _pop_n(dims)
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        elif op in (0xC2, 0xC3):  # monitorenter, monitorexit
            _pop_val()
            recent_int = None
            recent_non_literal = False
        elif op == 0xB0:  # areturn
            v, _w = _pop_val()
            _mark_escaped(v)
            val_stack.clear()
            recent_int = None
            recent_non_literal = False
        elif op in (0xAC, 0xAD, 0xAE, 0xAF, 0xB1, 0xA7, 0xC8, 0xBF):  # *return, goto, goto_w, athrow
            val_stack.clear()
            recent_int = None
            recent_non_literal = False
        elif 0x99 <= op <= 0x9E:  # ifeq..ifle
            _pop_val()
            recent_int = None
            recent_non_literal = False
        elif 0x9F <= op <= 0xA6:  # if_icmpeq..if_acmpne
            _pop_n(2)
            recent_int = None
            recent_non_literal = False
        elif 0x60 <= op <= 0x83:  # binary arithmetic / shifts / bitwise
            if op in (0x74, 0x75, 0x76, 0x77):  # ineg..dneg (unary)
                pass
            else:
                _pop_n(2)
                w = 2 if op in (0x61, 0x63, 0x65, 0x67, 0x69, 0x6B, 0x6D, 0x6F, 0x71, 0x73, 0x79, 0x7B, 0x7D, 0x7F, 0x81, 0x83) else 1
                val_stack.append((None, w))
            recent_int = None
            recent_non_literal = False
        elif 0x85 <= op <= 0x93:  # primitive conversions
            _pop_val()
            w = 2 if op in (0x85, 0x87, 0x8C, 0x8D, 0x8F, 0x90) else 1
            val_stack.append((None, w))
            recent_int = None
            recent_non_literal = False
        elif 0x94 <= op <= 0x98:  # lcmp, fcmpl, fcmpg, dcmpl, dcmpg
            _pop_n(2)
            val_stack.append((None, 1))
            recent_int = None
            recent_non_literal = False
        else:
            recent_int = None
            recent_non_literal = False

        pc += op_len

    for lt in created_lambdas:
        if id(lt) not in attached_lambda_ids and id(lt) not in escaped_lambda_ids:
            body.unattached_lambdas.append(lt)

    # Parse exception_table (JVMS 4.7.3).
    pos = code_end
    if pos + 2 <= attr_end:
        (exc_len,) = struct.unpack_from(">H", data, pos)
        pos += 2
        if pos + exc_len * 8 <= attr_end:
            for _ in range(exc_len):
                start_pc, end_pc, handler_pc, catch_idx = struct.unpack_from(">HHHH", data, pos)
                pos += 8
                catch_type = resolve_class(catch_idx) if catch_idx != 0 else None
                body.exception_handlers.append(
                    ExceptionHandler(
                        start_pc=start_pc,
                        end_pc=end_pc,
                        handler_pc=handler_pc,
                        catch_type=catch_type,
                    )
                )

    # Parse Code sub-attributes (LineNumberTable for accurate SARIF region.startLine).
    if pos + 2 <= attr_end:
        (sub_attr_count,) = struct.unpack_from(">H", data, pos)
        pos += 2
        for _ in range(sub_attr_count):
            if pos + 6 > attr_end:
                break
            sub_name_idx, sub_len = struct.unpack_from(">HI", data, pos)
            sub_start = pos + 6
            sub_end = sub_start + sub_len
            if sub_end > attr_end:
                break
            if resolve_utf8(sub_name_idx) == "LineNumberTable" and sub_len >= 2:
                (lnt_len,) = struct.unpack_from(">H", data, sub_start)
                lpos = sub_start + 2
                if lpos + lnt_len * 4 <= sub_end:
                    for _ in range(lnt_len):
                        s_pc, ln = struct.unpack_from(">HH", data, lpos)
                        lpos += 4
                        body.line_numbers[s_pc] = ln
            pos = sub_end

    return body


def _method_line_for_pc(body: JavapMethod, pc: int) -> Optional[int]:
    if not body.line_numbers:
        return None
    best_pc = -1
    best_line: Optional[int] = None
    for s_pc, ln in body.line_numbers.items():
        if s_pc <= pc and s_pc >= best_pc:
            best_pc = s_pc
            best_line = ln
    return best_line


def _method_start_line(body: Optional[JavapMethod]) -> Optional[int]:
    if body is None or not body.line_numbers:
        return None
    return min(body.line_numbers.values())


def _indirect_entrypoint_line(
    chain: Sequence[Tuple[str, str, str]],
    attr_key: Tuple[str, str, str],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
) -> Optional[int]:
    """Resolve the best source line inside the attributed entrypoint for an indirect call chain."""
    attr_bodies = exact_methods.get(attr_key, ())
    if not attr_bodies:
        return None
    next_key: Optional[Tuple[str, str, str]] = None
    for idx, step in enumerate(chain):
        if step == attr_key and idx + 1 < len(chain):
            next_key = chain[idx + 1]
            break
    if next_key is not None:
        _, next_name, next_desc = next_key
        for ab in attr_bodies:
            for call in ab.calls:
                if (call.name == next_name and call.descriptor == next_desc) or any(
                    lt.impl_name == next_name and lt.impl_descriptor == next_desc
                    for lt in call.lambda_targets
                ):
                    ln = _method_line_for_pc(ab, call.offset)
                    if ln is not None:
                        return ln
    for ab in attr_bodies:
        ln = _method_start_line(ab)
        if ln is not None:
            return ln
    return None


def _is_call_guarded_by_folia_catch(body: JavapMethod, call: CallSite) -> bool:
    for h in body.exception_handlers:
        if h.start_pc <= call.offset < h.end_pc and h.catch_type in _FOLIA_GUARD_CATCH_TYPES:
            return True
    return False


def _skip_element_value(data: bytes, offset: int) -> int:
    _require_bytes(data, offset, 1, "annotation element_value")
    tag = chr(data[offset])
    offset += 1
    if tag in ("B", "C", "D", "F", "I", "J", "S", "Z", "s", "c"):
        _require_bytes(data, offset, 2, "annotation scalar")
        return offset + 2
    if tag == "e":
        _require_bytes(data, offset, 4, "annotation enum")
        return offset + 4
    if tag == "@":
        return _skip_annotation(data, offset)
    if tag == "[":
        _require_bytes(data, offset, 2, "annotation array")
        (num_vals,) = struct.unpack_from(">H", data, offset)
        offset += 2
        for _ in range(num_vals):
            offset = _skip_element_value(data, offset)
        return offset
    raise ValueError(f"Unknown annotation element_value tag '{tag}'")


def _skip_annotation(data: bytes, offset: int) -> int:
    _require_bytes(data, offset, 4, "annotation header")
    _type_idx, num_pairs = struct.unpack_from(">HH", data, offset)
    offset += 4
    for _ in range(num_pairs):
        _require_bytes(data, offset, 2, "annotation pair name")
        offset += 2  # element_name_index
        offset = _skip_element_value(data, offset)
    return offset


def _read_element_value_strings(data: bytes, offset: int, resolve_utf8) -> Tuple[List[str], int]:
    _require_bytes(data, offset, 1, "annotation element_value")
    tag = chr(data[offset])
    offset += 1
    if tag == "s":
        _require_bytes(data, offset, 2, "annotation string")
        (idx,) = struct.unpack_from(">H", data, offset)
        val = resolve_utf8(idx)
        return ([val] if val else []), offset + 2
    if tag in ("B", "C", "D", "F", "I", "J", "S", "Z", "c"):
        _require_bytes(data, offset, 2, "annotation scalar")
        return [], offset + 2
    if tag == "e":
        _require_bytes(data, offset, 4, "annotation enum")
        return [], offset + 4
    if tag == "@":
        return [], _skip_annotation(data, offset)
    if tag == "[":
        _require_bytes(data, offset, 2, "annotation array")
        (num_vals,) = struct.unpack_from(">H", data, offset)
        offset += 2
        collected: List[str] = []
        for _ in range(num_vals):
            sub_vals, offset = _read_element_value_strings(data, offset, resolve_utf8)
            collected.extend(sub_vals)
        return collected, offset
    raise ValueError(f"Unknown annotation element_value tag '{tag}'")


def _parse_runtime_annotations_with_suppress(
    data: bytes,
    offset: int,
    resolve_utf8,
) -> Tuple[List[str], List[Tuple[Tuple[str, ...], str]]]:
    annotations: List[str] = []
    suppress_rules: List[Tuple[Tuple[str, ...], str]] = []
    _require_bytes(data, offset, 2, "RuntimeAnnotations count")
    (num_annotations,) = struct.unpack_from(">H", data, offset)
    offset += 2
    for _ in range(num_annotations):
        _require_bytes(data, offset, 4, "RuntimeAnnotations entry")
        type_idx, num_pairs = struct.unpack_from(">HH", data, offset)
        offset += 4
        ann_desc = resolve_utf8(type_idx)
        if ann_desc:
            annotations.append(ann_desc)
        is_omni_suppress = ann_desc.endswith("/OmniSuppress;") or ann_desc == "LOmniSuppress;"
        sup_rule_ids: List[str] = []
        sup_reason = ""
        for _ in range(num_pairs):
            _require_bytes(data, offset, 2, "RuntimeAnnotations pair")
            (elem_name_idx,) = struct.unpack_from(">H", data, offset)
            offset += 2
            if is_omni_suppress:
                elem_name = resolve_utf8(elem_name_idx)
                vals, offset = _read_element_value_strings(data, offset, resolve_utf8)
                if elem_name in ("value", "rules"):
                    sup_rule_ids.extend(v.strip() for v in vals if v.strip())
                elif elem_name == "reason" and vals:
                    sup_reason = vals[0].strip()
            else:
                offset = _skip_element_value(data, offset)
        if is_omni_suppress and sup_rule_ids:
            suppress_rules.append(
                (tuple(sup_rule_ids), sup_reason or "Suppressed via @OmniSuppress in source.")
            )
    return annotations, suppress_rules


def _parse_runtime_annotations(data: bytes, offset: int, resolve_utf8) -> List[str]:
    anns, _ = _parse_runtime_annotations_with_suppress(data, offset, resolve_utf8)
    return anns


def parse_class_bytes(data: bytes, parse_code: bool = True) -> ClassSummary:
    """Parse a JVM Chapter 4 .class file (Java 8 through Java 25, constant pool tags 1..20) and method Code attributes."""
    if len(data) < 10 or data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Not a valid JVM classfile (missing 0xCAFEBABE magic)")

    minor, major, cp_count = struct.unpack_from(">HHH", data, 4)
    offset = 10
    cp: Dict[int, Tuple[int, Any]] = {}

    idx = 1
    while idx < cp_count:
        _require_bytes(data, offset, 1, f"constant pool tag[{idx}]")
        tag = data[offset]
        offset += 1
        if tag == 1:  # CONSTANT_Utf8
            _require_bytes(data, offset, 2, f"CONSTANT_Utf8 length[{idx}]")
            (length,) = struct.unpack_from(">H", data, offset)
            offset += 2
            _require_bytes(data, offset, length, f"CONSTANT_Utf8 bytes[{idx}]")
            val = data[offset : offset + length].decode("utf-8", errors="replace")
            offset += length
            cp[idx] = (tag, val)
        elif tag == 3:  # CONSTANT_Integer
            _require_bytes(data, offset, 4, f"CONSTANT_Integer[{idx}]")
            (ival,) = struct.unpack_from(">i", data, offset)
            offset += 4
            cp[idx] = (tag, ival)
        elif tag == 4:  # CONSTANT_Float
            _require_bytes(data, offset, 4, f"CONSTANT_Float[{idx}]")
            (fval,) = struct.unpack_from(">f", data, offset)
            offset += 4
            cp[idx] = (tag, fval)
        elif tag in (5, 6):  # CONSTANT_Long, CONSTANT_Double (2 slots)
            _require_bytes(data, offset, 8, f"CONSTANT_Long/Double[{idx}]")
            offset += 8
            cp[idx] = (tag, None)
            idx += 1
        elif tag in (7, 8, 16, 19, 20):  # Class, String, MethodType, Module, Package
            _require_bytes(data, offset, 2, f"CONSTANT_ref2[{idx}]")
            (ref,) = struct.unpack_from(">H", data, offset)
            offset += 2
            cp[idx] = (tag, ref)
        elif tag in (9, 10, 11, 12, 17, 18):  # Field/Method/InterfaceMethod/NAT/Dynamic/InvokeDynamic
            _require_bytes(data, offset, 4, f"CONSTANT_ref4[{idx}]")
            a, b = struct.unpack_from(">HH", data, offset)
            offset += 4
            cp[idx] = (tag, (a, b))
        elif tag == 15:  # CONSTANT_MethodHandle
            _require_bytes(data, offset, 3, f"CONSTANT_MethodHandle[{idx}]")
            ref_kind, ref_idx = struct.unpack_from(">BH", data, offset)
            offset += 3
            cp[idx] = (tag, (ref_kind, ref_idx))
        else:
            raise ValueError(f"Unsupported constant pool tag {tag} at index {idx}")
        idx += 1

    def resolve_utf8(i: int) -> str:
        entry = cp.get(i)
        return str(entry[1]) if entry and entry[0] == 1 else ""

    def resolve_class(i: int) -> str:
        entry = cp.get(i)
        if entry and entry[0] == 7:
            return resolve_utf8(int(entry[1]))
        return ""

    def resolve_nat(i: int) -> Tuple[str, str]:
        entry = cp.get(i)
        if entry and entry[0] == 12:
            n_idx, d_idx = entry[1]
            return resolve_utf8(n_idx), resolve_utf8(d_idx)
        return "", ""

    def resolve_method_type(i: int) -> str:
        entry = cp.get(i)
        if entry and entry[0] == 16:
            return resolve_utf8(int(entry[1]))
        return ""

    def resolve_method_handle(i: int) -> Optional[MethodHandleInfo]:
        entry = cp.get(i)
        if not entry or entry[0] != 15:
            return None
        ref_kind, ref_idx = entry[1]
        ref_entry = cp.get(ref_idx)
        if not ref_entry:
            return None
        ref_tag = ref_entry[0]
        if ref_kind in (1, 2, 3, 4) and ref_tag != 9:
            return None
        if ref_kind in (5, 8) and ref_tag != 10:
            return None
        if ref_kind in (6, 7) and ref_tag not in (10, 11):
            return None
        if ref_kind == 9 and ref_tag != 11:
            return None
        if ref_kind not in range(1, 10):
            return None
        c_idx, nat_idx = ref_entry[1]
        owner = resolve_class(c_idx)
        name, desc = resolve_nat(nat_idx)
        return MethodHandleInfo(
            reference_kind=int(ref_kind),
            owner=owner,
            name=name,
            descriptor=desc,
        )

    _require_bytes(data, offset, 8, "class header")
    access_flags, this_cls, super_cls, iface_count = struct.unpack_from(">HHHH", data, offset)
    offset += 8
    _require_bytes(data, offset, iface_count * 2, "interfaces")
    interfaces: List[str] = []
    for _ in range(iface_count):
        (if_idx,) = struct.unpack_from(">H", data, offset)
        offset += 2
        interfaces.append(resolve_class(if_idx))

    this_internal = resolve_class(this_cls)
    if not this_internal:
        raise ValueError("Invalid JVM classfile (empty this_class name)")

    summary = ClassSummary(
        internal_name=this_internal,
        super_name=resolve_class(super_cls),
        interfaces=interfaces,
        major_version=major,
        minor_version=minor,
        access_flags=access_flags,
    )

    for tag, val in cp.values():
        if tag == 1:
            summary.utf8_strings.append(str(val))
        elif tag == 3:
            summary.int_constants.append(int(val))
        elif tag == 8:
            sval = resolve_utf8(int(val))
            if sval:
                summary.string_literals.append(sval)
        elif tag in (10, 11):
            c_idx, nat_idx = val
            owner = resolve_class(c_idx)
            m_name, m_desc = resolve_nat(nat_idx)
            summary.method_refs.append((owner, m_name, m_desc))
        elif tag == 9:
            c_idx, nat_idx = val
            owner = resolve_class(c_idx)
            f_name, f_desc = resolve_nat(nat_idx)
            summary.field_refs.append((owner, f_name, f_desc))

    # Parse fields and methods, including RuntimeVisibleAnnotations and Code attributes.
    _require_bytes(data, offset, 2, "fields_count")
    (fields_count,) = struct.unpack_from(">H", data, offset)
    offset += 2
    for _ in range(fields_count):
        _require_bytes(data, offset, 8, "field_info")
        _f_acc, _f_name, _f_desc, attr_count = struct.unpack_from(">HHHH", data, offset)
        offset += 8
        for _ in range(attr_count):
            _require_bytes(data, offset, 6, "field attribute")
            _attr_name, attr_len = struct.unpack_from(">HI", data, offset)
            offset += 6
            _require_bytes(data, offset, attr_len, "field attribute payload")
            offset += attr_len

    _require_bytes(data, offset, 2, "methods_count")
    (methods_count,) = struct.unpack_from(">H", data, offset)
    offset += 2
    pending_code_attrs: List[Tuple[str, str, int, int]] = []
    for _ in range(methods_count):
        _require_bytes(data, offset, 8, "method_info")
        m_acc, m_name_idx, m_desc_idx, attr_count = struct.unpack_from(">HHHH", data, offset)
        offset += 8
        m_name = resolve_utf8(m_name_idx)
        m_desc = resolve_utf8(m_desc_idx)
        m_anns: List[str] = []
        m_sup: List[Tuple[Tuple[str, ...], str]] = []
        for _ in range(attr_count):
            _require_bytes(data, offset, 6, "method attribute")
            attr_name_idx, attr_len = struct.unpack_from(">HI", data, offset)
            attr_start = offset + 6
            _require_bytes(data, attr_start, attr_len, "method attribute payload")
            attr_name = resolve_utf8(attr_name_idx)
            if attr_name in ("RuntimeVisibleAnnotations", "RuntimeInvisibleAnnotations"):
                try:
                    anns, sups = _parse_runtime_annotations_with_suppress(data, attr_start, resolve_utf8)
                    m_anns.extend(anns)
                    m_sup.extend(sups)
                except (ValueError, struct.error):
                    pass
            elif attr_name == "Code" and parse_code:
                pending_code_attrs.append((m_name, m_desc, attr_start, attr_len))
            offset = attr_start + attr_len
        summary.methods.append(
            MethodMeta(
                name=m_name,
                descriptor=m_desc,
                access_flags=m_acc,
                annotations=m_anns,
                suppress_rules=m_sup,
            )
        )

    # Parse class-level attributes (BootstrapMethods and Runtime*Annotations) before decoding Code attributes.
    if offset + 2 <= len(data):
        (class_attr_count,) = struct.unpack_from(">H", data, offset)
        offset += 2
        for _ in range(class_attr_count):
            if offset + 6 > len(data):
                break
            attr_name_idx, attr_len = struct.unpack_from(">HI", data, offset)
            attr_start = offset + 6
            if attr_start + attr_len > len(data):
                break
            attr_name = resolve_utf8(attr_name_idx)
            if attr_name == "BootstrapMethods" and attr_len >= 2:
                (num_bsm,) = struct.unpack_from(">H", data, attr_start)
                bpos = attr_start + 2
                bsm_end = attr_start + attr_len
                for bsm_i in range(num_bsm):
                    if bpos + 4 > bsm_end:
                        break
                    bm_ref, num_args = struct.unpack_from(">HH", data, bpos)
                    bpos += 4
                    if bpos + num_args * 2 > bsm_end:
                        break
                    arg_indices = (
                        struct.unpack_from(f">{num_args}H", data, bpos) if num_args else ()
                    )
                    bpos += num_args * 2
                    summary.bootstrap_methods.append(
                        BootstrapMethodEntry(
                            index=bsm_i,
                            bootstrap_method=resolve_method_handle(bm_ref),
                            argument_indices=tuple(int(a) for a in arg_indices),
                        )
                    )
            elif attr_name in ("RuntimeVisibleAnnotations", "RuntimeInvisibleAnnotations"):
                try:
                    c_anns, c_sups = _parse_runtime_annotations_with_suppress(
                        data, attr_start, resolve_utf8
                    )
                    summary.annotations.extend(c_anns)
                    summary.suppress_rules.extend(c_sups)
                except (ValueError, struct.error):
                    pass
            offset = attr_start + attr_len

    for m_name, m_desc, attr_start, attr_len in pending_code_attrs:
        body = _parse_code_attribute(
            data,
            attr_start,
            attr_len,
            this_internal,
            m_name,
            m_desc,
            cp,
            resolve_utf8,
            resolve_class,
            resolve_nat,
            bootstrap_methods=summary.bootstrap_methods,
            resolve_method_handle=resolve_method_handle,
            resolve_method_type=resolve_method_type,
        )
        summary.method_bodies.append(body)

    return summary


# Fallback lightweight YAML parser when PyYAML is not installed.
def _fallback_parse_yaml(text: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    current_list_key: Optional[str] = None
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not raw.startswith(" ") and not raw.startswith("\t"):
            current_list_key = None
            if ":" in stripped:
                key, _, val = stripped.partition(":")
                key = key.strip()
                val = val.strip()
                if not val:
                    result[key] = []
                    current_list_key = key
                else:
                    if (val.startswith("'") and val.endswith("'")) or (
                        val.startswith('"') and val.endswith('"')
                    ):
                        val = val[1:-1]
                    if val.lower() == "true":
                        result[key] = True
                    elif val.lower() == "false":
                        result[key] = False
                    else:
                        result[key] = val
        elif current_list_key is not None and stripped.startswith("- "):
            item = stripped[2:].strip().strip("'\"")
            if isinstance(result.get(current_list_key), list):
                result[current_list_key].append(item)
    return result


def parse_yaml_safe(text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if yaml is not None:
        try:
            loaded = yaml.safe_load(text)
            if loaded is None:
                return {}, None
            if isinstance(loaded, dict):
                return loaded, None
            return None, f"YAML root is {type(loaded).__name__}, expected mapping"
        except Exception as exc:
            return None, f"YAML parse error: {exc}"
    return _fallback_parse_yaml(text), None


JAVAP_CLASS_RE = re.compile(
    r"^(?:public |protected |private |abstract |final |static |sealed |non-sealed )*"
    r"(?:class|interface|enum|record)\s+([A-Za-z0-9_$.]+)"
)
JAVAP_METHOD_DECL_RE = re.compile(r"^\s{2}([^;{}]+\([^)]*\)(?:\s+throws\s+[^;]+)?);$")
JAVAP_INSTR_RE = re.compile(r"^\s+(\d+):\s+([a-z0-9_]+)(?:\s+(.*))?$")
JAVAP_METHOD_COMMENT_RE = re.compile(
    r"//\s*(?:InterfaceMethod|Method)\s+(?:([A-Za-z0-9_/$;\[\]]+)\.)?\"?([A-Za-z0-9_$<>]+)\"?:(\S+)"
)
JAVAP_INVOKEDYNAMIC_CONCAT_RE = re.compile(r"//\s*InvokeDynamic\s+#\d+:makeConcatWithConstants:")
JAVAP_STRING_COMMENT_RE = re.compile(r"//\s*String\s+(.*)$")
JAVAP_INT_COMMENT_RE = re.compile(r"//\s*int\s+(-?\d+)")


def _extract_method_name_from_javap_decl(decl: str, class_simple: str) -> str:
    before_paren = decl.split("(", 1)[0].strip()
    tokens = before_paren.split()
    if not tokens:
        return "<unknown>"
    candidate = tokens[-1]
    if candidate == class_simple or candidate.endswith("." + class_simple):
        return "<init>"
    return candidate


def _parse_javap_output(stdout: str) -> Dict[str, List[JavapMethod]]:
    by_class: Dict[str, List[JavapMethod]] = {}
    current_class: Optional[str] = None
    current_simple: str = ""
    current_method: Optional[JavapMethod] = None
    in_code = False
    recent_int: Optional[int] = None

    for raw_line in stdout.splitlines():
        class_match = JAVAP_CLASS_RE.match(raw_line)
        if class_match:
            fqcn = class_match.group(1)
            current_class = fqcn.replace(".", "/")
            current_simple = fqcn.rsplit(".", 1)[-1]
            by_class.setdefault(current_class, [])
            current_method = None
            in_code = False
            recent_int = None
            continue

        if current_class is None:
            continue

        if raw_line.startswith("}"):
            current_class = None
            current_method = None
            in_code = False
            recent_int = None
            continue

        if raw_line.strip() == "Code:":
            in_code = True
            recent_int = None
            continue

        if raw_line.strip().startswith(("Exception table:", "LineNumberTable:", "LocalVariableTable:")):
            in_code = False
            continue

        m_match = JAVAP_METHOD_DECL_RE.match(raw_line)
        if m_match:
            sig = m_match.group(1).strip()
            m_name = _extract_method_name_from_javap_decl(sig, current_simple)
            current_method = JavapMethod(
                class_internal=current_class,
                name=m_name,
                signature=sig,
            )
            by_class[current_class].append(current_method)
            in_code = False
            recent_int = None
            continue

        if raw_line.strip() == "static {};":
            current_method = JavapMethod(
                class_internal=current_class,
                name="<clinit>",
                signature="static {}",
            )
            by_class[current_class].append(current_method)
            in_code = False
            recent_int = None
            continue

        if not in_code or current_method is None:
            continue

        instr = JAVAP_INSTR_RE.match(raw_line)
        if not instr:
            continue

        offset = int(instr.group(1))
        opcode = instr.group(2)
        rest = instr.group(3) or ""

        if opcode in ("ifnull", "ifnonnull"):
            current_method.has_null_check = True
        elif opcode.startswith("iconst_"):
            suffix = opcode.split("_", 1)[1]
            if suffix == "m1":
                recent_int = -1
            elif suffix.isdigit():
                recent_int = int(suffix)
        elif opcode in ("bipush", "sipush"):
            num_tok = rest.split()[0] if rest.split() else ""
            try:
                recent_int = int(num_tok)
            except ValueError:
                recent_int = None
        elif opcode in ("ldc", "ldc_w"):
            int_m = JAVAP_INT_COMMENT_RE.search(rest)
            if int_m:
                recent_int = int(int_m.group(1))
            str_m = JAVAP_STRING_COMMENT_RE.search(rest)
            if str_m:
                current_method.string_ldcs.append(str_m.group(1).strip())
        elif opcode == "invokedynamic":
            if JAVAP_INVOKEDYNAMIC_CONCAT_RE.search(rest):
                current_method.has_string_concat = True
            recent_int = None
        elif opcode in ("invokevirtual", "invokeinterface", "invokestatic", "invokespecial"):
            cm = JAVAP_METHOD_COMMENT_RE.search(rest)
            if cm:
                owner = cm.group(1) or current_class
                name = cm.group(2)
                desc = cm.group(3)
                current_method.calls.append(
                    CallSite(offset=offset, opcode=opcode, owner=owner, name=name, descriptor=desc)
                )
                if owner == "java/lang/StringBuilder" and name == "append":
                    current_method.has_string_concat = True
                if owner == "java/lang/String" and name == "format":
                    current_method.has_string_concat = True
                if recent_int is not None:
                    current_method.int_before_call.setdefault((owner, name), []).append(recent_int)
            recent_int = None
        else:
            if opcode not in ("dup", "aload_0", "aload_1", "aload_2", "aload_3", "aload"):
                recent_int = None

    return by_class


def run_javap_batch(jar_path: Path, internal_class_names: Sequence[str]) -> Dict[str, List[JavapMethod]]:
    javap_bin = shutil.which("javap")
    if not javap_bin or not internal_class_names:
        return {}

    unique_sorted = sorted(set(internal_class_names))
    results: Dict[str, List[JavapMethod]] = {}
    batch_size = 48

    for start in range(0, len(unique_sorted), batch_size):
        chunk = unique_sorted[start : start + batch_size]
        dot_names = [name.replace("/", ".") for name in chunk]
        cmd = [javap_bin, "-cp", str(jar_path), "-c", "-p", *dot_names]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.stdout:
                parsed = _parse_javap_output(proc.stdout)
                results.update(parsed)
        except (subprocess.TimeoutExpired, OSError):
            continue

    return results


# Prefix catalogs for PKG-001..PKG-004.
PKG_001_PREFIXES: Tuple[str, ...] = (
    "org/bukkit/",
    "io/papermc/",
    "net/minecraft/",
    "com/destroystokyo/paper/",
)

PKG_002_PREFIXES: Tuple[str, ...] = (
    "net/kyori/adventure/",
    "com/google/gson/",
    "com/google/common/",
    "org/yaml/snakeyaml/",
    "org/slf4j/",
    "io/netty/",
)

PKG_003_PREFIXES: Tuple[str, ...] = (
    "com/zaxxer/hikari/",
    "org/mariadb/",
    "com/mysql/",
    "org/postgresql/",
    "org/xerial/sqlite/",
    "org/sqlite/",
    "com/github/retrooper/packetevents/",
    "org/bstats/",
    "com/tcoded/folialib/",
    "dev/jorel/commandapi/",
)

PKG_004_PREFIXES: Tuple[str, ...] = (
    "kotlin/",
    "kotlinx/",
)

JDBC_CALL_OWNERS: frozenset[str] = frozenset(
    {
        "java/sql/DriverManager",
        "javax/sql/DataSource",
        "java/sql/Connection",
        "java/sql/PreparedStatement",
        "java/sql/Statement",
        "java/sql/CallableStatement",
    }
)

JDBC_CALL_NAMES: frozenset[str] = frozenset(
    {
        "getConnection",
        "prepareStatement",
        "execute",
        "executeQuery",
        "executeUpdate",
        "executeBatch",
        "executeLargeUpdate",
    }
)

HTTP_BLOCKING_CALLS: frozenset[Tuple[str, str]] = frozenset(
    {
        ("java/net/http/HttpClient", "send"),
        ("java/net/URL", "openStream"),
        ("java/net/URLConnection", "getInputStream"),
        ("java/net/HttpURLConnection", "getInputStream"),
        ("java/net/HttpURLConnection", "getResponseCode"),
        ("okhttp3/Call", "execute"),
    }
)

BLOCKING_SYNC_CALLS: frozenset[Tuple[str, str]] = frozenset(
    {
        ("java/lang/Thread", "sleep"),
        ("java/util/concurrent/CompletableFuture", "join"),
        ("java/util/concurrent/CompletableFuture", "get"),
        ("java/util/concurrent/Future", "get"),
    }
)

WORLD_REGION_READ_CALLS: frozenset[Tuple[str, str]] = frozenset(
    {
        ("org/bukkit/Chunk", "getEntities"),
        ("org/bukkit/World", "getEntities"),
        ("org/bukkit/World", "getNearbyEntities"),
        ("org/bukkit/World", "getBlockAt"),
        ("org/bukkit/Location", "getBlock"),
    }
)

BUKKIT_MUTATOR_NAMES: frozenset[str] = frozenset(
    {
        "setType",
        "setBlockData",
        "teleport",
        "damage",
        "setHealth",
        "openInventory",
        "closeInventory",
        "setItem",
        "addItem",
        "removeItem",
        "spawnEntity",
        "dropItem",
        "dropItemNaturally",
        "setVelocity",
        "remove",
        "kick",
        "kickPlayer",
        "setGameMode",
    }
)

SCHEDULER_HANDOFF_NAMES: frozenset[str] = frozenset(
    {
        "getRegionScheduler",
        "getEntityScheduler",
        "getGlobalRegionScheduler",
        "getAsyncScheduler",
        "runEntity",
        "runRegion",
        "runGlobal",
        "runAsync",
        "runAtEntity",
        "runAtLocation",
        "execute",
    }
)

TELEPORT_OWNERS: frozenset[str] = frozenset(
    {
        "org/bukkit/entity/Entity",
        "org/bukkit/entity/LivingEntity",
        "org/bukkit/entity/HumanEntity",
        "org/bukkit/entity/Player",
        "org/bukkit/entity/Damageable",
    }
)

PACKET_LISTENER_TYPES: frozenset[str] = frozenset(
    {
        "com/github/retrooper/packetevents/event/PacketListener",
        "com/github/retrooper/packetevents/event/PacketListenerAbstract",
        "com/github/retrooper/packetevents/event/SimplePacketListenerAbstract",
    }
)

LIBRARY_GROUP_PREFIX_MAP: Dict[str, Tuple[str, ...]] = {
    "com.zaxxer": ("com/zaxxer/hikari/",),
    "org.xerial": ("org/sqlite/", "org/xerial/sqlite/"),
    "com.google.code.gson": ("com/google/gson/",),
    "com.google.guava": ("com/google/common/",),
    "org.mariadb.jdbc": ("org/mariadb/",),
    "com.mysql": ("com/mysql/",),
    "org.postgresql": ("org/postgresql/",),
    "org.jetbrains.kotlin": ("kotlin/",),
    "org.jetbrains.kotlinx": ("kotlinx/",),
}


def _strip_mrjar_prefix(entry_name: str) -> str:
    return MRJAR_PREFIX_RE.sub("", entry_name)


def _normalize_jar_name(jar_name: str, plugin_name: Optional[str] = None) -> str:
    if plugin_name and str(plugin_name).strip():
        return str(plugin_name).strip()
    name = Path(jar_name).name
    if name.lower().endswith(".jar"):
        stem = name[:-4]
        stripped = JAR_VERSION_SUFFIX_RE.sub("", stem)
        return stripped or stem
    return jar_name


def _make_finding(
    rule_id: str,
    jar_name: str,
    jar_path: str,
    location: str,
    message: str,
    severity: Optional[str] = None,
    class_name: Optional[str] = None,
    method_name: Optional[str] = None,
    evidence: Optional[str] = None,
    line: Optional[int] = None,
) -> Finding:
    spec = RULE_CATALOG[rule_id]
    return Finding(
        rule_id=rule_id,
        severity=severity or spec.default_severity,
        category=spec.category,
        jar_name=jar_name,
        jar_path=jar_path,
        location=location,
        message=message,
        remediation=spec.remediation,
        class_name=class_name,
        method_name=method_name,
        evidence=evidence,
        line=line,
    )


def _is_folia_compat_wrapper(
    cls: ClassSummary,
    all_classes: Dict[str, ClassSummary],
) -> bool:
    lower = cls.internal_name.lower()
    if "folialib" in lower or "universalscheduler" in lower:
        return True

    # Check both this class and its enclosing outer class for Folia runtime detection + region scheduler support.
    candidates = [cls]
    if "$" in cls.internal_name:
        outer_name = cls.internal_name.split("$", 1)[0]
        outer = all_classes.get(outer_name)
        if outer is not None:
            candidates.append(outer)

    has_folia_detect = False
    has_folia_api = False
    for c in candidates:
        for s in c.string_literals + c.utf8_strings:
            if "RegionizedServer" in s:
                has_folia_detect = True
            if (
                "getRegionScheduler" in s
                or "getEntityScheduler" in s
                or "getGlobalRegionScheduler" in s
            ):
                has_folia_api = True
    return has_folia_detect and has_folia_api


def _implements_or_extends(
    cls: ClassSummary,
    target_internal: str,
    all_classes: Dict[str, ClassSummary],
) -> bool:
    visited: Set[str] = set()
    queue: List[ClassSummary] = [cls]
    while queue:
        cur = queue.pop(0)
        if cur.internal_name in visited:
            continue
        visited.add(cur.internal_name)
        if cur.super_name == target_internal or target_internal in cur.interfaces:
            return True
        if cur.super_name in all_classes:
            queue.append(all_classes[cur.super_name])
        for iface in cur.interfaces:
            if iface in all_classes:
                queue.append(all_classes[iface])
    return False


def _build_subtype_map(classes: Dict[str, ClassSummary]) -> Dict[str, Set[str]]:
    """Map each in-JAR superclass/interface to all direct and transitive subclasses inside the JAR."""
    direct: Dict[str, Set[str]] = {}
    for cls_name, cls in classes.items():
        if cls.super_name in classes:
            direct.setdefault(cls.super_name, set()).add(cls_name)
        for iface in cls.interfaces:
            if iface in classes:
                direct.setdefault(iface, set()).add(cls_name)

    transitive: Dict[str, Set[str]] = {}
    for parent in direct:
        seen: Set[str] = set()
        queue = list(direct[parent])
        while queue:
            cur = queue.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            for child in direct.get(cur, ()):
                if child not in seen:
                    queue.append(child)
        transitive[parent] = seen
    return transitive


def _build_method_index(
    parsed_entries: Sequence[Tuple[str, ClassSummary]],
) -> Tuple[
    Dict[Tuple[str, str, str], List[JavapMethod]],
    Dict[Tuple[str, str], List[JavapMethod]],
    Dict[str, str],
]:
    """Index all method bodies across base and META-INF/versions/* overrides by (class, name, desc) and (class, name)."""
    exact: Dict[Tuple[str, str, str], List[JavapMethod]] = {}
    by_name: Dict[Tuple[str, str], List[JavapMethod]] = {}
    entry_by_class: Dict[str, str] = {}
    # Sort base entries before META-INF/versions/* so base bodies come first while versioned overrides are retained.
    ordered_entries = sorted(
        parsed_entries,
        key=lambda item: (1 if item[0].startswith("META-INF/versions/") else 0, item[0]),
    )
    for entry_name, cls in ordered_entries:
        if cls.internal_name not in entry_by_class or not entry_name.startswith("META-INF/versions/"):
            entry_by_class[cls.internal_name] = entry_name
        for body in cls.method_bodies:
            key = (cls.internal_name, body.name, body.signature)
            exact.setdefault(key, []).append(body)
            by_name.setdefault((cls.internal_name, body.name), []).append(body)
    return exact, by_name, entry_by_class


_SYNC_SCHEDULER_METHODS: Dict[str, frozenset[str]] = {
    "org/bukkit/scheduler/BukkitScheduler": frozenset(
        {
            "runTask",
            "runTaskLater",
            "runTaskTimer",
            "scheduleSyncDelayedTask",
            "scheduleSyncRepeatingTask",
            "callSyncMethod",
        }
    ),
    "io/papermc/paper/threadedregions/scheduler/GlobalRegionScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
    "io/papermc/paper/threadedregions/scheduler/RegionScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
    "io/papermc/paper/threadedregions/scheduler/EntityScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
}

_ASYNC_EXECUTOR_METHODS: Dict[str, frozenset[str]] = {
    "org/bukkit/scheduler/BukkitScheduler": frozenset(
        {
            "runTaskAsynchronously",
            "runTaskLaterAsynchronously",
            "runTaskTimerAsynchronously",
            "scheduleAsyncDelayedTask",
            "scheduleAsyncRepeatingTask",
        }
    ),
    "io/papermc/paper/threadedregions/scheduler/AsyncScheduler": frozenset(
        {"runNow", "runDelayed", "runAtFixedRate"}
    ),
    "java/util/concurrent/CompletableFuture": frozenset(
        {
            "runAsync",
            "supplyAsync",
            "thenApplyAsync",
            "thenAcceptAsync",
            "thenRunAsync",
            "thenComposeAsync",
            "whenCompleteAsync",
            "handleAsync",
            "exceptionallyAsync",
        }
    ),
    "java/util/concurrent/CompletionStage": frozenset(
        {
            "thenApplyAsync",
            "thenAcceptAsync",
            "thenRunAsync",
            "thenComposeAsync",
            "whenCompleteAsync",
            "handleAsync",
            "exceptionallyAsync",
        }
    ),
    "java/util/concurrent/Executor": frozenset({"execute"}),
    "java/util/concurrent/ExecutorService": frozenset(
        {"execute", "submit", "invokeAll", "invokeAny"}
    ),
    "java/util/concurrent/ScheduledExecutorService": frozenset(
        {
            "execute",
            "submit",
            "schedule",
            "scheduleAtFixedRate",
            "scheduleWithFixedDelay",
            "invokeAll",
            "invokeAny",
        }
    ),
    "java/util/concurrent/AbstractExecutorService": frozenset(
        {"execute", "submit", "invokeAll", "invokeAny"}
    ),
    "java/util/concurrent/ThreadPoolExecutor": frozenset(
        {"execute", "submit", "invokeAll", "invokeAny"}
    ),
    "java/util/concurrent/ScheduledThreadPoolExecutor": frozenset(
        {"execute", "submit", "schedule", "scheduleAtFixedRate", "scheduleWithFixedDelay"}
    ),
    "java/util/concurrent/ForkJoinPool": frozenset(
        {"execute", "submit", "invokeAll", "invokeAny"}
    ),
    "java/lang/Thread": frozenset({"<init>"}),
}

_DEFERRED_COMPLETION_METHODS: Dict[str, frozenset[str]] = {
    "java/util/concurrent/CompletableFuture": frozenset(
        {
            "thenAccept",
            "thenApply",
            "thenRun",
            "thenCompose",
            "whenComplete",
            "handle",
            "exceptionally",
            "acceptEither",
            "applyToEither",
            "thenAcceptBoth",
            "thenCombine",
            "runAfterBoth",
            "runAfterEither",
        }
    ),
    "java/util/concurrent/CompletionStage": frozenset(
        {
            "thenAccept",
            "thenApply",
            "thenRun",
            "thenCompose",
            "whenComplete",
            "handle",
            "exceptionally",
            "acceptEither",
            "applyToEither",
            "thenAcceptBoth",
            "thenCombine",
            "runAfterBoth",
            "runAfterEither",
        }
    ),
}

_SCHEDULER_WRAPPER_SUFFIXES: Tuple[str, ...] = (
    "OmniScheduler",
    "FoliaLib",
    "PlatformScheduler",
    "TaskScheduler",
    "ServerImplementation",
    "TaskDispatcher",
    "FoliaTaskDispatcher",
)

_SYNC_WRAPPER_METHOD_NAMES: frozenset[str] = frozenset(
    {
        "runGlobal",
        "runGlobalDelayed",
        "runGlobalTimer",
        "runRegion",
        "runRegionDelayed",
        "runRegionTimer",
        "runEntity",
        "runEntityDelayed",
        "runEntityTimer",
        "runNextTick",
        "runAtEntity",
        "runAtLocation",
        "runLater",
        "runTimer",
        "runSync",
        "runSyncLater",
        "runSyncTimer",
        "runTask",
        "runTaskLater",
        "runTaskTimer",
    }
)

_INLINE_CONSUMER_OWNERS: Dict[str, frozenset[str]] = {
    "java/lang/Runnable": frozenset({"run"}),
    "java/lang/Iterable": frozenset({"forEach"}),
    "java/util/Collection": frozenset({"removeIf", "forEach"}),
    "java/util/List": frozenset({"forEach", "replaceAll", "sort"}),
    "java/util/Set": frozenset({"forEach", "removeIf"}),
    "java/util/Arrays": frozenset({"sort"}),
    "java/util/Map": frozenset(
        {"forEach", "compute", "computeIfAbsent", "computeIfPresent", "merge", "replaceAll"}
    ),
    "java/util/HashMap": frozenset(
        {"forEach", "compute", "computeIfAbsent", "computeIfPresent", "merge", "replaceAll"}
    ),
    "java/util/LinkedHashMap": frozenset(
        {"forEach", "compute", "computeIfAbsent", "computeIfPresent", "merge", "replaceAll"}
    ),
    "java/util/concurrent/ConcurrentHashMap": frozenset(
        {"forEach", "compute", "computeIfAbsent", "computeIfPresent", "merge", "replaceAll"}
    ),
    "java/util/Optional": frozenset(
        {"ifPresent", "ifPresentOrElse", "map", "flatMap", "filter", "orElseGet", "orElseThrow", "or"}
    ),
    "java/util/Objects": frozenset({"requireNonNull", "requireNonNullElseGet"}),
}

_INLINE_STREAM_OWNERS: frozenset[str] = frozenset(
    {
        "java/util/stream/Stream",
        "java/util/stream/IntStream",
        "java/util/stream/LongStream",
        "java/util/stream/DoubleStream",
    }
)


_FOLIA_NON_REGION_SCHEDULER_METHODS: Dict[str, frozenset[str]] = {
    "io/papermc/paper/threadedregions/scheduler/GlobalRegionScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
    "io/papermc/paper/threadedregions/scheduler/AsyncScheduler": frozenset(
        {"runNow", "runDelayed", "runAtFixedRate"}
    ),
}

_FOLIA_REGION_SCHEDULER_METHODS: Dict[str, frozenset[str]] = {
    "io/papermc/paper/threadedregions/scheduler/RegionScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
    "io/papermc/paper/threadedregions/scheduler/EntityScheduler": frozenset(
        {"run", "execute", "runDelayed", "runAtFixedRate"}
    ),
}

_FOLIA_REGION_WRAPPER_METHOD_NAMES: frozenset[str] = frozenset(
    {
        "runRegion",
        "runRegionDelayed",
        "runRegionTimer",
        "runEntity",
        "runEntityDelayed",
        "runEntityTimer",
        "runAtEntity",
        "runAtLocation",
    }
)

_FOLIA_CURRENT_TICK_OWNERS: frozenset[str] = frozenset(
    {
        "org/bukkit/Bukkit",
        "org/bukkit/Server",
    }
)


def _is_folia_region_handoff(call: CallSite) -> bool:
    """Return True when a call dispatches work onto a ticking Folia region or entity thread."""
    region_set = _FOLIA_REGION_SCHEDULER_METHODS.get(call.owner)
    if region_set is not None and call.name in region_set:
        return True
    if call.lambda_targets:
        simple_owner = call.owner.rsplit("/", 1)[-1]
        is_wrapper_owner = simple_owner.endswith(_SCHEDULER_WRAPPER_SUFFIXES) or (
            "scheduler" in call.owner.lower()
        )
        if is_wrapper_owner and call.name in _FOLIA_REGION_WRAPPER_METHOD_NAMES:
            return True
    return False


def _classify_lambda_call(call: CallSite, classes: Dict[str, ClassSummary]) -> str:
    """Classify a CallSite carrying lambda arguments into SYNC_SCHEDULER, ASYNC_EXECUTOR, DEFERRED_COMPLETION, INLINE_CONTEXT_PRESERVING, or UNKNOWN."""
    owner = call.owner
    name = call.name
    lower_name = name.lower()

    sync_set = _SYNC_SCHEDULER_METHODS.get(owner)
    if sync_set is not None and name in sync_set:
        return "SYNC_SCHEDULER"

    async_set = _ASYNC_EXECUTOR_METHODS.get(owner)
    if async_set is not None and name in async_set:
        return "ASYNC_EXECUTOR"

    def_set = _DEFERRED_COMPLETION_METHODS.get(owner)
    if def_set is not None and name in def_set:
        return "DEFERRED_COMPLETION"

    simple_owner = owner.rsplit("/", 1)[-1]
    is_wrapper_owner = simple_owner.endswith(_SCHEDULER_WRAPPER_SUFFIXES) or (
        "scheduler" in owner.lower()
    )
    if is_wrapper_owner:
        if "async" in lower_name:
            return "ASYNC_EXECUTOR"
        if name in _SYNC_WRAPPER_METHOD_NAMES:
            return "SYNC_SCHEDULER"

    if owner in classes and _implements_or_extends(
        classes[owner], "java/util/concurrent/Executor", classes
    ):
        if name in ("execute", "submit", "schedule", "scheduleAtFixedRate", "scheduleWithFixedDelay"):
            return "ASYNC_EXECUTOR"

    inline_set = _INLINE_CONSUMER_OWNERS.get(owner)
    if inline_set is not None and name in inline_set:
        return "INLINE_CONTEXT_PRESERVING"
    if owner.startswith("java/util/function/") or owner in _INLINE_STREAM_OWNERS:
        return "INLINE_CONTEXT_PRESERVING"

    return "UNKNOWN"


def _resolve_method_key_in_jar(
    owner: str,
    name: str,
    descriptor: str,
    expand_subtypes: bool,
    classes: Dict[str, ClassSummary],
    subtypes: Dict[str, Set[str]],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
) -> List[Tuple[str, str, str]]:
    if owner not in classes:
        return []
    targets: List[Tuple[str, str, str]] = []
    seen: Set[Tuple[str, str, str]] = set()

    def _add(k: Tuple[str, str, str]) -> None:
        if k in exact_methods and k not in seen:
            seen.add(k)
            targets.append(k)

    direct_key = (owner, name, descriptor)
    if direct_key in exact_methods:
        _add(direct_key)
    else:
        cur_owner = owner
        visited_anc: Set[str] = {cur_owner}
        while cur_owner in classes:
            sup = classes[cur_owner].super_name
            if not sup or sup in visited_anc or sup not in classes:
                break
            visited_anc.add(sup)
            anc_key = (sup, name, descriptor)
            if anc_key in exact_methods:
                _add(anc_key)
                break
            cur_owner = sup

    if expand_subtypes:
        for sub in subtypes.get(owner, ()):
            _add((sub, name, descriptor))

    return targets


def _resolve_lambda_targets(
    call: CallSite,
    classes: Dict[str, ClassSummary],
    subtypes: Dict[str, Set[str]],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
) -> List[Tuple[str, str, str]]:
    """Resolve LambdaMetafactory targets attached to a CallSite to concrete in-JAR method keys."""
    if not call.lambda_targets:
        return []
    targets: List[Tuple[str, str, str]] = []
    seen: Set[Tuple[str, str, str]] = set()
    for lt in call.lambda_targets:
        if lt.impl_owner not in classes:
            continue
        expand = lt.impl_ref_kind in (5, 9) and not lt.impl_name.startswith("lambda$")
        for k in _resolve_method_key_in_jar(
            lt.impl_owner,
            lt.impl_name,
            lt.impl_descriptor,
            expand,
            classes,
            subtypes,
            exact_methods,
        ):
            if k not in seen:
                seen.add(k)
                targets.append(k)
    return targets


def _resolve_in_jar_targets(
    call: CallSite,
    classes: Dict[str, ClassSummary],
    subtypes: Dict[str, Set[str]],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
) -> List[Tuple[str, str, str]]:
    """Resolve a direct invoke instruction to concrete in-JAR method keys."""
    if call.name.startswith("lambda$") or call.owner not in classes:
        return []
    return _resolve_method_key_in_jar(
        call.owner,
        call.name,
        call.descriptor,
        call.opcode in ("invokevirtual", "invokeinterface"),
        classes,
        subtypes,
        exact_methods,
    )


def _trace_interprocedural_reachable(
    seed_key: Tuple[str, str, str],
    classes: Dict[str, ClassSummary],
    subtypes: Dict[str, Set[str]],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
    max_depth: int = 12,
    mode: str = "sync",
) -> Dict[Tuple[str, str, str], List[Tuple[str, str, str]]]:
    """BFS over the whole-JAR call graph (direct calls + classified invokedynamic lambdas)."""
    if seed_key not in exact_methods:
        return {}
    paths: Dict[Tuple[str, str, str], List[Tuple[str, str, str]]] = {seed_key: [seed_key]}
    queue: List[Tuple[Tuple[str, str, str], int]] = [(seed_key, 0)]
    while queue:
        cur_key, depth = queue.pop(0)
        if depth >= max_depth:
            continue
        bodies = exact_methods.get(cur_key)
        if not bodies:
            continue
        cur_path = paths[cur_key]
        for body in bodies:
            for call in body.calls:
                # In non_region traversal, stop cleanly at EntityScheduler / RegionScheduler handoffs.
                if mode == "non_region" and _is_folia_region_handoff(call):
                    continue
                lambda_cat = (
                    _classify_lambda_call(call, classes) if call.lambda_targets else "NONE"
                )
                # In async traversal, never follow into a SYNC_SCHEDULER wrapper call or its lambdas.
                if mode == "async" and lambda_cat == "SYNC_SCHEDULER":
                    continue
                next_targets: List[Tuple[str, str, str]] = []
                # For sync/async scheduler wrappers with lambdas, traverse lambda targets per policy
                # rather than diving into wrapper implementation internals.
                if lambda_cat not in ("SYNC_SCHEDULER", "ASYNC_EXECUTOR"):
                    next_targets.extend(
                        _resolve_in_jar_targets(call, classes, subtypes, exact_methods)
                    )
                if call.lambda_targets:
                    if mode == "sync" and lambda_cat in (
                        "SYNC_SCHEDULER",
                        "INLINE_CONTEXT_PRESERVING",
                    ):
                        next_targets.extend(
                            _resolve_lambda_targets(call, classes, subtypes, exact_methods)
                        )
                    elif mode == "async" and lambda_cat in (
                        "ASYNC_EXECUTOR",
                        "INLINE_CONTEXT_PRESERVING",
                        "DEFERRED_COMPLETION",
                    ):
                        next_targets.extend(
                            _resolve_lambda_targets(call, classes, subtypes, exact_methods)
                        )
                    elif mode == "non_region":
                        non_region_set = _FOLIA_NON_REGION_SCHEDULER_METHODS.get(call.owner)
                        if (non_region_set is not None and call.name in non_region_set) or lambda_cat in (
                            "ASYNC_EXECUTOR",
                            "INLINE_CONTEXT_PRESERVING",
                            "DEFERRED_COMPLETION",
                        ):
                            next_targets.extend(
                                _resolve_lambda_targets(call, classes, subtypes, exact_methods)
                            )
                for tgt in next_targets:
                    if tgt not in paths:
                        paths[tgt] = cur_path + [tgt]
                        queue.append((tgt, depth + 1))
    return paths


def _format_call_chain(
    chain: Sequence[Tuple[str, str, str]],
    sink_label: str,
) -> str:
    parts = [f"{cls.rsplit('/', 1)[-1]}.{m}" for cls, m, _ in chain]
    parts.append(sink_label)
    return " -> ".join(parts)


def _trace_transitive_client_ref(
    entry_internal: str,
    classes: Dict[str, ClassSummary],
    subtypes: Dict[str, Set[str]],
    exact_methods: Dict[Tuple[str, str, str], List[JavapMethod]],
) -> Optional[Tuple[str, str]]:
    """Return (offending_class_dot, client_ref) if entry_internal or any transitively called in-JAR class references net/minecraft/client/."""
    visited_cls: Set[str] = set()
    queue: List[str] = [entry_internal]
    while queue:
        cur = queue.pop(0)
        if cur in visited_cls or cur not in classes:
            continue
        visited_cls.add(cur)
        cls = classes[cur]
        for s in cls.utf8_strings:
            if "net/minecraft/client/" in s:
                return cur.replace("/", "."), s
        # Follow direct method body calls as well as constant-pool method_refs to in-JAR helpers.
        for body in cls.method_bodies:
            for call in body.calls:
                for tgt_cls, _, _ in _resolve_in_jar_targets(call, classes, subtypes, exact_methods):
                    if tgt_cls not in visited_cls:
                        queue.append(tgt_cls)
        for owner, _m_name, _m_desc in cls.method_refs:
            if owner in classes and owner not in visited_cls:
                queue.append(owner)
    return None


def _compute_reachable_methods(
    class_internal: str,
    jp_methods: Sequence[JavapMethod],
    seed_names: Set[str],
) -> Set[str]:
    """Compute same-class methods synchronously reachable from seed entrypoints (ignoring async lambdas)."""
    by_name: Dict[str, List[JavapMethod]] = {}
    for jm in jp_methods:
        by_name.setdefault(jm.name, []).append(jm)

    reachable: Set[str] = set()
    queue: List[str] = [name for name in seed_names if name in by_name]
    while queue:
        cur = queue.pop(0)
        if cur in reachable:
            continue
        reachable.add(cur)
        for jm in by_name.get(cur, []):
            for call in jm.calls:
                if call.owner == class_internal and not call.name.startswith("lambda$"):
                    if call.name not in reachable and call.name in by_name:
                        queue.append(call.name)
    return reachable


def _is_spanish_resource(entry_name: str) -> bool:
    normalized = entry_name.replace("\\", "/").lower()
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


def _check_policy_text(
    text: str,
    source_label: str,
    is_spanish: bool,
    jar_name: str,
    jar_path: str,
) -> List[Finding]:
    if omni_lint is None:
        return []
    del is_spanish  # omni_lint.lint_text derives Spanish locale handling from file_path.
    findings: List[Finding] = []
    seen_keys: Set[Tuple[str, str]] = set()
    for v in omni_lint.lint_text(text, file_path=source_label):
        if v.category not in {"legacy-brand", "vietnamese", "vn-payment"}:
            continue
        dedup_key = (v.rule_id, v.category)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        findings.append(
            _make_finding(
                "DESC-010",
                jar_name,
                jar_path,
                source_label,
                f"{v.message} (in {source_label}:{v.line})",
                evidence=v.snippet,
                line=v.line,
            )
        )
    return findings


def _check_packaging_rules(
    zf: zipfile.ZipFile,
    jar_name: str,
    jar_path: str,
) -> Tuple[List[Finding], Set[str]]:
    findings: List[Finding] = []
    infos = zf.infolist()
    name_counts: Dict[str, int] = {}
    all_names: Set[str] = set()

    for info in infos:
        name = info.filename
        all_names.add(name)
        if not info.is_dir():
            name_counts[name] = name_counts.get(name, 0) + 1

    # PKG-001..PKG-004 prefix scans (including Multi-Release META-INF/versions/* entries, deduplicated per prefix).
    def scan_prefix_group(rule_id: str, prefixes: Tuple[str, ...], desc_label: str) -> None:
        for prefix in prefixes:
            matched = sorted(
                n
                for n in all_names
                if n.endswith(".class") and _strip_mrjar_prefix(n).startswith(prefix)
            )
            if matched:
                mrjar_note = " (including META-INF/versions)" if any(
                    m.startswith("META-INF/versions/") for m in matched
                ) else ""
                findings.append(
                    _make_finding(
                        rule_id,
                        jar_name,
                        jar_path,
                        matched[0],
                        f"Found {len(matched)} {desc_label} class(es) under '{prefix}'{mrjar_note}.",
                        evidence=matched[0],
                    )
                )

    scan_prefix_group("PKG-001", PKG_001_PREFIXES, "shaded server platform")
    scan_prefix_group("PKG-002", PKG_002_PREFIXES, "unrelocated runtime library")
    scan_prefix_group("PKG-003", PKG_003_PREFIXES, "unrelocated third-party library")
    scan_prefix_group("PKG-004", PKG_004_PREFIXES, "unrelocated Kotlin")

    # PKG-005: Duplicate archive entries or shaded JDBC driver missing service file.
    duplicates = [n for n, count in name_counts.items() if count > 1]
    if duplicates:
        findings.append(
            _make_finding(
                "PKG-005",
                jar_name,
                jar_path,
                duplicates[0],
                f"JAR contains {len(duplicates)} duplicate entry path(s) (e.g. '{duplicates[0]}').",
                evidence=", ".join(sorted(duplicates)[:5]),
            )
        )

    jdbc_driver_classes = [
        n
        for n in all_names
        if n.endswith(".class")
        and any(
            marker in n.lower()
            for marker in ("sqlite/jdbc.class", "mariadb/jdbc/driver.class", "mysql/cj/jdbc/driver.class", "postgresql/driver.class")
        )
    ]
    if jdbc_driver_classes:
        service_path = "META-INF/services/java.sql.Driver"
        if service_path not in all_names:
            findings.append(
                _make_finding(
                    "PKG-005",
                    jar_name,
                    jar_path,
                    service_path,
                    f"Shaded JDBC driver ({jdbc_driver_classes[0]}) present without {service_path}.",
                    evidence=jdbc_driver_classes[0],
                )
            )
        else:
            svc_text = zf.read(service_path).decode("utf-8", errors="replace")
            svc_lines = [ln.strip() for ln in svc_text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            if not svc_lines:
                findings.append(
                    _make_finding(
                        "PKG-005",
                        jar_name,
                        jar_path,
                        service_path,
                        f"{service_path} is empty despite shaded JDBC driver classes.",
                        evidence=jdbc_driver_classes[0],
                    )
                )

    # PKG-006: Signature file leaks.
    sig_files = sorted(
        n
        for n in all_names
        if n.upper().startswith("META-INF/")
        and n.upper().endswith((".SF", ".DSA", ".RSA"))
    )
    if sig_files:
        findings.append(
            _make_finding(
                "PKG-006",
                jar_name,
                jar_path,
                sig_files[0],
                f"Found {len(sig_files)} leaked signature metadata file(s) in META-INF ({', '.join(sig_files[:4])}).",
                evidence=", ".join(sig_files[:4]),
            )
        )

    return findings, all_names


def _extract_fabric_entrypoints(raw_entry: Any) -> List[str]:
    results: List[str] = []
    if isinstance(raw_entry, str):
        results.append(raw_entry)
    elif isinstance(raw_entry, dict) and isinstance(raw_entry.get("value"), str):
        results.append(raw_entry["value"])
    elif isinstance(raw_entry, list):
        for item in raw_entry:
            results.extend(_extract_fabric_entrypoints(item))
    return results


def _is_exact_mc_version_pin(spec: str) -> bool:
    return bool(re.match(r"^={0,2}\d+\.\d+(?:\.\d+)?$", spec.strip()))


def _corrupt_jar_summary(jar_path: Path, exc: Exception) -> JarAuditSummary:
    jar_name = jar_path.name
    jar_path_str = str(jar_path)
    size_bytes = jar_path.stat().st_size if jar_path.exists() else 0
    finding = _make_finding(
        "PKG-CORRUPT",
        jar_name,
        jar_path_str,
        jar_name,
        f"Corrupt or unreadable JAR archive '{jar_name}': {exc}",
        severity="ERROR",
        evidence=str(exc),
    )
    return JarAuditSummary(
        jar_name=jar_name,
        jar_path=jar_path_str,
        size_bytes=size_bytes,
        platform="corrupt",
        plugin_name=None,
        plugin_version=None,
        main_class=None,
        folia_supported=None,
        class_count=0,
        max_major_version=0,
        tier2_inspected_classes=0,
        elapsed_ms=0.0,
        error_count=1,
        warn_count=0,
        findings=[finding],
    )


def audit_single_jar(jar_path: Path, use_javap: bool = True) -> JarAuditSummary:
    t0 = time.perf_counter()
    jar_name = jar_path.name
    jar_path_str = str(jar_path)
    size_bytes = jar_path.stat().st_size if jar_path.exists() else 0
    findings: List[Finding] = []

    platform = "unknown"
    plugin_name: Optional[str] = None
    plugin_version: Optional[str] = None
    main_class: Optional[str] = None
    folia_supported: Optional[bool] = None

    with zipfile.ZipFile(jar_path, "r") as zf:
        pkg_findings, all_names = _check_packaging_rules(zf, jar_name, jar_path_str)
        findings.extend(pkg_findings)
        normalized_names: Set[str] = {_strip_mrjar_prefix(n) for n in all_names}

        # Parse all .class files (including Multi-Release META-INF/versions/*/*.class) with pure-Python JVMS parser.
        classes: Dict[str, ClassSummary] = {}
        parsed_entries: List[Tuple[str, ClassSummary]] = []
        max_major_version = 0
        for name in sorted(all_names):
            if not name.endswith(".class"):
                continue
            norm_name = _strip_mrjar_prefix(name)
            if norm_name == "module-info.class" or norm_name.endswith("/module-info.class"):
                continue
            try:
                raw_cls = zf.read(name)
                summary = parse_class_bytes(raw_cls, parse_code=use_javap)
                summary.entry_name = name
                parsed_entries.append((name, summary))
                if summary.internal_name:
                    if summary.internal_name not in classes or not name.startswith("META-INF/versions/"):
                        classes[summary.internal_name] = summary
                if summary.major_version > max_major_version:
                    max_major_version = summary.major_version
            except (ValueError, struct.error, KeyError, IndexError) as exc:
                findings.append(
                    _make_finding(
                        "PKG-CORRUPT",
                        jar_name,
                        jar_path_str,
                        name,
                        f"Malformed or truncated JVM classfile '{name}': {exc}",
                        severity="ERROR",
                        evidence=str(exc),
                    )
                )

        # Build whole-JAR hierarchy and method index for inter-procedural analysis and Fabric transitive checks.
        subtypes = _build_subtype_map(classes)
        exact_methods, _by_name_methods, entry_by_class = _build_method_index(parsed_entries)

        # Parse platform descriptors.
        plugin_yml: Optional[Dict[str, Any]] = None
        paper_plugin_yml: Optional[Dict[str, Any]] = None
        fabric_json: Optional[Dict[str, Any]] = None
        has_any_descriptor = False

        if "plugin.yml" in all_names:
            has_any_descriptor = True
            platform = "paper-bukkit"
            text = zf.read("plugin.yml").decode("utf-8", errors="replace")
            parsed, err = parse_yaml_safe(text)
            if err:
                findings.append(_make_finding("DESC-001", jar_name, jar_path_str, "plugin.yml", f"Invalid plugin.yml: {err}"))
            else:
                plugin_yml = parsed

        if "paper-plugin.yml" in all_names:
            has_any_descriptor = True
            platform = "paper"
            text = zf.read("paper-plugin.yml").decode("utf-8", errors="replace")
            parsed, err = parse_yaml_safe(text)
            if err:
                findings.append(_make_finding("DESC-001", jar_name, jar_path_str, "paper-plugin.yml", f"Invalid paper-plugin.yml: {err}"))
            else:
                paper_plugin_yml = parsed

        # DESC-001: Required fields & main class verification for plugin.yml / paper-plugin.yml.
        for desc_name, desc_data in (("plugin.yml", plugin_yml), ("paper-plugin.yml", paper_plugin_yml)):
            if desc_data is None:
                continue
            for req_key in ("name", "version", "main", "api-version"):
                val = desc_data.get(req_key)
                if val is None or str(val).strip() == "":
                    findings.append(
                        _make_finding(
                            "DESC-001",
                            jar_name,
                            jar_path_str,
                            desc_name,
                            f"{desc_name} is missing required key '{req_key}'.",
                        )
                    )
            m_cls = str(desc_data.get("main", "")).strip()
            if m_cls:
                m_internal = m_cls.replace(".", "/")
                if f"{m_internal}.class" not in normalized_names:
                    findings.append(
                        _make_finding(
                            "DESC-001",
                            jar_name,
                            jar_path_str,
                            desc_name,
                            f"{desc_name} declares main class '{m_cls}' which is missing from the JAR.",
                            evidence=f"{m_internal}.class",
                        )
                    )
            if plugin_name is None and desc_data.get("name"):
                plugin_name = str(desc_data["name"]).strip()
            if plugin_version is None and desc_data.get("version"):
                plugin_version = str(desc_data["version"]).strip()
            if main_class is None and m_cls:
                main_class = m_cls
            if "folia-supported" in desc_data:
                raw_fs = desc_data["folia-supported"]
                folia_supported = raw_fs is True or str(raw_fs).strip().lower() == "true"

        # DESC-002: paper-plugin.yml loader / bootstrapper verification.
        if paper_plugin_yml is not None:
            for role_key, expected_iface in (
                ("loader", "io/papermc/paper/plugin/loader/PluginLoader"),
                ("bootstrapper", "io/papermc/paper/plugin/bootstrap/PluginBootstrap"),
            ):
                cls_val = str(paper_plugin_yml.get(role_key, "")).strip()
                if not cls_val:
                    continue
                internal = cls_val.replace(".", "/")
                if internal not in classes:
                    findings.append(
                        _make_finding(
                            "DESC-002",
                            jar_name,
                            jar_path_str,
                            "paper-plugin.yml",
                            f"paper-plugin.yml declares {role_key} '{cls_val}' which is missing from the JAR.",
                        )
                    )
                elif not _implements_or_extends(classes[internal], expected_iface, classes):
                    findings.append(
                        _make_finding(
                            "DESC-002",
                            jar_name,
                            jar_path_str,
                            "paper-plugin.yml",
                            f"paper-plugin.yml {role_key} '{cls_val}' does not implement {expected_iface}.",
                            class_name=cls_val,
                        )
                    )

        # DESC-004: Both plugin.yml and paper-plugin.yml consistency check.
        if plugin_yml is not None and paper_plugin_yml is not None:
            for fld in ("name", "version", "main", "folia-supported"):
                v1 = plugin_yml.get(fld)
                v2 = paper_plugin_yml.get(fld)
                if str(v1) != str(v2):
                    findings.append(
                        _make_finding(
                            "DESC-004",
                            jar_name,
                            jar_path_str,
                            "plugin.yml / paper-plugin.yml",
                            f"Mismatch on field '{fld}' between plugin.yml ({v1!r}) and paper-plugin.yml ({v2!r}).",
                        )
                    )

        # DESC-005: plugin.yml libraries also shaded inside JAR (including MRJAR entries).
        if plugin_yml is not None and isinstance(plugin_yml.get("libraries"), list):
            for coord in plugin_yml["libraries"]:
                if not isinstance(coord, str) or ":" not in coord:
                    continue
                group_id = coord.split(":", 1)[0].strip()
                candidate_prefixes = list(LIBRARY_GROUP_PREFIX_MAP.get(group_id, ()))
                candidate_prefixes.append(group_id.replace(".", "/") + "/")
                for pref in candidate_prefixes:
                    if any(
                        n.endswith(".class") and _strip_mrjar_prefix(n).startswith(pref)
                        for n in all_names
                    ):
                        findings.append(
                            _make_finding(
                                "DESC-005",
                                jar_name,
                                jar_path_str,
                                "plugin.yml",
                                f"Library '{coord}' is declared in plugin.yml libraries and also shaded under '{pref}'.",
                                evidence=coord,
                            )
                        )
                        break

        # DESC-006..008: fabric.mod.json checks.
        if "fabric.mod.json" in all_names:
            has_any_descriptor = True
            platform = "fabric"
            raw_fabric = zf.read("fabric.mod.json").decode("utf-8", errors="replace")
            try:
                fabric_json = json.loads(raw_fabric)
            except json.JSONDecodeError as exc:
                findings.append(
                    _make_finding(
                        "DESC-006",
                        jar_name,
                        jar_path_str,
                        "fabric.mod.json",
                        f"Invalid JSON in fabric.mod.json: {exc}",
                    )
                )
                fabric_json = None

            if isinstance(fabric_json, dict):
                plugin_name = plugin_name or str(fabric_json.get("id", "")).strip() or None
                plugin_version = plugin_version or str(fabric_json.get("version", "")).strip() or None

                if fabric_json.get("schemaVersion") != 1:
                    findings.append(
                        _make_finding(
                            "DESC-006",
                            jar_name,
                            jar_path_str,
                            "fabric.mod.json",
                            f"fabric.mod.json schemaVersion must equal 1 (found {fabric_json.get('schemaVersion')!r}).",
                        )
                    )
                if "$schema" in fabric_json:
                    findings.append(
                        _make_finding(
                            "DESC-006",
                            jar_name,
                            jar_path_str,
                            "fabric.mod.json",
                            "fabric.mod.json ships forbidden IDE root key '$schema' which breaks Fabric Loader.",
                        )
                    )

                entrypoints = fabric_json.get("entrypoints")
                if isinstance(entrypoints, dict):
                    for ep_kind, raw_ep_val in entrypoints.items():
                        for ep_val in _extract_fabric_entrypoints(raw_ep_val):
                            cls_dot = ep_val.split("::", 1)[0].strip()
                            cls_int = cls_dot.replace(".", "/")
                            if f"{cls_int}.class" not in normalized_names:
                                findings.append(
                                    _make_finding(
                                        "DESC-007",
                                        jar_name,
                                        jar_path_str,
                                        "fabric.mod.json",
                                        f"Declared Fabric '{ep_kind}' entrypoint class '{cls_dot}' is missing from JAR.",
                                        class_name=cls_dot,
                                    )
                                )
                            elif ep_kind in ("main", "server", "preLaunch") and cls_int in classes:
                                hit = _trace_transitive_client_ref(cls_int, classes, subtypes, exact_methods)
                                if hit is not None:
                                    offending_cls, client_ref = hit
                                    via_note = (
                                        ""
                                        if offending_cls == cls_dot
                                        else f" transitively via '{offending_cls}'"
                                    )
                                    findings.append(
                                        _make_finding(
                                            "DESC-007",
                                            jar_name,
                                            jar_path_str,
                                            "fabric.mod.json",
                                            f"Fabric '{ep_kind}' entrypoint '{cls_dot}' references client-only class '{client_ref}'{via_note}.",
                                            class_name=cls_dot,
                                            evidence=(
                                                client_ref
                                                if offending_cls == cls_dot
                                                else f"{cls_dot} -> {offending_cls} -> {client_ref}"
                                            ),
                                        )
                                    )

                mixins = fabric_json.get("mixins")
                if isinstance(mixins, list):
                    for mx in mixins:
                        mx_file = mx if isinstance(mx, str) else (mx.get("config") if isinstance(mx, dict) else None)
                        if isinstance(mx_file, str) and mx_file not in all_names:
                            findings.append(
                                _make_finding(
                                    "DESC-007",
                                    jar_name,
                                    jar_path_str,
                                    "fabric.mod.json",
                                    f"Declared Fabric mixin config '{mx_file}' is missing from JAR.",
                                    evidence=mx_file,
                                )
                            )

                depends = fabric_json.get("depends")
                if isinstance(depends, dict):
                    mc_dep = depends.get("minecraft")
                    if isinstance(mc_dep, str) and _is_exact_mc_version_pin(mc_dep):
                        findings.append(
                            _make_finding(
                                "DESC-008",
                                jar_name,
                                jar_path_str,
                                "fabric.mod.json",
                                f"fabric.mod.json depends.minecraft uses overly strict exact lock '{mc_dep}'.",
                                evidence=mc_dep,
                            )
                        )

                breaks = fabric_json.get("breaks")
                mod_id = fabric_json.get("id")
                if isinstance(breaks, dict) and isinstance(mod_id, str) and mod_id in breaks:
                    findings.append(
                        _make_finding(
                            "DESC-008",
                            jar_name,
                            jar_path_str,
                            "fabric.mod.json",
                            f"fabric.mod.json breaks contains self-referencing mod id '{mod_id}'.",
                            evidence=mod_id,
                        )
                    )

        # DESC-009: META-INF/neoforge.mods.toml checks.
        if "META-INF/neoforge.mods.toml" in all_names:
            has_any_descriptor = True
            platform = "neoforge"
            raw_toml = zf.read("META-INF/neoforge.mods.toml").decode("utf-8", errors="replace")
            if "${" in raw_toml:
                m_tok = re.search(r"\$\{[^}]+\}", raw_toml)
                findings.append(
                    _make_finding(
                        "DESC-009",
                        jar_name,
                        jar_path_str,
                        "META-INF/neoforge.mods.toml",
                        f"Unexpanded placeholder token '{m_tok.group(0) if m_tok else '${...}'}' in neoforge.mods.toml.",
                    )
                )
            try:
                parsed_toml = tomllib.loads(raw_toml)
            except Exception as exc:
                findings.append(
                    _make_finding(
                        "DESC-009",
                        jar_name,
                        jar_path_str,
                        "META-INF/neoforge.mods.toml",
                        f"Invalid TOML in neoforge.mods.toml: {exc}",
                    )
                )
                parsed_toml = {}
            for req in ("modLoader", "loaderVersion", "license"):
                if not parsed_toml.get(req):
                    findings.append(
                        _make_finding(
                            "DESC-009",
                            jar_name,
                            jar_path_str,
                            "META-INF/neoforge.mods.toml",
                            f"neoforge.mods.toml is missing required key '{req}'.",
                        )
                    )
            mods_list = parsed_toml.get("mods")
            if not isinstance(mods_list, list) or not mods_list:
                findings.append(
                    _make_finding(
                        "DESC-009",
                        jar_name,
                        jar_path_str,
                        "META-INF/neoforge.mods.toml",
                        "neoforge.mods.toml has no [[mods]] table entries.",
                    )
                )
            else:
                for mod_entry in mods_list:
                    if not isinstance(mod_entry, dict):
                        continue
                    if not mod_entry.get("modId") or not mod_entry.get("version"):
                        findings.append(
                            _make_finding(
                                "DESC-009",
                                jar_name,
                                jar_path_str,
                                "META-INF/neoforge.mods.toml",
                                "[[mods]] entry is missing required 'modId' or 'version'.",
                            )
                        )
                    else:
                        plugin_name = plugin_name or str(mod_entry["modId"])
                        plugin_version = plugin_version or str(mod_entry["version"])

        if "META-INF/mods.toml" in all_names and not has_any_descriptor:
            has_any_descriptor = True
            platform = "forge"

        if not has_any_descriptor:
            findings.append(
                _make_finding(
                    "DESC-000",
                    jar_name,
                    jar_path_str,
                    jar_name,
                    f"JAR '{jar_name}' does not contain a recognized Minecraft plugin or mod descriptor.",
                    severity="WARN",
                    evidence="missing plugin.yml / paper-plugin.yml / fabric.mod.json / neoforge.mods.toml",
                )
            )

        # DESC-010: OmniSMP Zero-Legacy-Brand & Localization check on resources and class paths.
        if omni_lint is not None:
            for entry in sorted(all_names):
                lower_entry = entry.lower()
                if any(lower_entry.endswith(ext) for ext in (".yml", ".yaml", ".json", ".toml", ".properties")):
                    try:
                        res_text = zf.read(entry).decode("utf-8", errors="replace")
                    except KeyError:
                        continue
                    findings.extend(
                        _check_policy_text(
                            res_text,
                            entry,
                            _is_spanish_resource(entry),
                            jar_name,
                            jar_path_str,
                        )
                    )
                elif entry.endswith(".class"):
                    for brand_name, pat in omni_lint.LEGACY_BRAND_PATTERNS:
                        m = pat.search(entry)
                        if m:
                            findings.append(
                                _make_finding(
                                    "DESC-010",
                                    jar_name,
                                    jar_path_str,
                                    entry,
                                    f"Legacy brand class path '{entry}' ({brand_name}) found inside JAR.",
                                    evidence=m.group(0),
                                )
                            )
                            break

        # Determine root package prefix for plugin-scoped inter-procedural entrypoint discovery.
        root_pkg_prefix = ""
        if main_class and "." in main_class:
            parts = main_class.split(".")
            root_pkg_prefix = "/".join(parts[: min(3, len(parts) - 1)]) + "/"

        # Track JAR-wide SQLite WAL hints and count classes with analyzed method bodies.
        sqlite_classes: Set[str] = set()
        sqlite_first_entry: Optional[Tuple[str, ClassSummary]] = None
        jar_has_wal_pragma = False
        tier2_inspected_classes = 0

        for entry_name, cls in parsed_entries:
            if cls.method_bodies:
                tier2_inspected_classes += 1
            for lit in cls.string_literals:
                if "journal_mode" in lit.lower() and "wal" in lit.lower():
                    jar_has_wal_pragma = True
                if "jdbc:sqlite:" in lit.lower() or "org.sqlite.jdbc" in lit.lower():
                    sqlite_classes.add(cls.internal_name)
                    if sqlite_first_entry is None:
                        sqlite_first_entry = (entry_name, cls)

        # Whole-JAR inter-procedural sync and async reachability (including invokedynamic lambdas).
        sync_seed_keys: List[Tuple[str, str, str]] = []
        sync_lambda_seed_keys: List[Tuple[str, str, str]] = []
        async_seed_keys: List[Tuple[str, str, str]] = []
        on_enable_keys: List[Tuple[str, str, str]] = []
        folia_non_region_seeds: Dict[Tuple[str, str, str], str] = {}
        if use_javap:
            for _entry_name, cls in parsed_entries:
                in_plugin_ns = (not root_pkg_prefix) or cls.internal_name.startswith(root_pkg_prefix)
                if not in_plugin_ns:
                    continue
                is_pkt = any(_implements_or_extends(cls, pt, classes) for pt in PACKET_LISTENER_TYPES)
                ev_methods = {
                    (m.name, m.descriptor)
                    for m in cls.methods
                    if "Lorg/bukkit/event/EventHandler;" in m.annotations
                }
                for body in cls.method_bodies:
                    mkey = (cls.internal_name, body.name, body.signature)
                    if (body.name, body.signature) in ev_methods and (
                        "AsyncPlayerChatEvent" in body.signature
                        or "AsyncChatEvent" in body.signature
                    ):
                        async_seed_keys.append(mkey)
                    elif (
                        (body.name, body.signature) in ev_methods
                        or body.name in ("onCommand", "onTabComplete")
                        or (is_pkt and body.name in ("onPacketReceive", "onPacketSend"))
                    ):
                        sync_seed_keys.append(mkey)
                    elif body.name == "onEnable":
                        on_enable_keys.append(mkey)

                    for call in body.calls:
                        if not call.lambda_targets:
                            continue
                        non_region_methods = _FOLIA_NON_REGION_SCHEDULER_METHODS.get(call.owner)
                        if non_region_methods is not None and call.name in non_region_methods:
                            sched_label = f"{call.owner.rsplit('/', 1)[-1]}.{call.name}"
                            for lt_key in _resolve_lambda_targets(
                                call, classes, subtypes, exact_methods
                            ):
                                if lt_key not in folia_non_region_seeds:
                                    folia_non_region_seeds[lt_key] = sched_label
                        lcat = _classify_lambda_call(call, classes)
                        if lcat == "SYNC_SCHEDULER":
                            for lt_key in _resolve_lambda_targets(
                                call, classes, subtypes, exact_methods
                            ):
                                if lt_key not in sync_lambda_seed_keys:
                                    sync_lambda_seed_keys.append(lt_key)
                        elif lcat in ("ASYNC_EXECUTOR", "DEFERRED_COMPLETION"):
                            for lt_key in _resolve_lambda_targets(
                                call, classes, subtypes, exact_methods
                            ):
                                if lt_key not in async_seed_keys:
                                    async_seed_keys.append(lt_key)

        # Map reachable method key -> shortest call chain from a sync entrypoint.
        sync_reach_chains: Dict[Tuple[str, str, str], List[Tuple[str, str, str]]] = {}
        sync_seed_paths: Dict[Tuple[str, str, str], Dict[Tuple[str, str, str], List[Tuple[str, str, str]]]] = {}
        for sk in sync_seed_keys:
            paths = _trace_interprocedural_reachable(
                sk, classes, subtypes, exact_methods, mode="sync"
            )
            sync_seed_paths[sk] = paths
            for tgt, chain in paths.items():
                if tgt not in sync_reach_chains or len(chain) < len(sync_reach_chains[tgt]):
                    sync_reach_chains[tgt] = chain

        # Seed standalone sync-scheduler lambdas not already reached from an explicit sync entrypoint
        # (for example: sync tasks scheduled inside onEnable or async-to-sync handoffs).
        for lsk in sync_lambda_seed_keys:
            if lsk in sync_reach_chains:
                continue
            paths = _trace_interprocedural_reachable(
                lsk, classes, subtypes, exact_methods, mode="sync"
            )
            sync_seed_paths[lsk] = paths
            for tgt, chain in paths.items():
                if tgt not in sync_reach_chains or len(chain) < len(sync_reach_chains[tgt]):
                    sync_reach_chains[tgt] = chain

        async_reach_chains: Dict[Tuple[str, str, str], List[Tuple[str, str, str]]] = {}
        for ask in async_seed_keys:
            paths = _trace_interprocedural_reachable(
                ask, classes, subtypes, exact_methods, mode="async"
            )
            for tgt, chain in paths.items():
                if tgt not in async_reach_chains or len(chain) < len(async_reach_chains[tgt]):
                    async_reach_chains[tgt] = chain

        on_enable_chains: Dict[Tuple[str, str, str], List[Tuple[str, str, str]]] = {}
        for ek in on_enable_keys:
            paths = _trace_interprocedural_reachable(
                ek, classes, subtypes, exact_methods, mode="sync"
            )
            for tgt, chain in paths.items():
                if tgt not in on_enable_chains or len(chain) < len(on_enable_chains[tgt]):
                    on_enable_chains[tgt] = chain

        folia_non_region_reach: Dict[Tuple[str, str, str], Tuple[str, List[Tuple[str, str, str]]]] = {}
        if folia_supported is True and folia_non_region_seeds:
            for nr_seed, sched_label in folia_non_region_seeds.items():
                paths = _trace_interprocedural_reachable(
                    nr_seed, classes, subtypes, exact_methods, mode="non_region"
                )
                for tgt, chain in paths.items():
                    if tgt not in folia_non_region_reach or len(chain) < len(folia_non_region_reach[tgt][1]):
                        folia_non_region_reach[tgt] = (sched_label, chain)

        def _body_has_jdbc(k: Tuple[str, str, str]) -> bool:
            return any(
                c.owner in JDBC_CALL_OWNERS and c.name in JDBC_CALL_NAMES
                for b in exact_methods.get(k, ())
                for c in b.calls
            )

        def _body_has_http(k: Tuple[str, str, str]) -> bool:
            return any(
                (c.owner, c.name) in HTTP_BLOCKING_CALLS
                for b in exact_methods.get(k, ())
                for c in b.calls
            )

        def _body_has_block(k: Tuple[str, str, str]) -> bool:
            return any(
                (c.owner, c.name) in BLOCKING_SYNC_CALLS
                for b in exact_methods.get(k, ())
                for c in b.calls
            )

        # Emit inter-procedural IO-001, IO-002, IO-003 findings (earliest sink per call chain, deduplicated).
        emitted_io: Set[Tuple[str, str, str, str, str]] = set()
        for sk, paths in sync_seed_paths.items():
            seed_cls, seed_m, _seed_d = sk
            seed_cls_dot = seed_cls.replace("/", ".")
            seed_entry = entry_by_class.get(seed_cls, f"{seed_cls}.class")
            for tgt_key, chain in paths.items():
                bodies = exact_methods.get(tgt_key)
                if not bodies:
                    continue
                tgt_cls, tgt_m, _tgt_d = tgt_key
                is_direct = len(chain) == 1
                prefix_keys = chain[:-1]
                # Prefer reporting the local command/event method when the sink is inside the same class,
                # or the entrypoint method with full inter-procedural call chain when crossing classes.
                attr_cls = tgt_cls if tgt_cls == seed_cls else seed_cls
                attr_cls_dot = attr_cls.replace("/", ".")
                attr_key = (
                    tgt_key
                    if tgt_cls == seed_cls
                    else (chain[1] if len(chain) >= 2 and chain[1][0] == seed_cls else sk)
                )
                attr_method = attr_key[1]
                attr_entry = entry_by_class.get(attr_cls, seed_entry)
                indirect_line = (
                    _indirect_entrypoint_line(chain, attr_key, exact_methods)
                    if tgt_cls != attr_cls
                    else None
                )

                for body in bodies:
                    jdbc_hits = [
                        c for c in body.calls if c.owner in JDBC_CALL_OWNERS and c.name in JDBC_CALL_NAMES
                    ]
                    if jdbc_hits and not any(_body_has_jdbc(pk) for pk in prefix_keys):
                        dedup = ("IO-001", attr_cls, attr_method, tgt_cls, tgt_m)
                        if dedup not in emitted_io:
                            emitted_io.add(dedup)
                            sink_sig = f"{jdbc_hits[0].owner}.{jdbc_hits[0].name}:{jdbc_hits[0].descriptor}"
                            ev = sink_sig if is_direct else _format_call_chain(chain, f"{jdbc_hits[0].owner}.{jdbc_hits[0].name}")
                            msg = (
                                f"{attr_cls_dot}.{attr_method} executes blocking JDBC call {jdbc_hits[0].owner}.{jdbc_hits[0].name} on a tick or Netty thread."
                                if is_direct
                                else f"{attr_cls_dot}.{attr_method} reaches blocking JDBC call {jdbc_hits[0].owner}.{jdbc_hits[0].name} synchronously via {tgt_cls.rsplit('/', 1)[-1]}.{tgt_m}."
                            )
                            findings.append(
                                _make_finding(
                                    "IO-001",
                                    jar_name,
                                    jar_path_str,
                                    attr_entry,
                                    msg,
                                    class_name=attr_cls_dot,
                                    method_name=attr_method,
                                    evidence=ev,
                                    line=_method_line_for_pc(body, jdbc_hits[0].offset) if tgt_cls == attr_cls else indirect_line,
                                )
                            )

                    http_hits = [c for c in body.calls if (c.owner, c.name) in HTTP_BLOCKING_CALLS]
                    if http_hits and not any(_body_has_http(pk) for pk in prefix_keys):
                        dedup = ("IO-002", attr_cls, attr_method, tgt_cls, tgt_m)
                        if dedup not in emitted_io:
                            emitted_io.add(dedup)
                            sink_sig = f"{http_hits[0].owner}.{http_hits[0].name}"
                            ev = sink_sig if is_direct else _format_call_chain(chain, sink_sig)
                            findings.append(
                                _make_finding(
                                    "IO-002",
                                    jar_name,
                                    jar_path_str,
                                    attr_entry,
                                    (
                                        f"{attr_cls_dot}.{attr_method} executes blocking HTTP call {sink_sig}."
                                        if is_direct
                                        else f"{attr_cls_dot}.{attr_method} reaches blocking HTTP call {sink_sig} synchronously via {tgt_cls.rsplit('/', 1)[-1]}.{tgt_m}."
                                    ),
                                    severity="ERROR",
                                    class_name=attr_cls_dot,
                                    method_name=attr_method,
                                    evidence=ev,
                                    line=_method_line_for_pc(body, http_hits[0].offset) if tgt_cls == attr_cls else indirect_line,
                                )
                            )

                    block_hits = [c for c in body.calls if (c.owner, c.name) in BLOCKING_SYNC_CALLS]
                    if block_hits and not any(_body_has_block(pk) for pk in prefix_keys):
                        dedup = ("IO-003", attr_cls, attr_method, tgt_cls, tgt_m)
                        if dedup not in emitted_io:
                            emitted_io.add(dedup)
                            sink_sig = f"{block_hits[0].owner}.{block_hits[0].name}"
                            ev = sink_sig if is_direct else _format_call_chain(chain, sink_sig)
                            findings.append(
                                _make_finding(
                                    "IO-003",
                                    jar_name,
                                    jar_path_str,
                                    attr_entry,
                                    (
                                        f"{attr_cls_dot}.{attr_method} blocks the thread via {sink_sig}."
                                        if is_direct
                                        else f"{attr_cls_dot}.{attr_method} reaches blocking {sink_sig} synchronously via {tgt_cls.rsplit('/', 1)[-1]}.{tgt_m}."
                                    ),
                                    severity="ERROR",
                                    class_name=attr_cls_dot,
                                    method_name=attr_method,
                                    evidence=ev,
                                    line=_method_line_for_pc(body, block_hits[0].offset) if tgt_cls == attr_cls else indirect_line,
                                )
                            )

        # Also check onEnable reachability for IO-002 and IO-003 (WARN severity if not already emitted as ERROR).
        for tgt_key, chain in on_enable_chains.items():
            if tgt_key in sync_reach_chains:
                continue
            bodies = exact_methods.get(tgt_key)
            if not bodies:
                continue
            seed_cls, seed_m, _ = chain[0]
            seed_cls_dot = seed_cls.replace("/", ".")
            seed_entry = entry_by_class.get(seed_cls, f"{seed_cls}.class")
            is_direct = len(chain) == 1
            prefix_keys = chain[:-1]
            indirect_enable_line = (
                _indirect_entrypoint_line(chain, chain[0], exact_methods) if not is_direct else None
            )
            for body in bodies:
                http_hits = [c for c in body.calls if (c.owner, c.name) in HTTP_BLOCKING_CALLS]
                if http_hits and not any(_body_has_http(pk) for pk in prefix_keys):
                    dedup = ("IO-002", seed_cls, seed_m, tgt_key[0], tgt_key[1])
                    if dedup not in emitted_io:
                        emitted_io.add(dedup)
                        sink_sig = f"{http_hits[0].owner}.{http_hits[0].name}"
                        findings.append(
                            _make_finding(
                                "IO-002",
                                jar_name,
                                jar_path_str,
                                seed_entry,
                                f"{seed_cls_dot}.{seed_m} executes blocking HTTP call {sink_sig} during startup.",
                                severity="WARN",
                                class_name=seed_cls_dot,
                                method_name=seed_m,
                                evidence=sink_sig if is_direct else _format_call_chain(chain, sink_sig),
                                line=_method_line_for_pc(body, http_hits[0].offset) if is_direct else indirect_enable_line,
                            )
                        )
                block_hits = [c for c in body.calls if (c.owner, c.name) in BLOCKING_SYNC_CALLS]
                if block_hits and not any(_body_has_block(pk) for pk in prefix_keys):
                    dedup = ("IO-003", seed_cls, seed_m, tgt_key[0], tgt_key[1])
                    if dedup not in emitted_io:
                        emitted_io.add(dedup)
                        sink_sig = f"{block_hits[0].owner}.{block_hits[0].name}"
                        findings.append(
                            _make_finding(
                                "IO-003",
                                jar_name,
                                jar_path_str,
                                seed_entry,
                                f"{seed_cls_dot}.{seed_m} blocks startup thread via {sink_sig}.",
                                severity="WARN",
                                class_name=seed_cls_dot,
                                method_name=seed_m,
                                evidence=sink_sig if is_direct else _format_call_chain(chain, sink_sig),
                                line=_method_line_for_pc(body, block_hits[0].offset) if is_direct else indirect_enable_line,
                            )
                        )

        # Evaluate FOLIA, IO-004, and SEC rules across all parsed class entries (including META-INF/versions/*).
        folia_error_count = 0
        reported_folia008: Set[Tuple[str, str, str]] = set()

        for entry_name, cls in parsed_entries:
            cls_dot = cls.internal_name.replace("/", ".")
            is_wrapper = _is_folia_compat_wrapper(cls, classes)
            jp_methods = cls.method_bodies if use_javap else []
            is_packet_listener = any(_implements_or_extends(cls, pt, classes) for pt in PACKET_LISTENER_TYPES)

            # FOLIA-001: Bukkit.getScheduler / Server.getScheduler
            if not is_wrapper:
                for owner, m_name, m_desc in cls.method_refs:
                    if (
                        owner in ("org/bukkit/Bukkit", "org/bukkit/Server")
                        and m_name == "getScheduler"
                        and m_desc == "()Lorg/bukkit/scheduler/BukkitScheduler;"
                    ):
                        # Check if all actual call sites are guarded by catch(UnsupportedOperationException).
                        matching_calls = [
                            (jm, c)
                            for jm in jp_methods
                            for c in jm.calls
                            if c.owner in ("org/bukkit/Bukkit", "org/bukkit/Server")
                            and c.name == "getScheduler"
                            and c.descriptor == "()Lorg/bukkit/scheduler/BukkitScheduler;"
                        ]
                        all_guarded = bool(matching_calls) and all(
                            _is_call_guarded_by_folia_catch(jm, c) for jm, c in matching_calls
                        )
                        if all_guarded:
                            findings.append(
                                _make_finding(
                                    "FOLIA-001",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} calls {owner}.getScheduler() inside a try/catch UnsupportedOperationException Folia fallback guard.",
                                    severity="INFO",
                                    class_name=cls_dot,
                                    method_name=matching_calls[0][0].name,
                                    evidence=f"{owner}.{m_name}:{m_desc} (guarded by catch UnsupportedOperationException)",
                                    line=_method_line_for_pc(matching_calls[0][0], matching_calls[0][1].offset),
                                )
                            )
                        else:
                            folia_error_count += 1
                            first_unguarded = next(
                                ((jm, c) for jm, c in matching_calls if not _is_call_guarded_by_folia_catch(jm, c)),
                                None,
                            )
                            findings.append(
                                _make_finding(
                                    "FOLIA-001",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} calls {owner}.getScheduler() directly without Folia compatibility branching.",
                                    class_name=cls_dot,
                                    method_name=first_unguarded[0].name if first_unguarded else None,
                                    evidence=f"{owner}.{m_name}:{m_desc}",
                                    line=_method_line_for_pc(first_unguarded[0], first_unguarded[1].offset) if first_unguarded else None,
                                )
                            )
                        break

            # FOLIA-002: BukkitScheduler / BukkitRunnable scheduling
            if not is_wrapper:
                f002_ev: Optional[str] = None
                if cls.super_name == "org/bukkit/scheduler/BukkitRunnable":
                    f002_ev = f"extends {cls.super_name}"
                else:
                    for owner, m_name, m_desc in cls.method_refs:
                        if owner == "org/bukkit/scheduler/BukkitScheduler" and (
                            m_name.startswith(("runTask", "scheduleSync", "scheduleAsync"))
                            or m_name == "cancelTask"
                        ):
                            f002_ev = f"{owner}.{m_name}:{m_desc}"
                            break
                        if owner == "org/bukkit/scheduler/BukkitRunnable" and m_name.startswith("runTask"):
                            f002_ev = f"{owner}.{m_name}:{m_desc}"
                            break
                if f002_ev is not None:
                    folia_error_count += 1
                    findings.append(
                        _make_finding(
                            "FOLIA-002",
                            jar_name,
                            jar_path_str,
                            entry_name,
                            f"{cls_dot} uses legacy BukkitScheduler/BukkitRunnable API ({f002_ev}).",
                            class_name=cls_dot,
                            evidence=f002_ev,
                        )
                    )

            # FOLIA-003: Synchronous Entity.teleport() (respects compat wrapper & try/catch UnsupportedOperationException)
            if not is_wrapper:
                for owner, m_name, m_desc in cls.method_refs:
                    if owner in TELEPORT_OWNERS and m_name == "teleport" and (
                        m_desc.startswith("(Lorg/bukkit/Location;")
                        or m_desc.startswith("(Lorg/bukkit/entity/Entity;")
                    ):
                        tp_calls = [
                            (jm, c)
                            for jm in jp_methods
                            for c in jm.calls
                            if c.owner in TELEPORT_OWNERS
                            and c.name == "teleport"
                            and (
                                c.descriptor.startswith("(Lorg/bukkit/Location;")
                                or c.descriptor.startswith("(Lorg/bukkit/entity/Entity;")
                            )
                        ]
                        all_guarded = bool(tp_calls) and all(
                            _is_call_guarded_by_folia_catch(jm, c) for jm, c in tp_calls
                        )
                        if all_guarded:
                            findings.append(
                                _make_finding(
                                    "FOLIA-003",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} invokes {owner}.teleport() inside a try/catch UnsupportedOperationException Folia fallback guard.",
                                    severity="INFO",
                                    class_name=cls_dot,
                                    method_name=tp_calls[0][0].name,
                                    evidence=f"{owner}.{m_name}:{m_desc} (guarded by catch UnsupportedOperationException)",
                                    line=_method_line_for_pc(tp_calls[0][0], tp_calls[0][1].offset),
                                )
                            )
                        else:
                            sev = "ERROR" if folia_supported is True else "WARN"
                            if sev == "ERROR":
                                folia_error_count += 1
                            first_un = next(
                                ((jm, c) for jm, c in tp_calls if not _is_call_guarded_by_folia_catch(jm, c)),
                                None,
                            )
                            findings.append(
                                _make_finding(
                                    "FOLIA-003",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} invokes synchronous {owner}.teleport() instead of teleportAsync().",
                                    severity=sev,
                                    class_name=cls_dot,
                                    method_name=first_un[0].name if first_un else None,
                                    evidence=f"{owner}.{m_name}:{m_desc}",
                                    line=_method_line_for_pc(first_un[0], first_un[1].offset) if first_un else None,
                                )
                            )
                        break

            # FOLIA-004: Global ScoreboardManager / Player.setScoreboard (respects compat wrapper & try/catch UOE)
            if not is_wrapper:
                for owner, m_name, m_desc in cls.method_refs:
                    if (
                        owner == "org/bukkit/scoreboard/ScoreboardManager"
                        or (owner in ("org/bukkit/Bukkit", "org/bukkit/Server") and m_name == "getScoreboardManager")
                        or (owner == "org/bukkit/entity/Player" and m_name == "setScoreboard")
                    ):
                        sb_calls = [
                            (jm, c)
                            for jm in jp_methods
                            for c in jm.calls
                            if c.owner == "org/bukkit/scoreboard/ScoreboardManager"
                            or (c.owner in ("org/bukkit/Bukkit", "org/bukkit/Server") and c.name == "getScoreboardManager")
                            or (c.owner == "org/bukkit/entity/Player" and c.name == "setScoreboard")
                        ]
                        all_guarded = bool(sb_calls) and all(
                            _is_call_guarded_by_folia_catch(jm, c) for jm, c in sb_calls
                        )
                        if all_guarded:
                            findings.append(
                                _make_finding(
                                    "FOLIA-004",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} uses global Bukkit Scoreboard API ({owner}.{m_name}) with try/catch UnsupportedOperationException graceful Folia fallback.",
                                    severity="INFO",
                                    class_name=cls_dot,
                                    method_name=sb_calls[0][0].name,
                                    evidence=f"{owner}.{m_name}:{m_desc} (guarded by catch UnsupportedOperationException)",
                                    line=_method_line_for_pc(sb_calls[0][0], sb_calls[0][1].offset),
                                )
                            )
                        else:
                            sev = "ERROR" if folia_supported is True else "WARN"
                            if sev == "ERROR":
                                folia_error_count += 1
                            first_un = next(
                                ((jm, c) for jm, c in sb_calls if not _is_call_guarded_by_folia_catch(jm, c)),
                                None,
                            )
                            findings.append(
                                _make_finding(
                                    "FOLIA-004",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot} uses global Bukkit Scoreboard API ({owner}.{m_name}) which is unsupported on Folia.",
                                    severity=sev,
                                    class_name=cls_dot,
                                    method_name=first_un[0].name if first_un else None,
                                    evidence=f"{owner}.{m_name}:{m_desc}",
                                    line=_method_line_for_pc(first_un[0], first_un[1].offset) if first_un else None,
                                )
                            )
                        break

            # FOLIA-005: Legacy AsyncPlayerChatEvent
            if any("org/bukkit/event/player/AsyncPlayerChatEvent" in s for s in cls.utf8_strings):
                promoted_error = False
                offending_method: Optional[str] = None
                offending_line: Optional[int] = None
                for jm in jp_methods:
                    if "AsyncPlayerChatEvent" not in jm.signature:
                        continue
                    muts = [
                        c
                        for c in jm.calls
                        if c.owner.startswith(("org/bukkit/World", "org/bukkit/block/", "org/bukkit/entity/"))
                        and c.name in BUKKIT_MUTATOR_NAMES
                    ]
                    has_sched = any(c.name in SCHEDULER_HANDOFF_NAMES for c in jm.calls)
                    if muts and not has_sched:
                        promoted_error = True
                        offending_method = jm.name
                        offending_line = _method_line_for_pc(jm, muts[0].offset)
                        break
                findings.append(
                    _make_finding(
                        "FOLIA-005",
                        jar_name,
                        jar_path_str,
                        entry_name,
                        (
                            f"{cls_dot} handles legacy AsyncPlayerChatEvent and mutates Bukkit state without scheduler handoff."
                            if promoted_error
                            else f"{cls_dot} references legacy AsyncPlayerChatEvent; prefer Paper AsyncChatEvent."
                        ),
                        severity="ERROR" if promoted_error else "WARN",
                        class_name=cls_dot,
                        method_name=offending_method,
                        evidence="org/bukkit/event/player/AsyncPlayerChatEvent",
                        line=offending_line,
                    )
                )

            # FOLIA-006: World/Chunk/Block access in async/global/packet context without region guard.
            if jp_methods:
                for jm in jp_methods:
                    world_calls = [c for c in jm.calls if (c.owner, c.name) in WORLD_REGION_READ_CALLS]
                    if not world_calls:
                        continue
                    jm_key = (cls.internal_name, jm.name, jm.signature)
                    in_async_graph = jm_key in async_reach_chains
                    is_off_region_ctx = (
                        (is_packet_listener and jm.name in ("onPacketReceive", "onPacketSend"))
                        or in_async_graph
                        or ("async" in jm.name.lower() and "lambda$" in jm.name)
                    )
                    # When proven async via the invokedynamic call graph, only an explicit region-ownership
                    # check (isOwnedByCurrentRegion) guards direct world reads in this same method body;
                    # region-scheduler handoffs place world reads inside a separate sync lambda instead.
                    if in_async_graph:
                        has_region_guard = any(
                            c.name == "isOwnedByCurrentRegion" for c in jm.calls
                        )
                    else:
                        has_region_guard = any(
                            c.name in ("isOwnedByCurrentRegion", "getRegionScheduler", "getEntityScheduler", "runRegion", "runEntity", "runAtLocation")
                            for c in jm.calls
                        )
                    if is_off_region_ctx and not has_region_guard:
                        findings.append(
                            _make_finding(
                                "FOLIA-006",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} accesses {world_calls[0].owner}.{world_calls[0].name} from an async or packet context without region guard.",
                                severity="WARN",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{world_calls[0].owner}.{world_calls[0].name}",
                                line=_method_line_for_pc(jm, world_calls[0].offset),
                            )
                        )

            # FOLIA-007: Blocking Bukkit.getOfflinePlayer(String) with inter-procedural sync reachability & evidence
            has_offline_by_name = any(
                owner in ("org/bukkit/Bukkit", "org/bukkit/Server")
                and m_name == "getOfflinePlayer"
                and m_desc == "(Ljava/lang/String;)Lorg/bukkit/OfflinePlayer;"
                for owner, m_name, m_desc in cls.method_refs
            )
            if has_offline_by_name:
                in_sync_method: Optional[str] = None
                offline_ev = "org/bukkit/Bukkit.getOfflinePlayer:(Ljava/lang/String;)Lorg/bukkit/OfflinePlayer;"
                offline_line: Optional[int] = None
                for jm in jp_methods:
                    off_calls = [
                        c
                        for c in jm.calls
                        if c.owner in ("org/bukkit/Bukkit", "org/bukkit/Server")
                        and c.name == "getOfflinePlayer"
                        and c.descriptor == "(Ljava/lang/String;)Lorg/bukkit/OfflinePlayer;"
                    ]
                    if not off_calls:
                        continue
                    mkey = (cls.internal_name, jm.name, jm.signature)
                    if mkey in sync_reach_chains:
                        in_sync_method = jm.name
                        chain = sync_reach_chains[mkey]
                        sink_sig = f"{off_calls[0].owner}.{off_calls[0].name}:{off_calls[0].descriptor}"
                        offline_ev = (
                            sink_sig
                            if len(chain) == 1
                            else _format_call_chain(chain, f"{off_calls[0].owner}.{off_calls[0].name}")
                        )
                        offline_line = _method_line_for_pc(jm, off_calls[0].offset)
                        break
                sev = "ERROR" if in_sync_method is not None else "WARN"
                findings.append(
                    _make_finding(
                        "FOLIA-007",
                        jar_name,
                        jar_path_str,
                        entry_name,
                        (
                            f"{cls_dot}.{in_sync_method} calls blocking Bukkit.getOfflinePlayer(String) on a sync thread."
                            if in_sync_method
                            else f"{cls_dot} calls blocking Bukkit.getOfflinePlayer(String); verify it runs off-thread or use getOfflinePlayerIfCached."
                        ),
                        severity=sev,
                        class_name=cls_dot,
                        method_name=in_sync_method,
                        evidence=offline_ev,
                        line=offline_line,
                    )
                )

            # FOLIA-008: Bukkit.getCurrentTick() / Server.getCurrentTick() inside GlobalRegionScheduler or AsyncScheduler context.
            if folia_supported is True and jp_methods and folia_non_region_reach:
                for jm in jp_methods:
                    mkey = (cls.internal_name, jm.name, jm.signature)
                    nr_info = folia_non_region_reach.get(mkey)
                    if nr_info is None or mkey in reported_folia008:
                        continue
                    tick_calls = [
                        c
                        for c in jm.calls
                        if c.owner in _FOLIA_CURRENT_TICK_OWNERS
                        and c.name == "getCurrentTick"
                        and c.descriptor == "()I"
                    ]
                    if not tick_calls:
                        continue
                    reported_folia008.add(mkey)
                    sched_label, chain = nr_info
                    sink_sig = f"{tick_calls[0].owner}.{tick_calls[0].name}:{tick_calls[0].descriptor}"
                    ev = f"{sched_label} -> {_format_call_chain(chain, sink_sig)}"
                    msg = (
                        f"{cls_dot}.{jm.name} calls {tick_calls[0].owner}.{tick_calls[0].name}() inside a Folia {sched_label} task (no currently ticking region)."
                        if len(chain) == 1
                        else f"{cls_dot}.{jm.name} calls {tick_calls[0].owner}.{tick_calls[0].name}() reachable from Folia {sched_label} (no currently ticking region)."
                    )
                    findings.append(
                        _make_finding(
                            "FOLIA-008",
                            jar_name,
                            jar_path_str,
                            entry_name,
                            msg,
                            class_name=cls_dot,
                            method_name=jm.name,
                            evidence=ev,
                            line=_method_line_for_pc(jm, tick_calls[0].offset),
                        )
                    )

            # Method-Context Checks: IO-004 (Hikari pool size), SEC-001..SEC-004.
            for jm in jp_methods:
                mkey = (cls.internal_name, jm.name, jm.signature)
                is_sync_entry = mkey in sync_reach_chains

                # IO-004: Hikari pool size > 1 or dynamic/non-literal argument paired with SQLite
                if cls.internal_name in sqlite_classes:
                    reported_pool_owners: Set[str] = set()
                    for (owner, m_name), int_vals in jm.int_before_call.items():
                        if m_name == "setMaximumPoolSize" and any(v > 1 for v in int_vals):
                            max_val = max(int_vals)
                            reported_pool_owners.add(owner)
                            pool_call = next((c for c in jm.calls if c.owner == owner and c.name == m_name), None)
                            findings.append(
                                _make_finding(
                                    "IO-004",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot}.{jm.name} sets Hikari maximumPoolSize={max_val} on a SQLite datasource; pin writer pool size to 1.",
                                    class_name=cls_dot,
                                    method_name=jm.name,
                                    evidence=f"{owner}.setMaximumPoolSize({max_val})",
                                    line=_method_line_for_pc(jm, pool_call.offset) if pool_call else None,
                                )
                            )
                    for owner, m_name in sorted(jm.non_literal_before_call):
                        if m_name == "setMaximumPoolSize" and owner not in reported_pool_owners:
                            pool_call = next((c for c in jm.calls if c.owner == owner and c.name == m_name), None)
                            findings.append(
                                _make_finding(
                                    "IO-004",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot}.{jm.name} sets Hikari maximumPoolSize dynamically on a SQLite datasource; verify writer pool size is pinned to 1.",
                                    class_name=cls_dot,
                                    method_name=jm.name,
                                    evidence=f"{owner}.setMaximumPoolSize(<non-literal>)",
                                    line=_method_line_for_pc(jm, pool_call.offset) if pool_call else None,
                                )
                            )

                # SEC-001: PlayerCustomClickEvent handler reading payload without getIdentifier() before payload read
                if "PlayerCustomClickEvent" in jm.signature:
                    payload_calls = [
                        c for c in jm.calls if c.name in ("getDialogResponseView", "getTag")
                    ]
                    id_calls = [c for c in jm.calls if c.name == "getIdentifier"]
                    if payload_calls:
                        min_payload = min(payload_calls, key=lambda c: c.offset)
                        min_id = min(id_calls, key=lambda c: c.offset) if id_calls else None
                        if min_id is None:
                            findings.append(
                                _make_finding(
                                    "SEC-001",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot}.{jm.name} reads PlayerCustomClickEvent payload without verifying getIdentifier() first.",
                                    class_name=cls_dot,
                                    method_name=jm.name,
                                    evidence=f"{min_payload.name} at pc={min_payload.offset} without getIdentifier()",
                                    line=_method_line_for_pc(jm, min_payload.offset),
                                )
                            )
                        elif min_payload.offset < min_id.offset:
                            findings.append(
                                _make_finding(
                                    "SEC-001",
                                    jar_name,
                                    jar_path_str,
                                    entry_name,
                                    f"{cls_dot}.{jm.name} reads PlayerCustomClickEvent payload ({min_payload.name}) before calling getIdentifier().",
                                    class_name=cls_dot,
                                    method_name=jm.name,
                                    evidence=f"{min_payload.name}@pc={min_payload.offset} before getIdentifier@pc={min_id.offset}",
                                    line=_method_line_for_pc(jm, min_payload.offset),
                                )
                            )

                # SEC-002: DialogResponseView reads without null/bounds/permission guard
                dialog_reads = [
                    c
                    for c in jm.calls
                    if c.owner == "io/papermc/paper/dialog/DialogResponseView"
                    and c.name in ("getText", "getFloat", "getBoolean", "payload")
                ]
                if dialog_reads:
                    has_guard = jm.has_null_check or any(
                        c.name in ("requireNonNull", "isNaN", "isInfinite", "length", "hasPermission", "trim", "isBlank", "isEmpty")
                        for c in jm.calls
                    )
                    if not has_guard:
                        findings.append(
                            _make_finding(
                                "SEC-002",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} reads DialogResponseView.{dialog_reads[0].name} without visible null, range, or permission guards.",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{dialog_reads[0].owner}.{dialog_reads[0].name}",
                                line=_method_line_for_pc(jm, dialog_reads[0].offset),
                            )
                        )

                # SEC-003: Dynamic command or SQL interpolation with client dialog text or sync command dispatch
                cmd_calls = [
                    c
                    for c in jm.calls
                    if (c.owner == "org/bukkit/Bukkit" and c.name == "dispatchCommand")
                    or (c.owner in ("org/bukkit/entity/Player", "org/bukkit/command/CommandSender") and c.name == "performCommand")
                ]
                if cmd_calls and jm.has_string_concat:
                    from_dialog = bool(dialog_reads) or "PlayerCustomClickEvent" in jm.signature
                    if from_dialog:
                        findings.append(
                            _make_finding(
                                "SEC-003",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} concatenates client DialogResponseView input into {cmd_calls[0].owner}.{cmd_calls[0].name}.",
                                severity="ERROR",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{cmd_calls[0].owner}.{cmd_calls[0].name}",
                                line=_method_line_for_pc(jm, cmd_calls[0].offset),
                            )
                        )
                    elif is_sync_entry:
                        findings.append(
                            _make_finding(
                                "SEC-003",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} dispatches a dynamically concatenated command string via {cmd_calls[0].owner}.{cmd_calls[0].name}; verify inputs are sanitized.",
                                severity="WARN",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{cmd_calls[0].owner}.{cmd_calls[0].name}",
                                line=_method_line_for_pc(jm, cmd_calls[0].offset),
                            )
                        )

                if dialog_reads and jm.has_string_concat:
                    sql_execs = [
                        c
                        for c in jm.calls
                        if c.owner == "java/sql/Statement" and c.name.startswith("execute")
                    ]
                    if sql_execs:
                        findings.append(
                            _make_finding(
                                "SEC-003",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} concatenates DialogResponseView text into raw SQL Statement.{sql_execs[0].name}.",
                                severity="ERROR",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{sql_execs[0].owner}.{sql_execs[0].name}",
                                line=_method_line_for_pc(jm, sql_execs[0].offset),
                            )
                        )

                # SEC-004: PacketEvents listener mutating Bukkit state directly on Netty thread
                if is_packet_listener and jm.name in ("onPacketReceive", "onPacketSend"):
                    mutators = [
                        c
                        for c in jm.calls
                        if c.owner.startswith(("org/bukkit/World", "org/bukkit/block/", "org/bukkit/entity/", "org/bukkit/inventory/"))
                        and c.name in BUKKIT_MUTATOR_NAMES
                    ]
                    has_handoff = any(c.name in SCHEDULER_HANDOFF_NAMES for c in jm.calls)
                    if mutators and not has_handoff:
                        findings.append(
                            _make_finding(
                                "SEC-004",
                                jar_name,
                                jar_path_str,
                                entry_name,
                                f"{cls_dot}.{jm.name} mutates Bukkit state ({mutators[0].owner}.{mutators[0].name}) directly on the Netty packet thread.",
                                class_name=cls_dot,
                                method_name=jm.name,
                                evidence=f"{mutators[0].owner}.{mutators[0].name}",
                                line=_method_line_for_pc(jm, mutators[0].offset),
                            )
                        )

        # IO-004 JAR-wide check: SQLite used without WAL journal_mode pragma anywhere in JAR.
        if sqlite_first_entry is not None and not jar_has_wal_pragma:
            first_entry_name, first_cls_obj = sqlite_first_entry
            first_cls = first_cls_obj.internal_name.replace("/", ".")
            findings.append(
                _make_finding(
                    "IO-004",
                    jar_name,
                    jar_path_str,
                    first_entry_name,
                    f"SQLite JDBC usage detected in {first_cls} without PRAGMA journal_mode=WAL configuration.",
                    class_name=first_cls,
                    evidence="jdbc:sqlite: without WAL pragma",
                )
            )

        # DESC-003: folia-supported manifest check vs bytecode findings.
        if plugin_yml is not None or paper_plugin_yml is not None:
            if folia_supported is True and folia_error_count > 0:
                findings.append(
                    _make_finding(
                        "DESC-003",
                        jar_name,
                        jar_path_str,
                        "paper-plugin.yml" if paper_plugin_yml is not None else "plugin.yml",
                        f"Manifest declares folia-supported: true, but {folia_error_count} Folia bytecode ERROR(s) were detected.",
                        severity="ERROR",
                    )
                )
            elif folia_supported is not True:
                findings.append(
                    _make_finding(
                        "DESC-003",
                        jar_name,
                        jar_path_str,
                        "paper-plugin.yml" if paper_plugin_yml is not None else "plugin.yml",
                        "Manifest does not declare folia-supported: true; plugin will be rejected on Folia servers.",
                        severity="WARN",
                    )
                )

        # Apply @OmniSuppress inSource bytecode annotations on matching classes and methods.
        if findings:
            class_suppress_map: Dict[str, List[Tuple[Tuple[str, ...], str]]] = {}
            method_suppress_map: Dict[Tuple[str, str], List[Tuple[Tuple[str, ...], str]]] = {}
            for _en, cls in parsed_entries:
                cls_dot = cls.internal_name.replace("/", ".")
                if cls.suppress_rules:
                    class_suppress_map.setdefault(cls_dot, []).extend(cls.suppress_rules)
                for mm in cls.methods:
                    if mm.suppress_rules:
                        method_suppress_map.setdefault((cls_dot, mm.name), []).extend(mm.suppress_rules)
            for f in findings:
                if not f.class_name:
                    continue
                cand_rules: List[Tuple[Tuple[str, ...], str]] = []
                cand_rules.extend(class_suppress_map.get(f.class_name, ()))
                if f.method_name:
                    cand_rules.extend(method_suppress_map.get((f.class_name, f.method_name), ()))
                for patterns, reason in cand_rules:
                    if any(fnmatch.fnmatchcase(f.rule_id.lower(), p.lower()) for p in patterns):
                        f.suppressed = True
                        f.suppressions.append(
                            {
                                "kind": "inSource",
                                "status": "accepted",
                                "justification": reason,
                            }
                        )
                        break

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    raw_error_count = sum(1 for f in findings if f.severity == "ERROR")
    raw_warn_count = sum(1 for f in findings if f.severity == "WARN")
    error_count = sum(1 for f in findings if f.severity == "ERROR" and not f.suppressed)
    warn_count = sum(1 for f in findings if f.severity == "WARN" and not f.suppressed)
    suppressed_count = sum(1 for f in findings if f.suppressed)

    return JarAuditSummary(
        jar_name=jar_name,
        jar_path=jar_path_str,
        size_bytes=size_bytes,
        platform=platform,
        plugin_name=plugin_name,
        plugin_version=plugin_version,
        main_class=main_class,
        folia_supported=folia_supported,
        class_count=len(parsed_entries),
        max_major_version=max_major_version,
        tier2_inspected_classes=tier2_inspected_classes,
        elapsed_ms=elapsed_ms,
        error_count=error_count,
        warn_count=warn_count,
        findings=findings,
        suppressed_count=suppressed_count,
        raw_error_count=raw_error_count,
        raw_warn_count=raw_warn_count,
    )


def collect_target_jars(target: Path, recursive: bool = True) -> List[Path]:
    if not target.exists():
        raise FileNotFoundError(f"Target path does not exist: {target}")
    if target.is_file():
        if target.suffix.lower() != ".jar":
            raise ValueError(f"Target file is not a .jar archive: {target}")
        return [target]
    jars: List[Path] = []
    iterator = sorted(target.rglob("*.jar")) if recursive else sorted(target.glob("*.jar"))
    for item in iterator:
        if recursive and any(part in SKIP_DIR_NAMES for part in item.parts):
            continue
        if item.is_file():
            jars.append(item)
    return jars


def _sarif_level_for_severity(sev: str) -> str:
    upper = sev.upper()
    if upper == "ERROR":
        return "error"
    if upper == "WARN":
        return "warning"
    return "note"


def _compute_sarif_fingerprint(
    artifact: str,
    rule_id: str,
    location: str,
    class_name: str,
    method_name: str,
    evidence: str,
) -> str:
    payload = "|".join([artifact, rule_id, location, class_name, method_name, evidence])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _split_location_and_line(location: str, explicit_line: Optional[int]) -> Tuple[str, Optional[int]]:
    if explicit_line is not None and explicit_line > 0:
        clean_loc = TRAILING_LINE_RE.sub("", location)
        return clean_loc, explicit_line
    m = TRAILING_LINE_RE.search(location)
    if m:
        return location[: m.start()], int(m.group(1))
    return location, None


@dataclass(frozen=True)
class WaiverRule:
    waiver_id: str
    rule_patterns: Tuple[str, ...]
    reason: str
    expires: Optional[date]
    status: str
    source_file: str
    jar_patterns: Tuple[str, ...] = ()
    class_patterns: Tuple[str, ...] = ()
    method_patterns: Tuple[str, ...] = ()
    file_patterns: Tuple[str, ...] = ()
    evidence_patterns: Tuple[str, ...] = ()
    fingerprints: Tuple[str, ...] = ()
    owner: Optional[str] = None
    ticket: Optional[str] = None
    global_scope: bool = False


def _normalize_selector_patterns(raw: Any, field_name: str, waiver_id: str) -> Tuple[str, ...]:
    if raw is None:
        return ()
    if isinstance(raw, str):
        val = raw.strip()
        if not val:
            raise ValueError(f"Waiver '{waiver_id}' has empty '{field_name}' selector.")
        return (val,)
    if isinstance(raw, list):
        out: List[str] = []
        for item in raw:
            if not isinstance(item, str) or not item.strip():
                raise ValueError(
                    f"Waiver '{waiver_id}' has non-string or blank entry in '{field_name}'."
                )
            out.append(item.strip())
        if not out:
            raise ValueError(f"Waiver '{waiver_id}' has empty list for '{field_name}'.")
        return tuple(out)
    raise ValueError(
        f"Waiver '{waiver_id}' field '{field_name}' must be a string or list of strings."
    )


def _parse_iso_date(raw: Any, context: str) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        try:
            return datetime.strptime(s, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(
                f"{context} must be an ISO-8601 date YYYY-MM-DD (got {raw!r})."
            ) from exc
    raise ValueError(f"{context} must be an ISO-8601 date YYYY-MM-DD (got {raw!r}).")


def load_waivers(
    paths: Sequence[Path],
    allow_permanent: bool = False,
) -> List[WaiverRule]:
    """Load and strictly validate version-1 YAML waiver files."""
    if not paths:
        return []
    if yaml is None:
        raise ValueError("PyYAML is required to load waiver files (--suppress).")

    rules: List[WaiverRule] = []
    seen_ids: Set[str] = set()
    global_idx = 0

    for wpath in paths:
        if not wpath.is_file():
            raise FileNotFoundError(f"Waiver file not found: {wpath}")
        try:
            doc = yaml.safe_load(wpath.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid YAML in waiver file '{wpath}': {exc}") from exc
        if not isinstance(doc, dict):
            raise ValueError(f"Waiver file '{wpath}' root must be a YAML mapping.")
        version = doc.get("version")
        if not isinstance(version, int) or isinstance(version, bool) or version != 1:
            raise ValueError(
                f"Waiver file '{wpath}' has unsupported schema version {version!r}; expected version: 1."
            )
        raw_list = doc.get("waivers")
        if not isinstance(raw_list, list):
            raise ValueError(f"Waiver file '{wpath}' must declare a 'waivers' list.")

        for entry in raw_list:
            global_idx += 1
            if not isinstance(entry, dict):
                raise ValueError(f"Waiver #{global_idx} in '{wpath}' must be a mapping.")
            raw_id = entry.get("id")
            waiver_id = (
                str(raw_id).strip()
                if isinstance(raw_id, str) and raw_id.strip()
                else f"WVR-{global_idx:03d}"
            )
            if waiver_id in seen_ids:
                raise ValueError(f"Duplicate waiver id '{waiver_id}' in '{wpath}'.")
            seen_ids.add(waiver_id)

            raw_rule = entry.get("ruleId") if "ruleId" in entry else entry.get("rule")
            rule_patterns = _normalize_selector_patterns(raw_rule, "ruleId", waiver_id)
            if not rule_patterns:
                raise ValueError(
                    f"Waiver '{waiver_id}' in '{wpath}' must declare 'ruleId' (or 'rule')."
                )

            raw_reason = entry.get("reason")
            if not isinstance(raw_reason, str) or not raw_reason.strip():
                raise ValueError(
                    f"Waiver '{waiver_id}' in '{wpath}' must declare a non-empty 'reason'."
                )
            reason = raw_reason.strip()

            raw_status = str(entry.get("status") or "accepted").strip()
            if raw_status not in ("accepted", "underReview"):
                raise ValueError(
                    f"Waiver '{waiver_id}' in '{wpath}' has invalid status '{raw_status}' "
                    "(expected 'accepted' or 'underReview')."
                )

            expires_date: Optional[date] = None
            if "expires" in entry and entry["expires"] is not None:
                expires_date = _parse_iso_date(
                    entry["expires"], f"Waiver '{waiver_id}' expires"
                )
            elif not allow_permanent:
                raise ValueError(
                    f"Waiver '{waiver_id}' in '{wpath}' is missing required ISO-8601 'expires' date "
                    "(or pass --allow-permanent-waivers)."
                )

            jar_p = _normalize_selector_patterns(entry.get("jar"), "jar", waiver_id)
            cls_p = _normalize_selector_patterns(entry.get("class"), "class", waiver_id)
            meth_p = _normalize_selector_patterns(entry.get("method"), "method", waiver_id)
            file_p = _normalize_selector_patterns(entry.get("file"), "file", waiver_id)
            ev_p = _normalize_selector_patterns(entry.get("evidence"), "evidence", waiver_id)
            fp_raw = _normalize_selector_patterns(
                entry.get("fingerprint"), "fingerprint", waiver_id
            )
            fp_p = tuple(fp.lower() for fp in fp_raw)
            global_scope = str(entry.get("scope") or "").strip().lower() == "global"

            if not (jar_p or cls_p or meth_p or file_p or ev_p or fp_p or global_scope):
                raise ValueError(
                    f"Waiver '{waiver_id}' in '{wpath}' must specify at least one narrowing selector "
                    "(jar, class, method, file, evidence, or fingerprint) or explicit 'scope: global'."
                )

            owner = (
                str(entry["owner"]).strip()
                if entry.get("owner") is not None and str(entry["owner"]).strip()
                else None
            )
            ticket = (
                str(entry["ticket"]).strip()
                if entry.get("ticket") is not None and str(entry["ticket"]).strip()
                else None
            )

            rules.append(
                WaiverRule(
                    waiver_id=waiver_id,
                    rule_patterns=rule_patterns,
                    reason=reason,
                    expires=expires_date,
                    status=raw_status,
                    source_file=wpath.name,
                    jar_patterns=jar_p,
                    class_patterns=cls_p,
                    method_patterns=meth_p,
                    file_patterns=file_p,
                    evidence_patterns=ev_p,
                    fingerprints=fp_p,
                    owner=owner,
                    ticket=ticket,
                    global_scope=global_scope,
                )
            )
    return rules


def _waiver_matches(
    waiver: WaiverRule,
    rule_id: str,
    jar_name: str,
    norm_artifact: str,
    class_name: str,
    method_name: str,
    file_loc: str,
    evidence: str,
    fingerprint: str,
) -> bool:
    if not any(
        fnmatch.fnmatchcase(rule_id.lower(), pat.lower()) for pat in waiver.rule_patterns
    ):
        return False
    if waiver.jar_patterns:
        if not any(
            fnmatch.fnmatchcase(jar_name, pat) or fnmatch.fnmatchcase(norm_artifact, pat)
            for pat in waiver.jar_patterns
        ):
            return False
    if waiver.class_patterns:
        cls_dot = class_name.replace("/", ".")
        if not any(fnmatch.fnmatchcase(cls_dot, pat) for pat in waiver.class_patterns):
            return False
    if waiver.method_patterns:
        if not any(fnmatch.fnmatchcase(method_name, pat) for pat in waiver.method_patterns):
            return False
    if waiver.file_patterns:
        norm_file = file_loc.replace("\\", "/")
        if not any(fnmatch.fnmatchcase(norm_file, pat) for pat in waiver.file_patterns):
            return False
    if waiver.evidence_patterns:
        if not any(fnmatch.fnmatchcase(evidence, pat) for pat in waiver.evidence_patterns):
            return False
    if waiver.fingerprints:
        if fingerprint.lower() not in waiver.fingerprints:
            return False
    return True


def _build_external_suppression_entry(waiver: WaiverRule) -> Dict[str, Any]:
    props: Dict[str, Any] = {
        "waiverId": waiver.waiver_id,
        "sourceFile": waiver.source_file,
    }
    if waiver.owner:
        props["owner"] = waiver.owner
    if waiver.ticket:
        props["ticket"] = waiver.ticket
    if waiver.expires is not None:
        props["expires"] = waiver.expires.isoformat()
    return {
        "kind": "external",
        "status": waiver.status,
        "justification": waiver.reason,
        "properties": props,
    }


def apply_waivers_to_jar_summaries(
    summaries: Sequence[JarAuditSummary],
    waivers: Sequence[WaiverRule],
    as_of_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Evaluate active vs expired waivers against JAR audit summaries, mutating findings in-place."""
    eval_date = as_of_date or datetime.now(timezone.utc).date()
    active_waivers = [w for w in waivers if w.expires is None or w.expires >= eval_date]
    expired_waivers = [w for w in waivers if w.expires is not None and w.expires < eval_date]

    matched_active_ids: Set[str] = set()
    expired_match_counts: Dict[str, int] = {w.waiver_id: 0 for w in expired_waivers}

    for summary in summaries:
        norm_art = _normalize_jar_name(summary.jar_name, summary.plugin_name)
        for f in summary.findings:
            clean_loc, _ln = _split_location_and_line(f.location, f.line)
            fp_hash = _compute_sarif_fingerprint(
                norm_art,
                f.rule_id,
                clean_loc,
                f.class_name or "",
                f.method_name or "",
                f.evidence or "",
            )
            for w in active_waivers:
                if _waiver_matches(
                    w,
                    f.rule_id,
                    f.jar_name,
                    norm_art,
                    f.class_name or "",
                    f.method_name or "",
                    clean_loc,
                    f.evidence or "",
                    fp_hash,
                ):
                    matched_active_ids.add(w.waiver_id)
                    f.suppressions.append(_build_external_suppression_entry(w))
                    if w.status == "accepted":
                        f.suppressed = True
            for ew in expired_waivers:
                if _waiver_matches(
                    ew,
                    f.rule_id,
                    f.jar_name,
                    norm_art,
                    f.class_name or "",
                    f.method_name or "",
                    clean_loc,
                    f.evidence or "",
                    fp_hash,
                ):
                    expired_match_counts[ew.waiver_id] += 1

        summary.raw_error_count = sum(1 for f in summary.findings if f.severity == "ERROR")
        summary.raw_warn_count = sum(1 for f in summary.findings if f.severity == "WARN")
        summary.error_count = sum(
            1 for f in summary.findings if f.severity == "ERROR" and not f.suppressed
        )
        summary.warn_count = sum(
            1 for f in summary.findings if f.severity == "WARN" and not f.suppressed
        )
        summary.suppressed_count = sum(1 for f in summary.findings if f.suppressed)

    expired_records = [
        {
            "rule_id": "WAIVER-EXPIRED",
            "id": ew.waiver_id,
            "ruleId": list(ew.rule_patterns),
            "expires": ew.expires.isoformat() if ew.expires else None,
            "reason": ew.reason,
            "source_file": ew.source_file,
            "matched_findings": expired_match_counts[ew.waiver_id],
        }
        for ew in expired_waivers
    ]
    unused_records = [
        {
            "id": aw.waiver_id,
            "ruleId": list(aw.rule_patterns),
            "expires": aw.expires.isoformat() if aw.expires else None,
            "source_file": aw.source_file,
        }
        for aw in active_waivers
        if aw.waiver_id not in matched_active_ids
    ]
    return {
        "as_of": eval_date.isoformat(),
        "suppressed_count": sum(s.suppressed_count for s in summaries),
        "expired_waivers": expired_records,
        "unused_waivers": unused_records,
    }


def apply_waivers_to_ui_report(
    report: Dict[str, Any],
    waivers: Sequence[WaiverRule],
    as_of_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Evaluate active vs expired waivers against an audit-ui report dictionary."""
    eval_date = as_of_date or datetime.now(timezone.utc).date()
    active_waivers = [w for w in waivers if w.expires is None or w.expires >= eval_date]
    expired_waivers = [w for w in waivers if w.expires is not None and w.expires < eval_date]

    matched_active_ids: Set[str] = set()
    expired_match_counts: Dict[str, int] = {w.waiver_id: 0 for w in expired_waivers}
    findings = report.get("findings") or []

    for f in findings:
        rid = str(f.get("rule_id") or "")
        fpath = str(f.get("file") or "")
        ev = str(f.get("evidence") or "")
        clean_uri, _ln = _split_location_and_line(fpath, f.get("line"))
        fp_hash = _compute_sarif_fingerprint(clean_uri, rid, clean_uri, "", "", ev)
        supps = list(f.get("suppressions") or [])
        is_sup = bool(f.get("suppressed"))

        for w in active_waivers:
            if _waiver_matches(w, rid, "", "", "", "", clean_uri, ev, fp_hash):
                matched_active_ids.add(w.waiver_id)
                supps.append(_build_external_suppression_entry(w))
                if w.status == "accepted":
                    is_sup = True
        for ew in expired_waivers:
            if _waiver_matches(ew, rid, "", "", "", "", clean_uri, ev, fp_hash):
                expired_match_counts[ew.waiver_id] += 1

        f["suppressed"] = is_sup
        if supps:
            f["suppressions"] = supps

    # Recompute per-file and top-level active/raw counts.
    by_file: Dict[str, List[Dict[str, Any]]] = {}
    for f in findings:
        by_file.setdefault(str(f.get("file") or ""), []).append(f)
    for fs in report.get("files") or []:
        f_list = by_file.get(str(fs.get("file") or ""), [])
        active_err = sum(
            1 for x in f_list if x.get("severity") == "ERROR" and not x.get("suppressed")
        )
        active_warn = sum(
            1 for x in f_list if x.get("severity") == "WARN" and not x.get("suppressed")
        )
        fs["error_count"] = active_err
        fs["warn_count"] = active_warn
        fs["suppressed_count"] = sum(1 for x in f_list if x.get("suppressed"))
        fs["valid"] = active_err == 0

    raw_errors = sum(1 for f in findings if f.get("severity") == "ERROR")
    raw_warns = sum(1 for f in findings if f.get("severity") == "WARN")
    active_errors = sum(
        1 for f in findings if f.get("severity") == "ERROR" and not f.get("suppressed")
    )
    active_warns = sum(
        1 for f in findings if f.get("severity") == "WARN" and not f.get("suppressed")
    )
    suppressed_count = sum(1 for f in findings if f.get("suppressed"))

    expired_records = [
        {
            "rule_id": "WAIVER-EXPIRED",
            "id": ew.waiver_id,
            "ruleId": list(ew.rule_patterns),
            "expires": ew.expires.isoformat() if ew.expires else None,
            "reason": ew.reason,
            "source_file": ew.source_file,
            "matched_findings": expired_match_counts[ew.waiver_id],
        }
        for ew in expired_waivers
    ]
    unused_records = [
        {
            "id": aw.waiver_id,
            "ruleId": list(aw.rule_patterns),
            "expires": aw.expires.isoformat() if aw.expires else None,
            "source_file": aw.source_file,
        }
        for aw in active_waivers
        if aw.waiver_id not in matched_active_ids
    ]

    waiver_meta = {
        "as_of": eval_date.isoformat(),
        "suppressed_count": suppressed_count,
        "expired_waivers": expired_records,
        "unused_waivers": unused_records,
    }
    summ = report["summary"]
    summ["error_count"] = active_errors
    summ["warn_count"] = active_warns
    summ["raw_error_count"] = raw_errors
    summ["raw_warn_count"] = raw_warns
    summ["suppressed_count"] = suppressed_count
    summ["valid_files"] = sum(1 for s in (report.get("files") or []) if s.get("valid"))
    summ["passed"] = active_errors == 0
    summ["expired_waivers"] = expired_records
    summ["unused_waivers"] = unused_records
    report["waivers"] = waiver_meta
    return waiver_meta


def _build_expired_waiver_notifications(
    waiver_meta: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not waiver_meta:
        return []
    as_of_str = str(waiver_meta.get("as_of") or "")
    notifications: List[Dict[str, Any]] = []
    for ew in waiver_meta.get("expired_waivers") or []:
        rule_text = ", ".join(ew.get("ruleId") or [])
        notifications.append(
            {
                "descriptor": {"id": "WAIVER-EXPIRED"},
                "level": "warning",
                "message": {
                    "text": (
                        f"Waiver '{ew['id']}' for rule(s) {rule_text} expired on {ew['expires']} "
                        f"(evaluated as of {as_of_str}) and was not applied."
                    )
                },
                "properties": {
                    "waiverId": ew["id"],
                    "expires": ew["expires"],
                    "sourceFile": ew.get("source_file", ""),
                    "matchedFindings": int(ew.get("matched_findings", 0)),
                },
            }
        )
    return notifications


def build_json_report(
    target: str,
    summaries: Sequence[JarAuditSummary],
    use_javap: bool,
    waiver_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    total_errors = sum(s.error_count for s in summaries)
    total_warns = sum(s.warn_count for s in summaries)
    total_raw_errors = sum(s.raw_error_count or s.error_count for s in summaries)
    total_raw_warns = sum(s.raw_warn_count or s.warn_count for s in summaries)
    total_suppressed = sum(s.suppressed_count for s in summaries)
    total_classes = sum(s.class_count for s in summaries)
    total_tier2 = sum(s.tier2_inspected_classes for s in summaries)
    all_findings = [asdict(f) for s in summaries for f in s.findings]
    by_rule: Dict[str, int] = {}
    for f in all_findings:
        if not f.get("suppressed"):
            by_rule[f["rule_id"]] = by_rule.get(f["rule_id"], 0) + 1

    expired_waivers = list((waiver_meta or {}).get("expired_waivers") or [])
    unused_waivers = list((waiver_meta or {}).get("unused_waivers") or [])

    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target": target,
        "bytecode_analysis_enabled": bool(use_javap),
        "javap_enabled": bool(use_javap),
        "summary": {
            "jars_audited": len(summaries),
            "classes_parsed": total_classes,
            "tier2_classes_inspected": total_tier2,
            "total_findings": len(all_findings),
            "error_count": total_errors,
            "warn_count": total_warns,
            "raw_error_count": total_raw_errors,
            "raw_warn_count": total_raw_warns,
            "suppressed_count": total_suppressed,
            "expired_waivers": expired_waivers,
            "unused_waivers": unused_waivers,
            "findings_by_rule": dict(sorted(by_rule.items())),
        },
        "jars": [
            {
                "jar_name": s.jar_name,
                "jar_path": s.jar_path,
                "size_bytes": s.size_bytes,
                "platform": s.platform,
                "plugin_name": s.plugin_name,
                "plugin_version": s.plugin_version,
                "main_class": s.main_class,
                "folia_supported": s.folia_supported,
                "class_count": s.class_count,
                "max_major_version": s.max_major_version,
                "tier2_inspected_classes": s.tier2_inspected_classes,
                "elapsed_ms": s.elapsed_ms,
                "error_count": s.error_count,
                "warn_count": s.warn_count,
                "raw_error_count": s.raw_error_count or s.error_count,
                "raw_warn_count": s.raw_warn_count or s.warn_count,
                "suppressed_count": s.suppressed_count,
                "findings": [asdict(f) for f in s.findings],
            }
            for s in summaries
        ],
    }


def build_sarif_report(
    summaries: Sequence[JarAuditSummary],
    target_root: Optional[Path] = None,
    waiver_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    sorted_specs = sorted(RULE_CATALOG.values(), key=lambda r: r.rule_id)
    rule_index_map: Dict[str, int] = {spec.rule_id: idx for idx, spec in enumerate(sorted_specs)}
    rules_list = []
    for spec in sorted_specs:
        sarif_level = _sarif_level_for_severity(spec.default_severity)
        rules_list.append(
            {
                "id": spec.rule_id,
                "name": spec.name,
                "shortDescription": {"text": spec.short_description},
                "help": {"text": spec.remediation},
                "defaultConfiguration": {"level": sarif_level},
                "properties": {
                    "category": spec.category,
                    "tags": list(spec.tags),
                },
            }
        )

    # Disambiguate colliding jar_name values across recursive scans.
    jar_name_counts = Counter(s.jar_name for s in summaries)

    def _jar_uri_prefix(s: JarAuditSummary) -> str:
        if jar_name_counts[s.jar_name] <= 1:
            return s.jar_name
        p = Path(s.jar_path)
        if target_root is not None:
            try:
                return str(p.relative_to(target_root)).replace("\\", "/")
            except ValueError:
                pass
        parent_name = p.parent.name
        return f"{parent_name}/{s.jar_name}" if parent_name else s.jar_name

    results = []
    for summary in summaries:
        jar_uri = _jar_uri_prefix(summary)
        norm_artifact = _normalize_jar_name(summary.jar_name, summary.plugin_name)
        for f in summary.findings:
            level = _sarif_level_for_severity(f.severity)
            logical_locations = []
            if f.class_name:
                logical_locations.append(
                    {
                        "name": f.method_name or f.class_name,
                        "fullyQualifiedName": (
                            f"{f.class_name}.{f.method_name}" if f.method_name else f.class_name
                        ),
                        "kind": "function" if f.method_name else "type",
                    }
                )
            clean_loc, start_line = _split_location_and_line(f.location, f.line)
            uri = f"{jar_uri}!/{clean_loc}" if clean_loc != f.jar_name else jar_uri
            phys_loc: Dict[str, Any] = {
                "artifactLocation": {"uri": uri},
            }
            if start_line is not None and start_line > 0:
                phys_loc["region"] = {"startLine": start_line}

            loc_obj: Dict[str, Any] = {"physicalLocation": phys_loc}
            if logical_locations:
                loc_obj["logicalLocations"] = logical_locations

            fp_hash = _compute_sarif_fingerprint(
                norm_artifact,
                f.rule_id,
                clean_loc,
                f.class_name or "",
                f.method_name or "",
                f.evidence or "",
            )
            result_entry: Dict[str, Any] = {
                "ruleId": f.rule_id,
                "level": level,
                "message": {"text": f.message},
                "locations": [loc_obj],
                "partialFingerprints": {
                    "primaryLocationLineHash": fp_hash,
                },
                "properties": {
                    "jar": f.jar_name,
                    "artifact": norm_artifact,
                    "category": f.category,
                    "remediation": f.remediation,
                    "evidence": f.evidence or "",
                },
            }
            if f.rule_id in rule_index_map:
                result_entry["ruleIndex"] = rule_index_map[f.rule_id]
            if f.suppressions:
                result_entry["suppressions"] = f.suppressions
            results.append(result_entry)

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    invocation: Dict[str, Any] = {
        "executionSuccessful": True,
        "endTimeUtc": now_utc,
    }
    notifications = _build_expired_waiver_notifications(waiver_meta)
    if notifications:
        invocation["toolConfigurationNotifications"] = notifications

    return {
        "$schema": SARIF_SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": TOOL_VERSION,
                        "informationUri": "https://github.com/OmniSMP",
                        "rules": rules_list,
                    }
                },
                "invocations": [invocation],
                "results": results,
            }
        ],
    }


def build_ui_sarif_report(
    report: Dict[str, Any],
    waiver_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a SARIF 2.1.0 report from an audit-ui report dictionary."""
    findings = report.get("findings") or []
    rule_ids = sorted({str(f.get("rule_id") or "UI-UNKNOWN") for f in findings})
    rule_index_map: Dict[str, int] = {rid: idx for idx, rid in enumerate(rule_ids)}
    rules_list = [
        {
            "id": rid,
            "name": re.sub(r"[^A-Za-z0-9]", "", rid.title()),
            "shortDescription": {"text": f"OmniSMP Dual-UI configuration validation rule {rid}."},
            "defaultConfiguration": {"level": "error"},
            "properties": {"category": "ui-config", "tags": ["ui", "yaml", "omnisamp"]},
        }
        for rid in rule_ids
    ]

    line_prefix_re = re.compile(r"^Line\s+(\d+):")
    results = []
    for f in findings:
        rid = str(f.get("rule_id") or "UI-UNKNOWN")
        sev = str(f.get("severity") or "ERROR")
        fpath = str(f.get("file") or "")
        msg = str(f.get("message") or "")
        ev = str(f.get("evidence") or "")
        explicit_line = f.get("line") if isinstance(f.get("line"), int) and not isinstance(f.get("line"), bool) else None
        if explicit_line is None:
            m = line_prefix_re.match(msg)
            if m:
                explicit_line = int(m.group(1))
        clean_uri, start_line = _split_location_and_line(fpath, explicit_line)
        phys: Dict[str, Any] = {"artifactLocation": {"uri": clean_uri}}
        if start_line is not None and start_line > 0:
            phys["region"] = {"startLine": start_line}
        fp_hash = _compute_sarif_fingerprint(clean_uri, rid, clean_uri, "", "", ev)
        res_entry: Dict[str, Any] = {
            "ruleId": rid,
            "ruleIndex": rule_index_map[rid],
            "level": _sarif_level_for_severity(sev),
            "message": {"text": msg},
            "locations": [{"physicalLocation": phys}],
            "partialFingerprints": {"primaryLocationLineHash": fp_hash},
            "properties": {
                "kind": str(f.get("kind") or ""),
                "evidence": ev,
            },
        }
        if f.get("suppressions"):
            res_entry["suppressions"] = f["suppressions"]
        results.append(res_entry)

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    eff_waiver_meta = waiver_meta if waiver_meta is not None else report.get("waivers")
    invocation: Dict[str, Any] = {
        "executionSuccessful": True,
        "endTimeUtc": now_utc,
    }
    notifications = _build_expired_waiver_notifications(eff_waiver_meta)
    if notifications:
        invocation["toolConfigurationNotifications"] = notifications

    return {
        "$schema": SARIF_SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": f"{TOOL_NAME}:audit-ui",
                        "version": TOOL_VERSION,
                        "informationUri": "https://github.com/OmniSMP",
                        "rules": rules_list,
                    }
                },
                "invocations": [invocation],
                "results": results,
            }
        ],
    }


def print_human_summary(summaries: Sequence[JarAuditSummary]) -> None:
    print(f"[{TOOL_NAME}] Audited {len(summaries)} JAR archive(s):")
    for s in summaries:
        status = "PASS" if s.error_count == 0 and s.warn_count == 0 else (
            "WARN" if s.error_count == 0 else "FAIL"
        )
        folia_label = (
            "folia=yes" if s.folia_supported is True else (
                "folia=no" if s.folia_supported is False else "folia=n/a"
            )
        )
        print(
            f"  [{status}] {s.jar_name} ({s.platform}, {folia_label}, "
            f"classes={s.class_count}, tier2={s.tier2_inspected_classes}, "
            f"java_major={s.max_major_version}, errors={s.error_count}, "
            f"warns={s.warn_count}, {s.elapsed_ms:.1f}ms)"
        )
        for f in s.findings:
            loc = f"{f.class_name}.{f.method_name}" if f.class_name and f.method_name else f.location
            sup_tag = " [SUPPRESSED]" if f.suppressed else ""
            print(f"      - [{f.severity}]{sup_tag} {f.rule_id} ({loc}): {f.message}")

    total_errors = sum(s.error_count for s in summaries)
    total_warns = sum(s.warn_count for s in summaries)
    total_sup = sum(s.suppressed_count for s in summaries)
    print(f"[{TOOL_NAME}] Summary: errors={total_errors}, warns={total_warns}, suppressed={total_sup}")


# ---------------------------------------------------------------------------
# Test Scaffold Generator (Gradle 8.14 Kotlin DSL)
# ---------------------------------------------------------------------------

VALID_PACKAGE_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
VALID_PLUGIN_RE = re.compile(r"^[A-Z][A-Za-z0-9]{1,40}$")
GRADLE_WRAPPER_VERSION = "8.14.3"
_KNOWN_GOOD_WRAPPER_SHA256 = "2db75c40782f5e8ba1fc278a5574bab070adccb2d21ca5a6e5ed840888448046"


def _write_text_file(path: Path, content: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _validate_wrapper_jar_bytes(raw_bytes: bytes) -> bool:
    if not (20_000 <= len(raw_bytes) <= 256_000):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            names = set(zf.namelist())
            return (
                "org/gradle/wrapper/GradleWrapperMain.class" in names
                and "META-INF/MANIFEST.MF" in names
            )
    except (zipfile.BadZipFile, OSError):
        return False


def _extract_wrapper_from_gradle_home(gradle_home: Path) -> Optional[Tuple[bytes, str]]:
    plugins_dir = gradle_home / "lib" / "plugins"
    if not plugins_dir.is_dir():
        return None
    for plugin_jar in sorted(plugins_dir.glob("gradle-wrapper-main-*.jar"), reverse=True):
        try:
            with zipfile.ZipFile(plugin_jar, "r") as zf:
                if "gradle-wrapper.jar" not in zf.namelist():
                    continue
                raw = zf.read("gradle-wrapper.jar")
                if _validate_wrapper_jar_bytes(raw):
                    return raw, f"extracted:{plugin_jar}"
        except (zipfile.BadZipFile, OSError, KeyError):
            continue
    return None


def _resolve_gradle_wrapper_jar_bytes(prefer_vendored: bool = True) -> Tuple[bytes, str]:
    """Resolve standalone gradle-wrapper.jar bytes via 4-tier offline-first lookup."""
    # Tier 1: Vendored sidecar asset alongside omni_devtest.py
    if prefer_vendored:
        vendored = SCRIPT_DIR / "assets" / "gradle-wrapper.jar"
        if vendored.is_file():
            raw = vendored.read_bytes()
            if _validate_wrapper_jar_bytes(raw):
                return raw, f"vendored:{vendored}"

    # Tier 2: Pure-Python extraction from local Gradle installs (zero subprocess overhead)
    candidate_homes: List[Path] = []
    env_home = os.environ.get("GRADLE_HOME")
    if env_home:
        candidate_homes.append(Path(env_home))
    gradle_bin = shutil.which("gradle")
    if gradle_bin:
        candidate_homes.append(Path(gradle_bin).resolve().parent.parent)
    opt_dir = Path("/opt")
    if opt_dir.is_dir():
        for entry in sorted(opt_dir.glob("gradle-*"), reverse=True):
            if entry.is_dir():
                candidate_homes.append(entry)
    dists_root = Path.home() / ".gradle" / "wrapper" / "dists"
    if dists_root.is_dir():
        for dist_dir in sorted(dists_root.glob("gradle-*/*/*"), reverse=True):
            if dist_dir.is_dir() and (dist_dir / "lib" / "plugins").is_dir():
                candidate_homes.append(dist_dir)

    seen_homes: Set[Path] = set()
    for gh in candidate_homes:
        try:
            resolved = gh.resolve()
        except OSError:
            continue
        if resolved in seen_homes:
            continue
        seen_homes.add(resolved)
        found = _extract_wrapper_from_gradle_home(resolved)
        if found is not None:
            return found

    # Tier 3: Subprocess fallback via installed `gradle wrapper`
    if gradle_bin:
        with tempfile.TemporaryDirectory(prefix="omni_gradle_wrapper_") as tmp_s:
            tmp_dir = Path(tmp_s)
            (tmp_dir / "settings.gradle").write_text('rootProject.name = "wrapper-tmp"\n', encoding="utf-8")
            try:
                proc = subprocess.run(
                    [
                        gradle_bin,
                        "wrapper",
                        "--gradle-version",
                        GRADLE_WRAPPER_VERSION,
                        "--no-daemon",
                        "--quiet",
                    ],
                    cwd=str(tmp_dir),
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                gen_jar = tmp_dir / "gradle" / "wrapper" / "gradle-wrapper.jar"
                if proc.returncode == 0 and gen_jar.is_file():
                    raw = gen_jar.read_bytes()
                    if _validate_wrapper_jar_bytes(raw):
                        return raw, "subprocess:gradle-wrapper"
            except (subprocess.TimeoutExpired, OSError):
                pass

    raise RuntimeError(
        "Unable to resolve gradle-wrapper.jar from vendored assets, local Gradle installations, or PATH. "
        "Pass --allow-missing-wrapper to generate scripts without gradle-wrapper.jar."
    )


def _gradlew_unix_script() -> str:
    return f"""#!/usr/bin/env sh
set -eu
APP_HOME=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
WRAPPER_JAR="$APP_HOME/gradle/wrapper/gradle-wrapper.jar"

# Prefer Java 21 when running on newer host JDKs if JAVA_HOME is unset and JDK 21 is installed.
if [ -z "${{JAVA_HOME:-}}" ] && [ -d "/usr/lib/jvm/java-21-openjdk-amd64" ]; then
    JAVA_HOME="/usr/lib/jvm/java-21-openjdk-amd64"
    export JAVA_HOME
    PATH="$JAVA_HOME/bin:$PATH"
    export PATH
fi

if [ -f "$WRAPPER_JAR" ]; then
    JAVACMD="${{JAVA_HOME:+$JAVA_HOME/bin/java}}"
    JAVACMD="${{JAVACMD:-java}}"
    exec "$JAVACMD" -classpath "$WRAPPER_JAR" org.gradle.wrapper.GradleWrapperMain "$@"
fi

if command -v gradle >/dev/null 2>&1; then
    exec gradle "$@"
fi

echo "ERROR: Neither gradle/wrapper/gradle-wrapper.jar nor a system 'gradle' binary was found." >&2
echo "Install Gradle {GRADLE_WRAPPER_VERSION}+ or run 'gradle wrapper --gradle-version {GRADLE_WRAPPER_VERSION}'." >&2
exit 1
"""


def _gradlew_bat_script() -> str:
    return f"""@echo off
setlocal
set APP_HOME=%~dp0
set WRAPPER_JAR=%APP_HOME%gradle\\wrapper\\gradle-wrapper.jar
if exist "%WRAPPER_JAR%" (
    java -classpath "%WRAPPER_JAR%" org.gradle.wrapper.GradleWrapperMain %*
    exit /b %ERRORLEVEL%
)
where gradle >nul 2>nul
if %ERRORLEVEL%==0 (
    gradle %*
    exit /b %ERRORLEVEL%
)
echo ERROR: Neither gradle-wrapper.jar nor system gradle found. Install Gradle {GRADLE_WRAPPER_VERSION}+. 1>&2
exit /b 1
"""


def _gradle_wrapper_properties() -> str:
    return f"""distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-{GRADLE_WRAPPER_VERSION}-bin.zip
networkTimeout=10000
retries=0
retryBackOffMs=500
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
"""


def _generate_sqlite_wal_repo_java(package: str) -> str:
    return f"""package {package}.storage;

import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class SqliteWalRepository implements AutoCloseable {{
    private final String jdbcUrl;
    private final ExecutorService writerExecutor;

    public SqliteWalRepository(Path dbFile) {{
        this.jdbcUrl = "jdbc:sqlite:" + dbFile.toAbsolutePath();
        this.writerExecutor = Executors.newSingleThreadExecutor(r -> {{
            Thread t = new Thread(r, "omni-sqlite-writer");
            t.setDaemon(true);
            return t;
        }});
    }}

    public void initialize() throws SQLException {{
        try (Connection conn = openConnection(); Statement stmt = conn.createStatement()) {{
            stmt.execute("PRAGMA journal_mode=WAL;");
            stmt.execute("PRAGMA synchronous=NORMAL;");
            stmt.execute("PRAGMA busy_timeout=5000;");
            stmt.execute(
                "CREATE TABLE IF NOT EXISTS player_records ("
                    + "player_uuid TEXT PRIMARY KEY, "
                    + "balance REAL NOT NULL, "
                    + "updated_at INTEGER NOT NULL)"
            );
        }}
    }}

    public CompletableFuture<Void> upsertBalanceAsync(UUID uuid, double balance, long updatedAt) {{
        return CompletableFuture.runAsync(() -> {{
            String sql = "INSERT INTO player_records(player_uuid, balance, updated_at) VALUES(?, ?, ?) "
                + "ON CONFLICT(player_uuid) DO UPDATE SET balance = excluded.balance, updated_at = excluded.updated_at";
            try (Connection conn = openConnection(); PreparedStatement ps = conn.prepareStatement(sql)) {{
                ps.setString(1, uuid.toString());
                ps.setDouble(2, balance);
                ps.setLong(3, updatedAt);
                ps.executeUpdate();
            }} catch (SQLException ex) {{
                throw new IllegalStateException("SQLite write failed", ex);
            }}
        }}, writerExecutor);
    }}

    public Optional<Double> readBalance(UUID uuid) throws SQLException {{
        String sql = "SELECT balance FROM player_records WHERE player_uuid = ?";
        try (Connection conn = openConnection(); PreparedStatement ps = conn.prepareStatement(sql)) {{
            ps.setString(1, uuid.toString());
            try (ResultSet rs = ps.executeQuery()) {{
                if (rs.next()) {{
                    return Optional.of(rs.getDouble(1));
                }}
                return Optional.empty();
            }}
        }}
    }}

    private Connection openConnection() throws SQLException {{
        Connection conn = DriverManager.getConnection(jdbcUrl);
        try (Statement stmt = conn.createStatement()) {{
            stmt.execute("PRAGMA busy_timeout=5000;");
        }}
        return conn;
    }}

    @Override
    public void close() {{
        writerExecutor.shutdown();
        try {{
            writerExecutor.awaitTermination(5, TimeUnit.SECONDS);
        }} catch (InterruptedException ex) {{
            Thread.currentThread().interrupt();
        }}
    }}
}}
"""


def _generate_sqlite_wal_test_java(package: str) -> str:
    return f"""package {package}.storage;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class SqliteWalConcurrencyTest {{

    @Test
    void concurrentReadersAndSerializedWritersSucceedWithoutBusyErrors(@TempDir Path tempDir) throws Exception {{
        Path dbPath = tempDir.resolve("test_wal.db");
        UUID targetUuid = UUID.randomUUID();

        try (SqliteWalRepository repo = new SqliteWalRepository(dbPath)) {{
            repo.initialize();
            repo.upsertBalanceAsync(targetUuid, 100.0, System.currentTimeMillis()).get(5, TimeUnit.SECONDS);

            List<CompletableFuture<Void>> writes = new ArrayList<>();
            for (int i = 1; i <= 50; i++) {{
                double value = 100.0 + i;
                writes.add(repo.upsertBalanceAsync(targetUuid, value, System.currentTimeMillis() + i));
            }}

            ExecutorService readerPool = Executors.newFixedThreadPool(4);
            try {{
                List<Future<Optional<Double>>> reads = new ArrayList<>();
                for (int i = 0; i < 40; i++) {{
                    reads.add(readerPool.submit(() -> repo.readBalance(targetUuid)));
                }}
                CompletableFuture.allOf(writes.toArray(new CompletableFuture[0])).get(10, TimeUnit.SECONDS);
                for (Future<Optional<Double>> read : reads) {{
                    assertTrue(read.get(5, TimeUnit.SECONDS).isPresent());
                }}
            }} finally {{
                readerPool.shutdownNow();
            }}

            Optional<Double> finalBalance = repo.readBalance(targetUuid);
            assertTrue(finalBalance.isPresent());
            assertEquals(150.0, finalBalance.get(), 0.0001);
        }}
    }}
}}
"""


def scaffold_paper_mockbukkit(
    package: str,
    plugin: str,
    out_dir: Path,
    allow_missing_wrapper: bool = False,
) -> List[Path]:
    pkg_path = Path(*package.split("."))
    slug = plugin.lower()
    created: List[Path] = []

    def emit(rel: str, content: str, executable: bool = False) -> None:
        dest = out_dir / rel
        _write_text_file(dest, content, executable=executable)
        created.append(dest)

    emit("gradle/wrapper/gradle-wrapper.properties", _gradle_wrapper_properties())
    try:
        wrapper_bytes, _source = _resolve_gradle_wrapper_jar_bytes()
        wrapper_dest = out_dir / "gradle/wrapper/gradle-wrapper.jar"
        wrapper_dest.parent.mkdir(parents=True, exist_ok=True)
        wrapper_dest.write_bytes(wrapper_bytes)
        created.append(wrapper_dest)
    except RuntimeError:
        if not allow_missing_wrapper:
            raise
    emit("gradlew", _gradlew_unix_script(), executable=True)
    emit("gradlew.bat", _gradlew_bat_script())

    emit(
        "gradle.properties",
        f"""org.gradle.jvmargs=-Xmx2G
pluginGroup={package}
pluginVersion=1.0.0
paperApiVersion=1.21.8-R0.1-SNAPSHOT
mockBukkitVersion=4.80.0
junitVersion=5.14.0
sqliteJdbcVersion=3.47.1.0
""",
    )

    emit(
        "settings.gradle.kts",
        f"""rootProject.name = "{plugin}"
""",
    )

    emit(
        "build.gradle.kts",
        f"""plugins {{
    java
    id("com.gradleup.shadow") version "8.3.5"
    id("xyz.jpenilla.run-paper") version "2.3.1"
}}

group = property("pluginGroup") as String
version = property("pluginVersion") as String

java {{
    toolchain.languageVersion.set(JavaLanguageVersion.of(21))
}}

repositories {{
    mavenCentral()
    maven("https://repo.papermc.io/repository/maven-public/")
}}

dependencies {{
    compileOnly("io.papermc.paper:paper-api:${{property("paperApiVersion")}}")
    implementation("org.xerial:sqlite-jdbc:${{property("sqliteJdbcVersion")}}")

    testImplementation("io.papermc.paper:paper-api:${{property("paperApiVersion")}}")
    testImplementation("org.mockbukkit.mockbukkit:mockbukkit-v1.21:${{property("mockBukkitVersion")}}")
    testImplementation(platform("org.junit:junit-bom:${{property("junitVersion")}}"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}}

tasks.test {{
    useJUnitPlatform()
}}

tasks.shadowJar {{
    archiveClassifier.set("")
    mergeServiceFiles()
    exclude("META-INF/*.SF", "META-INF/*.DSA", "META-INF/*.RSA")
    exclude("META-INF/versions/*/module-info.class", "META-INF/versions/*/org/sqlite/**")
    relocate("org.sqlite", "{package}.libs.sqlite")
}}

tasks.build {{
    dependsOn(tasks.shadowJar)
}}

tasks.runServer {{
    minecraftVersion("1.21.8")
}}

runPaper.folia.registerTask {{
    minecraftVersion("1.21.8")
}}
""",
    )

    emit(
        "src/main/resources/plugin.yml",
        f"""name: {plugin}
version: 1.0.0
main: {package}.{plugin}Plugin
api-version: '1.21'
folia-supported: true
author: OmniSMP
description: Clean-room Paper and Folia plugin scaffold for {plugin}.
""",
    )

    emit(
        f"src/main/java/{pkg_path}/scheduler/TaskDispatcher.java",
        f"""package {package}.scheduler;

import org.bukkit.Location;
import org.bukkit.entity.Entity;

public interface TaskDispatcher {{
    void runEntity(Entity entity, Runnable task);

    void runRegion(Location location, Runnable task);

    void runAsync(Runnable task);
}}
""",
    )

    emit(
        f"src/main/java/{pkg_path}/scheduler/FoliaTaskDispatcher.java",
        f"""package {package}.scheduler;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Entity;
import org.bukkit.plugin.Plugin;

public final class FoliaTaskDispatcher implements TaskDispatcher {{
    private final Plugin plugin;

    public FoliaTaskDispatcher(Plugin plugin) {{
        this.plugin = plugin;
    }}

    @Override
    public void runEntity(Entity entity, Runnable task) {{
        entity.getScheduler().run(plugin, scheduled -> task.run(), null);
    }}

    @Override
    public void runRegion(Location location, Runnable task) {{
        Bukkit.getRegionScheduler().execute(plugin, location, task);
    }}

    @Override
    public void runAsync(Runnable task) {{
        Bukkit.getAsyncScheduler().runNow(plugin, scheduled -> task.run());
    }}
}}
""",
    )

    emit(
        f"src/main/java/{pkg_path}/listener/FoliaSafeJoinListener.java",
        f"""package {package}.listener;

import {package}.scheduler.TaskDispatcher;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class FoliaSafeJoinListener implements Listener {{
    private final TaskDispatcher dispatcher;
    private final Map<UUID, Long> lastHandledMillis = new ConcurrentHashMap<>();
    private final long cooldownMillis;

    public FoliaSafeJoinListener(TaskDispatcher dispatcher, long cooldownMillis) {{
        this.dispatcher = dispatcher;
        this.cooldownMillis = cooldownMillis;
    }}

    @EventHandler
    public void onPlayerJoin(PlayerJoinEvent event) {{
        Player player = event.getPlayer();
        long now = System.currentTimeMillis();
        Long previous = lastHandledMillis.put(player.getUniqueId(), now);
        if (previous != null && (now - previous) < cooldownMillis) {{
            return;
        }}
        dispatcher.runEntity(player, () -> {{
            if (player.isOnline()) {{
                player.setInvulnerable(false);
            }}
        }});
    }}

    public boolean wasHandled(UUID uuid) {{
        return lastHandledMillis.containsKey(uuid);
    }}
}}
""",
    )

    emit(
        f"src/main/java/{pkg_path}/{plugin}Plugin.java",
        f"""package {package};

import {package}.listener.FoliaSafeJoinListener;
import {package}.scheduler.FoliaTaskDispatcher;
import {package}.scheduler.TaskDispatcher;
import {package}.storage.SqliteWalRepository;
import org.bukkit.plugin.java.JavaPlugin;

import java.sql.SQLException;

public final class {plugin}Plugin extends JavaPlugin {{
    private TaskDispatcher dispatcher;
    private SqliteWalRepository repository;

    @Override
    public void onEnable() {{
        getDataFolder().mkdirs();
        this.dispatcher = new FoliaTaskDispatcher(this);
        this.repository = new SqliteWalRepository(getDataFolder().toPath().resolve("{slug}.db"));
        try {{
            this.repository.initialize();
        }} catch (SQLException ex) {{
            getLogger().severe("Failed to initialize SQLite WAL storage: " + ex.getMessage());
            getServer().getPluginManager().disablePlugin(this);
            return;
        }}
        getServer().getPluginManager().registerEvents(new FoliaSafeJoinListener(dispatcher, 1000L), this);
    }}

    @Override
    public void onDisable() {{
        if (repository != null) {{
            repository.close();
        }}
    }}
}}
""",
    )

    emit(f"src/main/java/{pkg_path}/storage/SqliteWalRepository.java", _generate_sqlite_wal_repo_java(package))

    emit(
        f"src/test/java/{pkg_path}/FoliaSafeListenerTest.java",
        f"""package {package};

import {package}.listener.FoliaSafeJoinListener;
import {package}.scheduler.TaskDispatcher;
import org.bukkit.Location;
import org.bukkit.entity.Entity;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockbukkit.mockbukkit.MockBukkit;
import org.mockbukkit.mockbukkit.ServerMock;
import org.mockbukkit.mockbukkit.entity.PlayerMock;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class FoliaSafeListenerTest {{
    private ServerMock server;

    @BeforeEach
    void setUp() {{
        server = MockBukkit.mock();
    }}

    @AfterEach
    void tearDown() {{
        MockBukkit.unmock();
    }}

    @Test
    void joinListenerDispatchesEntityTaskWithRateLimit() {{
        List<UUID> dispatchedEntities = new ArrayList<>();
        TaskDispatcher testDispatcher = new TaskDispatcher() {{
            @Override
            public void runEntity(Entity entity, Runnable task) {{
                dispatchedEntities.add(entity.getUniqueId());
                task.run();
            }}

            @Override
            public void runRegion(Location location, Runnable task) {{
                task.run();
            }}

            @Override
            public void runAsync(Runnable task) {{
                task.run();
            }}
        }};

        FoliaSafeJoinListener listener = new FoliaSafeJoinListener(testDispatcher, 5000L);
        server.getPluginManager().registerEvents(listener, MockBukkit.createMockPlugin());

        PlayerMock player = server.addPlayer("TestPlayer");
        assertTrue(listener.wasHandled(player.getUniqueId()));
        assertEquals(1, dispatchedEntities.size());
        assertEquals(player.getUniqueId(), dispatchedEntities.get(0));
    }}
}}
""",
    )

    emit(f"src/test/java/{pkg_path}/storage/SqliteWalConcurrencyTest.java", _generate_sqlite_wal_test_java(package))

    emit(
        "README.md",
        f"""# {plugin} Test Scaffold (Paper 1.21.8 + MockBukkit + Folia)

Generated by `{TOOL_NAME}` using Gradle {GRADLE_WRAPPER_VERSION} Kotlin DSL.

## Commands

- Run JUnit 5 + MockBukkit unit and SQLite WAL tests: `./gradlew test`
- Build relocated shadow JAR: `./gradlew shadowJar`
- Run Paper dev server: `./gradlew runServer`
- Run Folia dev server: `./gradlew runFolia`
- Generate full Gradle wrapper JAR (optional): `gradle wrapper --gradle-version {GRADLE_WRAPPER_VERSION}`
- Static bytecode audit: call the MinecraftKit tool `mc_devtest_audit_plugin_jar` with `jar_path` set to `build/libs/{plugin}-1.0.0.jar`
""",
    )

    return created


def scaffold_fabric_gametest(
    package: str,
    plugin: str,
    out_dir: Path,
    allow_missing_wrapper: bool = False,
) -> List[Path]:
    pkg_path = Path(*package.split("."))
    mod_id = re.sub(r"[^a-z0-9_]", "", plugin.lower())
    created: List[Path] = []

    def emit(rel: str, content: str, executable: bool = False) -> None:
        dest = out_dir / rel
        _write_text_file(dest, content, executable=executable)
        created.append(dest)

    emit("gradle/wrapper/gradle-wrapper.properties", _gradle_wrapper_properties())
    try:
        wrapper_bytes, _source = _resolve_gradle_wrapper_jar_bytes()
        wrapper_dest = out_dir / "gradle/wrapper/gradle-wrapper.jar"
        wrapper_dest.parent.mkdir(parents=True, exist_ok=True)
        wrapper_dest.write_bytes(wrapper_bytes)
        created.append(wrapper_dest)
    except RuntimeError:
        if not allow_missing_wrapper:
            raise
    emit("gradlew", _gradlew_unix_script(), executable=True)
    emit("gradlew.bat", _gradlew_bat_script())

    emit(
        "gradle.properties",
        f"""org.gradle.jvmargs=-Xmx2G
mavenGroup={package}
modVersion=1.0.0
minecraftVersion=1.21.4
yarnMappings=1.21.4+build.8
loaderVersion=0.16.10
fabricApiVersion=0.119.2+1.21.4
junitVersion=5.11.4
sqliteJdbcVersion=3.47.1.0
""",
    )

    emit(
        "settings.gradle.kts",
        f"""pluginManagement {{
    repositories {{
        maven("https://maven.fabricmc.net/")
        gradlePluginPortal()
        mavenCentral()
    }}
}}

rootProject.name = "{plugin}"
""",
    )

    emit(
        "build.gradle.kts",
        f"""plugins {{
    id("fabric-loom") version "1.10.5"
    java
}}

group = property("mavenGroup") as String
version = property("modVersion") as String

java {{
    toolchain.languageVersion.set(JavaLanguageVersion.of(21))
}}

repositories {{
    mavenCentral()
    maven("https://maven.fabricmc.net/")
}}

dependencies {{
    minecraft("com.mojang:minecraft:${{property("minecraftVersion")}}")
    mappings("net.fabricmc:yarn:${{property("yarnMappings")}}:v2")
    modImplementation("net.fabricmc:fabric-loader:${{property("loaderVersion")}}")
    modImplementation("net.fabricmc.fabric-api:fabric-api:${{property("fabricApiVersion")}}")
    implementation("org.xerial:sqlite-jdbc:${{property("sqliteJdbcVersion")}}")

    testImplementation(platform("org.junit:junit-bom:${{property("junitVersion")}}"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}}

fabricApi {{
    configureTests {{
        createSourceSet.set(false)
        modId.set("{mod_id}")
        enableGameTests.set(true)
        enableClientGameTests.set(false)
        eula.set(true)
    }}
}}

tasks.test {{
    useJUnitPlatform()
}}
""",
    )

    emit(
        "src/main/resources/fabric.mod.json",
        json.dumps(
            {
                "schemaVersion": 1,
                "id": mod_id,
                "version": "1.0.0",
                "name": plugin,
                "description": f"Clean-room Fabric mod and headless GameTest scaffold for {plugin}.",
                "authors": ["OmniSMP"],
                "license": "MIT",
                "environment": "*",
                "entrypoints": {
                    "main": [f"{package}.{plugin}Mod"],
                    "fabric-gametest": [f"{package}.gametest.{plugin}GameTest"],
                },
                "depends": {
                    "fabricloader": ">=0.16.0",
                    "minecraft": ">=1.21.4",
                    "java": ">=21",
                    "fabric-api": "*",
                },
            },
            indent=2,
        )
        + "\n",
    )

    emit(
        f"src/main/java/{pkg_path}/{plugin}Mod.java",
        f"""package {package};

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.concurrent.atomic.AtomicBoolean;

public final class {plugin}Mod implements ModInitializer {{
    public static final String MOD_ID = "{mod_id}";
    private static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);
    private static final AtomicBoolean SERVER_STARTED = new AtomicBoolean(false);

    @Override
    public void onInitialize() {{
        ServerLifecycleEvents.SERVER_STARTED.register(server -> {{
            SERVER_STARTED.set(true);
            LOGGER.info("Initialized {{}} server hooks.", MOD_ID);
        }});
        ServerLifecycleEvents.SERVER_STOPPING.register(server -> SERVER_STARTED.set(false));
    }}

    public static boolean isServerStarted() {{
        return SERVER_STARTED.get();
    }}
}}
""",
    )

    emit(
        f"src/main/java/{pkg_path}/gametest/{plugin}GameTest.java",
        f"""package {package}.gametest;

import {package}.{plugin}Mod;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.test.GameTest;
import net.minecraft.test.TestContext;

public final class {plugin}GameTest implements FabricGameTest {{

    @GameTest(templateName = FabricGameTest.EMPTY_STRUCTURE)
    public void serverLifecycleListenerRegistered(TestContext context) {{
        context.assertTrue(
            {plugin}Mod.isServerStarted(),
            "Expected server started lifecycle listener to trigger before GameTest execution."
        );
        context.complete();
    }}
}}
""",
    )

    emit(f"src/main/java/{pkg_path}/storage/SqliteWalRepository.java", _generate_sqlite_wal_repo_java(package))
    emit(f"src/test/java/{pkg_path}/storage/SqliteWalConcurrencyTest.java", _generate_sqlite_wal_test_java(package))

    emit(
        "README.md",
        f"""# {plugin} Test Scaffold (Fabric + fabric-gametest-api-v1)

Generated by `{TOOL_NAME}` using Gradle {GRADLE_WRAPPER_VERSION} Kotlin DSL and Fabric Loom 1.10.5.

## Commands

- Run JUnit 5 unit and SQLite WAL tests: `./gradlew test`
- Run headless Fabric server GameTest suite: `./gradlew runGametest`
- Build mod JAR: `./gradlew build`
- Generate full Gradle wrapper JAR (optional): `gradle wrapper --gradle-version {GRADLE_WRAPPER_VERSION}`
- Static bytecode audit: call the MinecraftKit tool `mc_devtest_audit_plugin_jar` with `jar_path` set to `build/libs/{plugin}-1.0.0.jar`
""",
    )

    return created


# ---------------------------------------------------------------------------
# UI Schema Auditor (Chest menus/*.yml & Paper/Mojang dialogs/*.yml)
# ---------------------------------------------------------------------------

VALID_CHEST_SIZES: frozenset[int] = frozenset({9, 18, 27, 36, 45, 54})
VALID_DIALOG_TYPES: frozenset[str] = frozenset(
    {"notice", "confirmation", "multi_action", "dialog_list", "server_links"}
)
VALID_DIALOG_INPUT_TYPES: frozenset[str] = frozenset(
    {"text", "boolean", "number_range", "single_option"}
)
ALLOWED_DIALOG_TOP_KEYS: frozenset[str] = frozenset(
    {
        # Native Mojang 1.21.6 - 26.3+ Dialog schema keys
        "type",
        "title",
        "external_title",
        "body",
        "inputs",
        "can_close_with_escape",
        "pause",
        "after_action",
        "action",
        "actions",
        "yes",
        "no",
        "dialogs",
        "exit_action",
        "columns",
        "button_width",
        # OmniSMP Dual-UI declarative dialog keys
        "id",
        "can-close-with-escape",
        "rate-limit-ms",
        "timeout-seconds",
        "cancel-keyword",
        "locales",
        "permission",
        "fallback-menu",
    }
)


ACC_ENUM = 0x4000
VALID_BUKKIT_MATERIAL_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
VALID_NAMESPACED_MATERIAL_RE = re.compile(r"^[a-z][a-z0-9_.-]*:[a-z0-9_/.-]+$")
TEMPLATE_PLACEHOLDER_RE = re.compile(r"(\{[^}]+\}|%[^%]+%)")
CUSTOM_HEAD_PREFIXES = ("BASE64:", "HEAD:", "PLAYER_HEAD:", "TEXTURE:")
YAML_INLINE_SUPPRESS_RE = re.compile(
    r"#\s*omni-suppress:\s*([A-Za-z0-9_*, -]+?)(?:\s+reason=\"([^\"]*)\"|\s+reason='([^']*)')?\s*$"
)
DEFAULT_ALLOWED_MATERIAL_NAMESPACES: frozenset[str] = frozenset(
    {
        "omnisamp",
        "itemsadder",
        "oraxen",
        "nexo",
        "mmoitems",
        "mythicmobs",
        "craftengine",
        "executableitems",
        "crucible",
        "ia",
        "head",
        "hdb",
        "headdatabase",
    }
)

# Canonical Bukkit modern Material union across Paper 1.21.4 - 26.3 (1,816 constants, zlib+base85).
_EMBEDDED_BUKKIT_MATERIALS_ZLIB_B85 = (
    "c-n<sTehPxuKmw!dfn9nAmAia0Mk5@llo!)v$%TNl1)y1)QR>s7;MS1{J_;*o2iRa=#I7-=VNT<OVc)O-yGN2Y)Rg?El!HsM"
    "_4zP-o?16d<#<>960XHmY7E~-TUc&to=P@IE3aE)`a3+#d&C^XG)ltu&(<Okj@#d%{)Mc2|mJbOTav29hz&Bx29iGzT48wwg"
    "m5H7*5}l5*!g@2lCdxnk_EJ()7axa=yTI&F5I><~<$Zen;Hz<E0tH_V{4k4Y7S@*be);g(VZ~qgf#1sqMqG9bLFCJ-qGIg|)"
    "|miy%cxND8GG-xkn)2+J|Y4Ic2p+M$eJ_@eVXKxPZ5v$|jzo30;*c&zP?Ps})%X&Ir&@X(2_UypsRa#`a0(rjA;kLZpu3~_="
    "R!kD>vALnPU>`xrxHh{IY&#)zE9{INcQ<0x!HGk10uEP$uT$?9m8aGe}fbkmjN2*)_+p{3H=cT!A%8)gP%=T;n+p{pvPJ|od"
    "+VrhQtgM1!jR`5nuE-m^u=XX@@D-BbD==?kAMBr)3}0|<_%=a^WeEfQ^Z{>Nn*rZwGithqrp4L~-9mL9!VUjC`d7f;ZHaM9!"
    "kVOG4WY9z?lYoe0`-t!9|5*~?e9mo^kBu!%>g#2YY(Q)Zc0SaIsxOvnBa;aQB<B~(Kr#leuxrF6aemvB~>VcLZ3t?6*6KCvY"
    "c~g{jn(OBapR6@I-l;w-|lab!gh>3bhf8C{Hq29+w&NDTEK`I3~0J2BA}FpSnSEg+8SM@bk>fGGnV{5T|wtTPPs3=69E#li2"
    "*KhBL2wwEOz#QQL&NkLG(Hn!n&9z)dY+rQnBz2agMOrgyK8eRzUfyv848Aam>{;r@J;<&L@0+N^UYCAb;`H4H|y1!9~E(}lv"
    "X0tcph+n1?n>4|@BEdf|q!+%|i0SB4i0A*4c3aYU^WQ8SJ^+klJ3+1dWgYs)wQi|p%Egh0cQvg^|Af$IbQy9=$UjX`6?uuaH"
    "y_C!Aa1WIVOG-5eeEBr5KO|UvBAFsO<;D9QGB-+y!*+1Txh?&8tYg1Du)Tu662CxA5}TTISSXI6frrKTq(9;&;?kiz>7l!yH"
    "h2oZ9h3o01!@zzUib(1K~yq9%`c6UHGjk0n#o}*G?Ss}@NZD#V$l?A3GXV3K$4sh#Rw3?(DUH$%0E(TEJ}?LU@rr~!<6cr0h"
    "%mJVzUI)Xbljn6^6~0L9$y1li_++UeI&;ro^i45+dUziR%QV6Z0iL*)O3H@_|loEMQU+lFpu)@djOUV$qaPy@9i7X2__MXp8"
    "U6dV$xwT=(l0D>@GQIAug;W`GvKQe;z>$d<;T-*xXgv>XkHFRJeyqK@v+z_{(V4-Hv_AED$BI^Q-+ZeYCB@j9-Dr?wA>Zo;x"
    "^%2e7f783&fZC~Z*xD65P{6f~%HbaZyIQ;g|Y_JVNv^;<<hiQ#?5k$PlV_%=9p)l$2eCrp?g-U46x5WT@lb=<74~U_00E3MQ"
    "m@VER40wEwt+~?e%PWV~05|uneSnY*=~p;#oI=7n_h9<&I$&Q|mqw&$243dTV7~ZwgwYNdBfVO}6jre-%Op4~P^2LScns)QZ"
    "UiG3M<}<L3UEss!HjTV0?MEmO=S+@1eq947>b8P<|xhr4&#Jzp^|VC$SHzIPDBai6!}<ASPkYBlABgw9zv~3Wo}V|QbZ@X4("
    "V)yBQU6=>fpcB6wo{Xf~AB>f32Dy{XA1^!qFh0H4NB~q%I~=Z9h#7g#3nyaI3*x2=gkHA=Cs-7rhlb{6x=j=vN&2nGiH3{%?"
    "m@{+sMT*ace_*hg_OC;@Dz%>U#<4qdAY_W?qvjJN%E^C;gE7t{6yEqlKykhYPkNraSv!(sphCx+lz>If6(?<?=%Ylr4Tf55R"
    "5q>3Ek3PlQ^02RBg(93Z1ipe{Z7|{#GW?3N$>(O!|hMB)cD{Vw4?$lp0^42viuU{o_IfxcLX4z)uhA5WO4Bi1Rg;MZeh#r~="
    "uk7%jPBNfqnuK>m7MT_m$GKT>!iU9mrQb+XI1nauWEjwj(8zJ@D{^Xy0_jCa9L1|Kn&a{WyP6d*&Gnjdgz@$$*Y;R9*ba~8C"
    "y8JRYm%iH4A@f(*oUji;?fn64>3SBO$>V{mhW*0qpLhiZ_T!++wP0WLwf^3F(*W{Ju*0@z}jNE6dM_awhB`x!gy--tskH@x*"
    "Vn*V(^p&+c=3cXv5Uo`iQSEBs7O6WwE{?)>g3L5F>%)uo;tI)+?4tJw|-nYJw>2=`3EoM3n%=37Ib(s<0>iw7jGwZ)B+WOO2"
    "TW2Z)lM2p@rLT%mn$crP+AH_lM{fkOlZ^<CVR@iqOp#wm5>0=XImNY`zV^xaDB(;cHSfxeGa@-si0e9QEqIar0-qbn@BbfI~"
    "MN|AJnitNMKF)0wIlwiou%_bwnNhfbpgaN;eBf56^;AQc;_FWJ0a=UM-FHWMojKT6gz!ZIH$>dx8MdbybCJoJ4hLITy9H^75"
    "A#Ii=u4RHoWi0EU%po0<c``r09FZ|812O_Q9wVV1gb}S{FamaX#e^GO)f5k|h%Ym?Ln|h5WR)aS2s^Ionz6a3fULub`~k}X("
    "!Cm7cg^xVV)NwiHzRIU37Zf(ab$i8aa;3{8(ZR>btYDV<%}U*PC%Mh#=d<eUW4XLP#eq8J(B7zBds>Usc9vqZd*R7pfHFgG%"
    "x)+HVf#w#O4(&sc!;4=KjDHn=P~$AavmI4m$%=64FOkG!BL<G7XbC#SXbE#${X%zH7G38b-b(;n>tZB4hgi!=^k8=QD?H-ql"
    "9NHcP{v+*xF~?N|4f8QUxkdvd4E^19z;h}{KD+;~;#lH=T}_bv#rladrWDQJpVGnt}sOQrB7lh6Y|DA*Nj7z321WFaamseXY"
    "z##2Kx_iMpH|G=K#(;S<4To#(SvdqLvk=L+n$NX8EvF~UaMksKA1NcIrxH0kasuWs(DfCrYbghW`Zbc@RRZ0TU1fxkZp{Q~x"
    "-c+IpIGs8~)*w@{M41Uvn3)j8nOz^3p5BsvrA`${WeVh4#K9W=!I%u1ZNIiKI&JPFPLcf=@f;?o)k_zL`O(`cfG$qYU>B-8x"
    "DR792>&oEMkawGIFWNm*U_Zf{Q=`ek)L6hji{Pg`dNZe!5q4DIK}8D%Da6EzYjeF43T7=9B&8%&SBkmz<pzj7={n@3m0h>`Y"
    "SJB+Y0o1kA`Q`ai%>(Y&u~&c)48Y95@H)rI*n^k|<J_=VWxnveaUE35?Q3LfaTnJ|OA?#j}h(^BV^FD8oomX%<oMBi&Ea^!U"
    "p$T$0pX6$D#ZMY6S(G+AAE#ixt(!w;ykr|97dkqTDL&pbfQmXQn4G#^n;CMEt1^0>C-a1>i`JesXYs&`LPs8Dcj@LHzPAhsZ"
    "NOj^(>6iIvz)N4v=|AZF>ND2iP6WShW_w$b?a)Z<XmtJnzn&HVeFiT!6k~v>Awi~|wt%n8#-gc#}K*bR62F^IJd#0&s{Bs*V"
    "93>zCzx6zDtslH;!tn0Pg@XWSrT1_#p+pr$6amCp>~Mo&t`_|^gspw#MtFl5a^t^8L)IF=%kuD>))9E)NJ(f2%Y0RAX0hK#@"
    "gH@KSDa)}*#0g4m?m?>_R^J?Eb&g4kmRn$DW;AVJ9Y6_e)HrMIbm}X;|;r+dk=oh&Aal*h6gj!X3favKJ+-Hg~gPuI|DxYKE"
    "!J%iwfjh^Azdmc4%{Vs+WMfMOFs=gi(Jh04h+N7GZe8BXD-d`oF!meZn0EF%$x_WD|^oR`8QVjspb9nu?+v6bO??T|!8ZpeT"
    "kc<`6-s6d?#M0t8_-CJ-ngfg*|s6i`4wp&K_75_wLHM48-5!5z4$31bKOWxtXDI}?TE#Q~u1IrF8V7g=cbn8vOw!`Pk$9@~>"
    "FV|yd>*j@-4+q0}=dxvyv?@4{#Pc^n@QpWZKaBNRPJ+>!W$Myv5*q#YDwy!B^0mzpb+p#?pIJQrcDTE!{-<J@kd>a9(SCX`1"
    "Lzr^SW}sEejMOcGT)7tJ+I6hFndj{5<qAf`HH^|(6(gVPIE1OFWMYb1t~jk`OsI1A6-^A+w2HPszOH+nyE+L7@B5_HL%S|3S"
    "H`S&$~uR@^MMa=HJ_t&wGV6})RJfp6=UdUnGGf!@peFWe5}wTF;QLg!WIDSnZ<X&ejkUReiG#o!A0AmJ)p>+HjdXU=^G*TGW"
    "+`n$0YodyAd-+uZHKv$oy<j&c4yU*uPei9`QYt_25^|vG3`pTcAGhd~Gi$o8_ZSo=u0R)I79L)EL+G^X2j)@8Tlv;b?%3o}L"
    "5>U|FJSWRdKNL=Id<Ox+S;iX=%Y*IbB{E{f$CRLI>E5!`K%nEEL~MK8r1cPwd&fCTNh2uQcZGId%kQkO+yih)fh{|EQC#S}I"
    "F>F;avzWmvr0lmhb9d|49Y^BOPpDD=9W(q?O5SeE(E#P@fVca~Ra1sD2igy)d{!)=|c*>f23!!v6Qz1=eDlpF_&!sYZEkUW)"
    "1lLoTHo*}%eMtjv8glcR^mBrS6}o%iQSH!l==rq%dA^73k!A4o`_NzVM9_e-`;m99@10OL&fwM1A6-u+Ic+o<aCU%p<PJSHZ"
    "Io#wBEMq)ij3VWCAOWQv1;X#H4mZXQiT^j0-ff?51Dv&)^3HgOz;<Qr)(JMnJb37XGc>XZ5i#TPdM$Z&yvVaP7~N@Y?5@|hQ"
    "c1)z`7eZiQ1PN%690McD?$y1n$~R>iJ`BCvR!&=?h#{hVAp2wy~>al4fljYZ#~5DyDU`(X5YePdKmHlUVmOp(>EqY>Ivj{H9"
    "qK2^*@`>`7GoEx~HGjF1gmYc@yA1+FTi*6g<!Xy{=$i+?{FR=wc4;ltF7?x!D3Yag|pkEVr>rfrX9s~$~z9$iZw&)V=<x8Cu"
    "r-Hx`!j@nko^Hw_A_Boa<bFACs_@y<Dp~~3nX-sWz^sR0z+Z(P)qF;rejS4X|V`CzdA$Agg4Y;p$#Mug5-ki2ZpOzpfB+0B3"
    "g`yS@Su>d<<s_*3DG60k#Zv)mmdlxV(UoFUm&&!qG)0xB*y=5DPIad&YfqC-o?~^GI8>trzMxi_z=7^K3}6}ee~c>Q5?NO42"
    "(iclu^)$F8F8SNunE-?M{!L;9IkoD0bAl++>=-d+A@yjtt4>E*!v5^$GN%hgQ0kEmmmjk8M=3nx>Tg~C^!XiiK)XlpHxs7%3"
    ")YJhOXa7AAZqf+(oA3=#wcsJ!ihM8~fp@aakJKp-_%)$M^@HTn>cC7-bi_Q9ccc?C`2$q-ttf>ZnSfiKvsYRz=yIPnId_gp{"
    "+|Hj3&m;=Y{K#EX1dzmhRyZSP%&o6Nn9>|J_G73J+Rl($L*zs)|l#-tnlSz!jf5%ujs%X$C#k3;`w(SI$Va;}bvJ2kV+wAds"
    "KeDurg2weO_+pVaBDe_)9@z%I&c?2MP9SuKn@iPv?5FfpzBF6J;-?`VFVT`y1_lD4>+kWnSv6cY#ZwXp5b9iYwOW>@ytE+d@"
    "Zyuvbh-3S-fi{p$4R)f<{gTGb=qLsQlXiK>9!|F6usI{PMuW+yGB)F&Ov*^e5YZ)@kx^!O(4TP{D`lz}{^tZ8?q_Cg!LM1&a"
    "{z{*i2#FXHX!4DhVZTnC-Xmi4bIS9>^{ef-}Gpa^dF9*Cg>S%g^r_!C`_6<7c5Jvf@D9sNnfGg*psq&kxS$^x>qBsnq$&<+O"
    "B1GY89Kb(*CTxHLKW_Rc**Jd$DvImf3-IviZvHyUJUx(r&A?(aP+xa@(uUcUJjLRcSv}yslxv@p#&^7~9ZH#~7!bb|_#s2h<"
    "SlTxx6|@VdAF#>4ms-B#SwDwRV1j^_#Cew@Q(ceuv|H_d5GqzD2{6*<lnBw?mQ9AzeoIt@h{V-{FL%#!BXEJ>+Zp(VZ)h~cG"
    "(b#y5S8e9sTBWQO?mcXP9IF)ko<{8Q1rli!*-S(lM71+pADGWS~?22#0&iI2%*j>}FpuZn5j=v|n0&>DB=4sW6#Ek(Z$rG$K"
    "i(3OqmhHSC-R6KQk#+}^tWLC*d~QoAA#V^k;iL}F60|NQ$xnFAJmrmDrHB~Q%uo@yg#`pNFN)C-GbUupSegJ4$&qEm-Yj9`("
    "h^4nPKceGhwR}J=ln}z#lka=_YB1AW$ayF;?@6Uf}CK6?vYgc8F7^-oRpcE+B^EBf{LW6sk7tfxj|Ey>3ELL@$?m-A#j^eSX"
    "=a^*<sEhP9OLS9`c5}uyQGI`x1nhV;HXswsR#+jy<g_6~h5#m)&h_5}NjbiCiV-onk<^WZLDoIBH5q3$PqI5!hpsEdJWa?5%"
    "}hLnT=~wL|KsJ;~MMDbX~M;-Lwke<q>!&P1zkCID~K3?f^H%!G5tHO0=D`0^p_h)J|=m<e>kNit=#4p@dc{G$rm=scJfhQ|r"
    ";QbIy#tpmK`>b7YD_0jJ@L^gUKz&t<2U<)$(i*Ffw+LM%a2O_gZ>fq%lmpNkBb`6a)75(xh9gI^kQtq0T@~3ZS_!yJ3Zxes{"
    "zUFIE@z^@Ke0+HUMX0CA;$}~hN>6uk$=BEV<%RsKq)!|xrpUbfOtDVz8RzBKnkurcz9BqGDKeKWwIxwz>^IpaUU$`$L~(nu&"
    "nEHmp=p7Oo0UAhw<r#Msp?RX8B;}8L`p^!DRSp5vf33P+j%p?-5bl&aT_4rHZ#84lb{s4Xco1D7E~H7v8i(w$X&AlldY7RWi"
    "2kD+$A$U>5xr=Bd9Zu^kuaB)E7DEQT5}@<eBgX!x0$fK@XgiO_So}@4)Z)lggCkL%|gBjzrp1nW%iSl~8h~l_GbDkdo#c6s7"
    "zb6T-^L28#Sg?8;W34r@aGyipndX<otdyqS=BlU*W;&w-RrAEO9Ci_R*SyE*NJ)pkDNi*<ToPu7nl<z&8CQchmC9E2)u$4$z"
    "av5!!7Y%09z>xC(siL!IbY@tx!D|{g@VDee#WpAs>pzl|`Zr>PEb%kn$beerX&;z=MynC7vS-_Ak9Csb-6yH|XNoq@_Jp?np"
    "2z>_KgX_v4W|_~gv_CEw@edU%o+9(Izus~DX+innSN+YGVc5AY{onGyrWsssSa1Wg5mTWvV`3XQz(dc+oBNPtp7VDn=gs>v4"
    "{5eT5k}4;O6<%?qi2gGepZSjXhA84_Bch+1<e&zl2ThjYb?!>qG=XS;%QDu5j8^>M+@a6=@U|7X-=sh;eu$PD2&dsE1V0Zf!"
    "g(pdjT}OSrnx^b2rb^ix+q5g#tEdL6Vao%1LF;NzMr1pW}uH?1}uq>2#5^eJO$K4AijT&x!{L{I*ALX<o%>ZE4;*X^}-K2om"
    "UplVEt<AC?5=LkoTuPj!()74*ZiB%})k4$U}U+~;Wt@HhAgn(y*6*YgdkaT1})&@Z=_g?h<C<d(vinhA;8Ml8?<;y6;CXGDc"
    "Gufy#EWo#4+TW--Jkk#hk{JaIZvWkNPN+!S2*~EFplapI=CnU2m`W5-be_(#{ad|=I$7C`+1B$ZC9j3h#c8$GaxTP<3y>ZvH"
    "Q1_KvJ7H|<D&$wSjeH6HbOS4L<CP`Mq1h-C6tKnkV?^Yf8Y|P%hC9E;0DZP0^zoUJDng<ic4`OQESm|V*2~gg|IwJiN6?sO0"
    "Skt{nWLu#`z?s!h5%q~Iy8MbafE-g*AkRn0VzK#zEFCl@Iu)uxE2@}x(S7~ZEiR48yK3<%2U~`(rH`#7Z){~0Z$5ZM{o&vEP"
    "Vju5%>ZvUe?giw+|?!Sz45F)e8#^!8|<Z*D8b%Vg8rTgg0$&<$FJ9;SqkqY-<pQIk_<-tT&>Ae+UEq#AQ1=prsUqRmS^y8qh"
    "Wym3g@`q5S-Qpuybl<>`l46|Jn#FoZ2_IzCBQpF2J?!TJgwh{<JpYMN>Kk;$SmWN#PV!y+{@md!J8>Dlk0U@9FRo6AX`ldWS"
    "Ua~YwHJalqMko4IOiH&<o?3_vO70*bQ$ElB$v?`nPEWY0EZZ)?}J;tG2VIrF<oMQEz0&x33cJ))BkAGN4Abflir{JHJhGMzB"
    "eU1BYq$BbOWhu2<1nhoDiV)6_#2r3~CIFz^QM+?!H~eaWkEu3aL{<ml0kQn6UBC~t2^sgVbA%Be{?GuPM}sojqG=VCdD=ygn"
    "RXF|rZ7b2X%`E4+C>;QxgnhN&5Gh(MVW+A<R@W@QK3Sbgi&A~!qy|Qm>Q!r2_v|kgs};Zz)6^O{&4SJehA1XGtl3UZq*U9#="
    "q@OTg}<FaRY;!w5_ITPbOxosaQAp$^ds?$i%DclQ^A*l@`VuC2VtJk@idYX3BszPT-D}HwC3AeOwhRrHyV2X$yY%RKI+fe#v"
    "p|D(TKg&ulu&x}f~c=A^`uD=zehGF3bcV-xGnl&M*twfT6X<otzh!(h$&i>s&C4|Xe%HCtSqXF^NPUuauv!TAei{-vx@p|wK"
    "ycH>z@QLo@v>>;cDj^>Adac~2f@a(0`I%|tDNQ~DpVz-v#M#BtkAJwSQP{wr4gt*Fc{|pyDDQ@S&*Ij2H*B!2Hdt5A%4_FPu"
    "y@J6w-d*4LKV3X_-g>gWL)g+6${ES$?OW5$aYzMFm|q^=?e62&jYA6!%?KJXMV=deMgv*q0m>HA{|!N6KjG2It!i(BCjWacw"
    "DC$ByUk4+J#}x}wBf(}g&%i@cCOFJy!>Ygo^;wGe##YZ2aJ#LAhHW?sl#m!#pZAH{Nf5AB+t8aSkfMteAq<kGmXYo0OuN^xb"
    "O~ri(eVy#F;}$9gZ~5&*uSEM*$V50G%BGL<=nT1kfzAm0HZkX&5rlyeeZCWAYjdG{S8N^0Fk#{ystc|86MA1$#qxhbrgec|D"
    "YM+E=qfxC&8v*SIYKukiD`_232hQLlP&9-h)cb>mJ@N5ZY(PUu8o6KK70?w#i6#Y*x$xUtfmMT^AmF9%nE<<Zu$WyiH=Y--}"
    "`q+=FDA&1UbQ_y4q2TguL+aY_vvbtCsvv{{FNDdbiB;l1J9}&1|b9L4fTq!V5Aqz?#oovYZcac+|CAbc>Y=S4!KE*dpV$ff0"
    "UJTMq{2QX2dV`j*W;d2+B=etQca~##YgR#_>u{75@#o8qET6J)UH{a3u^eft?#J)KDhbua&*}av=D!_nQ>1<;Z3Uhkc5|9yY"
    "wz^no6{sy>fa8*Ilscx?w12`P7{mTJ~<rcTY|0q?+4}hbiWmj)6TfBdk@RxUs$WS)7^;YNmg~|I}^{-OeOxhOYzGkMt$FQES"
    "{$p3Ow7r_%+3<@Ryy8#RX>yd-IpSUo~dZf1|C=>a?u1D$Q!`Br&V4N;Gv>rJX3QzQ$;-O7yC$k_+9L^ip|eNmhI3=~jLDic)"
    "`{TTiE({odJsS8%1;bETfE^NS+CsPJ5QzpL$w!oI5NyOK`T^Ib8&spOk7LYQ+b>5zny?|_SjG?(>$KrZ}O1_Qj-FDoblLZ=e"
    "1pfQj&Gz)kYO&MB86QC<;9_m_J!E)IPPD;(Jtf(=<H8qy%RW;^yU5$~QJ{QKVJDqU6@+A8p%G`PNiDkR~Bn+-VWziPSu0p;0"
    "q2o~*%l~LfJso~YC$PP72d9m?&DIQ&iy8ZhE$=;>zt^OEZ5(d$c@c>=CF*HiBI3N7h&r(*P$tn7(bSm&nl3|t=iT9y&I(HBA"
    ";Qwrq&}a2foS71!Jd~7eu1W^wj~56tRma6ATeTx*oqTHW~@l<xWH=2B~8k%NY=R0V#@;2m_@9uSrXKo1^P8xA+3=s<*fXSWH"
    "XnP`nlG)l|t(_vMaH*@4w}-Mt|dY?E`NlR=HSc68hvDJV~jDli{tT<Xy`|(DwOqXZ!yH9<YRH"
)

_MATERIAL_JAR_CACHE: Dict[Tuple[str, int, int], Tuple[frozenset[str], frozenset[str]]] = {}


@functools.lru_cache(maxsize=1)
def get_embedded_bukkit_materials() -> frozenset[str]:
    raw = zlib.decompress(base64.b85decode(_EMBEDDED_BUKKIT_MATERIALS_ZLIB_B85)).decode("ascii")
    return frozenset(line for line in raw.splitlines() if line)


def _parse_material_enum_fields(data: bytes) -> Tuple[frozenset[str], frozenset[str]]:
    """Extract (modern_materials, legacy_materials) from org/bukkit/Material.class bytecode."""
    if len(data) < 10 or data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Invalid Material.class bytecode (missing 0xCAFEBABE magic).")
    _minor, _major, cp_count = struct.unpack_from(">HHH", data, 4)
    offset = 10
    utf8_cp: Dict[int, str] = {}
    idx = 1
    while idx < cp_count:
        _require_bytes(data, offset, 1, f"Material.class cp tag[{idx}]")
        tag = data[offset]
        offset += 1
        if tag == 1:
            _require_bytes(data, offset, 2, f"Material.class utf8 len[{idx}]")
            (ln,) = struct.unpack_from(">H", data, offset)
            offset += 2
            _require_bytes(data, offset, ln, f"Material.class utf8 bytes[{idx}]")
            utf8_cp[idx] = data[offset : offset + ln].decode("utf-8", errors="replace")
            offset += ln
        elif tag in (3, 4):
            offset += 4
        elif tag in (5, 6):
            offset += 8
            idx += 1
        elif tag in (7, 8, 16, 19, 20):
            offset += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            offset += 4
        elif tag == 15:
            offset += 3
        else:
            raise ValueError(f"Unsupported constant pool tag {tag} in Material.class")
        idx += 1

    _require_bytes(data, offset, 8, "Material.class header")
    _acc, _this, _sup, iface_count = struct.unpack_from(">HHHH", data, offset)
    offset += 8 + iface_count * 2
    _require_bytes(data, offset, 2, "Material.class fields_count")
    (fields_count,) = struct.unpack_from(">H", data, offset)
    offset += 2

    modern: Set[str] = set()
    legacy: Set[str] = set()
    for _ in range(fields_count):
        _require_bytes(data, offset, 8, "Material.class field_info")
        f_acc, f_name_idx, f_desc_idx, attr_count = struct.unpack_from(">HHHH", data, offset)
        offset += 8
        fname = utf8_cp.get(f_name_idx, "")
        fdesc = utf8_cp.get(f_desc_idx, "")
        if (f_acc & ACC_ENUM) != 0 and fdesc == "Lorg/bukkit/Material;" and fname:
            if fname.startswith("LEGACY_"):
                legacy.add(fname)
            else:
                modern.add(fname)
        for _ in range(attr_count):
            _require_bytes(data, offset, 6, "Material.class field attr")
            _an, alen = struct.unpack_from(">HI", data, offset)
            offset += 6 + alen

    return frozenset(modern), frozenset(legacy)


def extract_bukkit_materials_from_jar(jar_path: Path) -> Tuple[frozenset[str], frozenset[str]]:
    """Return (modern_materials, legacy_materials) from a Paperclip server JAR or paper-api JAR."""
    if not jar_path.is_file():
        raise FileNotFoundError(f"Paper/API JAR not found: {jar_path}")
    st = jar_path.stat()
    cache_key = (str(jar_path.resolve()), st.st_mtime_ns, st.st_size)
    if cache_key in _MATERIAL_JAR_CACHE:
        return _MATERIAL_JAR_CACHE[cache_key]

    with zipfile.ZipFile(jar_path, "r") as zf:
        names = zf.namelist()
        if "org/bukkit/Material.class" in names:
            class_bytes = zf.read("org/bukkit/Material.class")
        else:
            api_entries = [
                n
                for n in names
                if n.endswith(".jar")
                and ("paper-api" in n or "spigot-api" in n or "bukkit" in n)
            ]
            if not api_entries:
                raise ValueError(
                    f"No org/bukkit/Material.class or nested paper-api JAR found in {jar_path}"
                )
            with zipfile.ZipFile(io.BytesIO(zf.read(api_entries[0])), "r") as inner:
                if "org/bukkit/Material.class" not in inner.namelist():
                    raise ValueError(
                        f"Nested API archive '{api_entries[0]}' does not contain org/bukkit/Material.class"
                    )
                class_bytes = inner.read("org/bukkit/Material.class")

    result = _parse_material_enum_fields(class_bytes)
    _MATERIAL_JAR_CACHE[cache_key] = result
    return result


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_strict_number(val: Any) -> bool:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return False
    return True


def _validate_material_value(
    raw_mat: Any,
    valid_materials: Optional[frozenset[str]] = None,
    allowed_namespaces: Optional[frozenset[str]] = None,
) -> Tuple[str, Optional[str]]:
    """Validate a menu or dialog material identifier against the canonical Bukkit Material registry."""
    if not isinstance(raw_mat, str):
        return "ERROR", f"Material must be a non-empty string (got {raw_mat!r})."
    mat = raw_mat.strip()
    if not mat:
        return "ERROR", "Material must be a non-empty string."
    if TEMPLATE_PLACEHOLDER_RE.search(mat):
        return "OK", None
    if mat.upper().startswith(CUSTOM_HEAD_PREFIXES):
        return "OK", None

    registry = valid_materials if valid_materials is not None else get_embedded_bukkit_materials()
    ns_allow = (
        allowed_namespaces
        if allowed_namespaces is not None
        else DEFAULT_ALLOWED_MATERIAL_NAMESPACES
    )

    if ":" in mat:
        if not VALID_NAMESPACED_MATERIAL_RE.match(mat):
            return "ERROR", f"Invalid namespaced material key {raw_mat!r}."
        ns, _, item_id = mat.partition(":")
        if ns == "minecraft":
            upper_id = item_id.upper()
            if upper_id.startswith("LEGACY_"):
                return (
                    "WARN",
                    f"Deprecated legacy Bukkit Material '{mat}'. Use modern 1.13+ Material names.",
                )
            if upper_id in registry:
                return "OK", None
            suggestions = difflib.get_close_matches(upper_id, registry, n=3, cutoff=0.72)
            hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
            return "ERROR", f"Unknown minecraft material '{mat}'.{hint}"
        if ns in ns_allow:
            return "OK", None
        return (
            "ERROR",
            f"Unrecognized custom material namespace '{ns}' in '{mat}'. "
            f"Use --allow-namespace {ns} if intentional.",
        )

    if not VALID_BUKKIT_MATERIAL_RE.match(mat):
        suggestions = difflib.get_close_matches(
            re.sub(r"[^A-Z0-9_]+", "_", mat.upper()), registry, n=3, cutoff=0.72
        )
        hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
        return (
            "ERROR",
            f"Invalid material syntax {raw_mat!r}. Expected uppercase Bukkit Material or namespaced key.{hint}",
        )

    if mat.startswith("LEGACY_"):
        return (
            "WARN",
            f"Deprecated legacy Bukkit Material '{mat}'. Use modern 1.13+ Material names.",
        )
    if mat in registry:
        return "OK", None

    suggestions = difflib.get_close_matches(mat, registry, n=3, cutoff=0.72)
    hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
    return "ERROR", f"Unknown Bukkit Material '{mat}'.{hint}"


def _is_valid_material_syntax(raw_mat: Any) -> bool:
    sev, _msg = _validate_material_value(raw_mat)
    return sev in ("OK", "WARN")


def _extract_yaml_inline_suppressions(raw_text: str) -> List[Tuple[Tuple[str, ...], str]]:
    """Parse '# omni-suppress: RULE_ID [reason=\"...\"]' comments in a YAML file."""
    out: List[Tuple[Tuple[str, ...], str]] = []
    for line in raw_text.splitlines():
        m = YAML_INLINE_SUPPRESS_RE.search(line)
        if not m:
            continue
        raw_rules = m.group(1)
        rules = tuple(
            tok.strip()
            for tok in re.split(r"[\s,]+", raw_rules)
            if tok.strip()
        )
        reason = (m.group(2) or m.group(3) or "").strip() or "Suppressed via inline # omni-suppress comment."
        if rules:
            out.append((rules, reason))
    return out


def _apply_yaml_inline_suppressions(
    findings: List[Dict[str, Any]],
    inline_rules: Sequence[Tuple[Tuple[str, ...], str]],
) -> None:
    if not inline_rules:
        return
    for f in findings:
        rid = str(f.get("rule_id") or "")
        for patterns, reason in inline_rules:
            if any(fnmatch.fnmatchcase(rid.lower(), pat.lower()) for pat in patterns):
                f["suppressed"] = True
                f.setdefault("suppressions", []).append(
                    {
                        "kind": "inSource",
                        "status": "accepted",
                        "justification": reason,
                    }
                )
                break


def _expand_slot_spec(raw_slots: Any) -> Tuple[List[int], List[str]]:
    slots: List[int] = []
    errors: List[str] = []
    if isinstance(raw_slots, int) and not isinstance(raw_slots, bool):
        return [raw_slots], []
    if isinstance(raw_slots, str):
        raw_list: List[Any] = [part.strip() for part in raw_slots.split(",") if part.strip()]
    elif isinstance(raw_slots, list):
        raw_list = raw_slots
    else:
        return [], [f"Unsupported slot specification type: {type(raw_slots).__name__}"]

    for entry in raw_list:
        if isinstance(entry, int) and not isinstance(entry, bool):
            slots.append(entry)
        elif isinstance(entry, str):
            s = entry.strip()
            if "-" in s and not s.startswith("-"):
                parts = s.split("-", 1)
                if parts[0].strip().isdigit() and parts[1].strip().isdigit():
                    lo, hi = int(parts[0].strip()), int(parts[1].strip())
                    if lo > hi:
                        errors.append(f"Inverted slot range '{s}'.")
                    else:
                        slots.extend(range(lo, hi + 1))
                else:
                    errors.append(f"Invalid slot range '{s}'.")
            else:
                try:
                    slots.append(int(s))
                except ValueError:
                    errors.append(f"Non-integer slot value '{s}'.")
        else:
            errors.append(f"Invalid slot entry '{entry!r}'.")
    return slots, errors


def _validate_menu_yaml(
    virtual_path: str,
    raw_text: str,
    valid_materials: Optional[frozenset[str]] = None,
    allowed_namespaces: Optional[frozenset[str]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    findings: List[Dict[str, Any]] = []

    def _add(rule_id: str, severity: str, message: str, evidence: str = "") -> None:
        findings.append(
            {
                "rule_id": rule_id,
                "severity": severity,
                "file": virtual_path,
                "kind": "menu",
                "message": message,
                "evidence": evidence,
            }
        )

    if yaml is None:
        _add("UI-YAML-001", "ERROR", "PyYAML is not installed; cannot parse menu YAML.")
        return {"file": virtual_path, "kind": "menu", "valid": False}, findings

    try:
        doc = yaml.safe_load(raw_text)
    except Exception as exc:
        _add("UI-YAML-001", "ERROR", f"Invalid YAML syntax: {exc}")
        return {"file": virtual_path, "kind": "menu", "valid": False}, findings

    if not isinstance(doc, dict):
        _add("UI-YAML-001", "ERROR", "Menu YAML root must be a mapping.")
        return {"file": virtual_path, "kind": "menu", "valid": False}, findings

    title = doc.get("title")
    if not isinstance(title, str) or not title.strip():
        _add("UI-MENU-TITLE", "ERROR", "Menu YAML is missing a non-empty 'title' field.")

    # Derive and validate chest size from explicit size, rows, and/or pattern
    explicit_size: Optional[int] = None
    if "size" in doc:
        raw_sz = doc["size"]
        if isinstance(raw_sz, int) and not isinstance(raw_sz, bool) and raw_sz in VALID_CHEST_SIZES:
            explicit_size = raw_sz
        else:
            _add(
                "UI-MENU-SIZE",
                "ERROR",
                f"Invalid chest menu size '{raw_sz}'. Expected one of {sorted(VALID_CHEST_SIZES)}.",
                evidence=str(raw_sz),
            )

    rows_size: Optional[int] = None
    if "rows" in doc:
        raw_rows = doc["rows"]
        if isinstance(raw_rows, int) and not isinstance(raw_rows, bool) and 1 <= raw_rows <= 6:
            rows_size = raw_rows * 9
        else:
            _add(
                "UI-MENU-SIZE",
                "ERROR",
                f"Invalid chest menu rows '{raw_rows}'. Expected integer 1..6.",
                evidence=str(raw_rows),
            )

    pattern_size: Optional[int] = None
    pattern_rows: List[str] = []
    if "pattern" in doc:
        pat = doc["pattern"]
        if not isinstance(pat, list) or not (1 <= len(pat) <= 6):
            _add(
                "UI-MENU-PATTERN",
                "ERROR",
                f"Menu 'pattern' must be a list of 1..6 rows (got {type(pat).__name__}, len={len(pat) if isinstance(pat, list) else 0}).",
            )
        else:
            all_rows_ok = True
            for r_idx, row in enumerate(pat):
                if not isinstance(row, str) or len(row) != 9:
                    all_rows_ok = False
                    _add(
                        "UI-MENU-PATTERN",
                        "ERROR",
                        f"Pattern row {r_idx} must be a 9-character string (got len={len(row) if isinstance(row, str) else 'N/A'}).",
                        evidence=repr(row),
                    )
                else:
                    pattern_rows.append(row)
            if all_rows_ok:
                pattern_size = len(pat) * 9

    derived_sizes = [s for s in (explicit_size, rows_size, pattern_size) if s is not None]
    if not derived_sizes:
        _add("UI-MENU-SIZE", "ERROR", "Menu YAML must specify valid 'size', 'rows', or 'pattern'.")
        effective_size = 54
    else:
        if len(set(derived_sizes)) > 1:
            _add(
                "UI-MENU-SIZE-MISMATCH",
                "ERROR",
                f"Conflicting menu size declarations: size={explicit_size}, rows_size={rows_size}, pattern_size={pattern_size}.",
            )
        effective_size = derived_sizes[0]

    # Collect items mapping and check explicit slots + pattern symbols
    items_raw = doc.get("items") or doc.get("buttons") or doc.get("icons") or {}
    if not isinstance(items_raw, dict):
        _add("UI-MENU-ITEMS", "ERROR", "Menu 'items' must be a mapping.")
        items_raw = {}

    content_char = str(doc.get("content-char", doc.get("content_char", ".")))
    if pattern_rows:
        used_symbols: Set[str] = set()
        for row in pattern_rows:
            for ch in row:
                if ch != " " and ch != content_char:
                    used_symbols.add(ch)
        defined_keys = {str(k) for k in items_raw.keys()}
        for sym in sorted(used_symbols):
            if sym not in defined_keys:
                _add(
                    "UI-MENU-PATTERN-UNDEF",
                    "ERROR",
                    f"Pattern symbol '{sym}' is not defined in 'items'.",
                    evidence=sym,
                )

    claimed_slots: Dict[int, str] = {}
    explicit_slot_count = 0
    for item_key, item_cfg in items_raw.items():
        if not isinstance(item_cfg, dict):
            continue
        if "material" in item_cfg:
            raw_mat = item_cfg["material"]
            mat_sev, mat_msg = _validate_material_value(
                raw_mat,
                valid_materials=valid_materials,
                allowed_namespaces=allowed_namespaces,
            )
            if mat_sev != "OK":
                _add(
                    "UI-MENU-MATERIAL",
                    mat_sev,
                    f"Item '{item_key}': {mat_msg}",
                    evidence=str(raw_mat),
                )
        item_slots: List[int] = []
        if "slot" in item_cfg:
            parsed, errs = _expand_slot_spec(item_cfg["slot"])
            for err in errs:
                _add("UI-MENU-SLOT-BOUNDS", "ERROR", f"Item '{item_key}': {err}", evidence=str(item_cfg["slot"]))
            item_slots.extend(parsed)
        if "slots" in item_cfg:
            parsed, errs = _expand_slot_spec(item_cfg["slots"])
            for err in errs:
                _add("UI-MENU-SLOT-BOUNDS", "ERROR", f"Item '{item_key}': {err}", evidence=str(item_cfg["slots"]))
            item_slots.extend(parsed)

        for sl in item_slots:
            explicit_slot_count += 1
            if sl < 0 or sl >= effective_size:
                _add(
                    "UI-MENU-SLOT-BOUNDS",
                    "ERROR",
                    f"Item '{item_key}' references out-of-bounds slot {sl} for menu size {effective_size} (valid 0..{effective_size - 1}).",
                    evidence=f"{item_key}:slot={sl}",
                )
            elif sl in claimed_slots and claimed_slots[sl] != str(item_key):
                _add(
                    "UI-MENU-SLOT-CONFLICT",
                    "ERROR",
                    f"Duplicate conflicting slot {sl}: claimed by both '{claimed_slots[sl]}' and '{item_key}'.",
                    evidence=f"slot={sl}",
                )
            else:
                claimed_slots[sl] = str(item_key)

    # Zero hardcoded Vietnamese diacritics or legacy brand traces via omni_lint
    if omni_lint is not None:
        for viol in omni_lint.lint_text(raw_text, virtual_path):
            _add(
                f"UI-LINT-{viol.rule_id}",
                "ERROR",
                f"Line {viol.line}: {viol.message}",
                evidence=viol.snippet[:100],
            )

    _apply_yaml_inline_suppressions(findings, _extract_yaml_inline_suppressions(raw_text))

    err_count = sum(
        1 for f in findings if f["severity"] == "ERROR" and not f.get("suppressed")
    )
    warn_count = sum(
        1 for f in findings if f["severity"] == "WARN" and not f.get("suppressed")
    )
    summary = {
        "file": virtual_path,
        "kind": "menu",
        "id": str(doc.get("id") or Path(virtual_path).stem),
        "size": effective_size,
        "layout": "pattern" if pattern_rows else "slot",
        "item_count": len(items_raw),
        "explicit_slot_count": explicit_slot_count,
        "error_count": err_count,
        "warn_count": warn_count,
        "suppressed_count": sum(1 for f in findings if f.get("suppressed")),
        "valid": err_count == 0,
    }
    return summary, findings


def _validate_dialog_yaml(
    virtual_path: str,
    raw_text: str,
    valid_materials: Optional[frozenset[str]] = None,
    allowed_namespaces: Optional[frozenset[str]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    findings: List[Dict[str, Any]] = []

    def _add(rule_id: str, severity: str, message: str, evidence: str = "") -> None:
        findings.append(
            {
                "rule_id": rule_id,
                "severity": severity,
                "file": virtual_path,
                "kind": "dialog",
                "message": message,
                "evidence": evidence,
            }
        )

    if yaml is None:
        _add("UI-YAML-001", "ERROR", "PyYAML is not installed; cannot parse dialog YAML.")
        return {"file": virtual_path, "kind": "dialog", "valid": False}, findings

    try:
        doc = yaml.safe_load(raw_text)
    except Exception as exc:
        _add("UI-YAML-001", "ERROR", f"Invalid YAML syntax: {exc}")
        return {"file": virtual_path, "kind": "dialog", "valid": False}, findings

    if not isinstance(doc, dict):
        _add("UI-YAML-001", "ERROR", "Dialog YAML root must be a mapping.")
        return {"file": virtual_path, "kind": "dialog", "valid": False}, findings

    title = doc.get("title")
    if not isinstance(title, str) or not title.strip():
        _add("UI-DIALOG-TITLE", "ERROR", "Dialog YAML is missing a non-empty 'title' field.")

    dialog_type_norm = "implicit_form"
    if "type" in doc:
        raw_type = str(doc["type"]).strip().lower()
        if raw_type.startswith("minecraft:"):
            raw_type = raw_type[len("minecraft:") :]
        dialog_type_norm = raw_type
        if raw_type not in VALID_DIALOG_TYPES:
            _add(
                "UI-DIALOG-TYPE",
                "ERROR",
                f"Invalid Mojang Dialog type '{doc['type']}'. Expected one of {sorted(VALID_DIALOG_TYPES)}.",
                evidence=str(doc["type"]),
            )
        else:
            # Validate required type-specific Mojang 1.21.6+ Dialog keys.
            if raw_type == "confirmation":
                for req_btn in ("yes", "no"):
                    btn_val = doc.get(req_btn)
                    if not (
                        (isinstance(btn_val, dict) and len(btn_val) > 0)
                        or (isinstance(btn_val, str) and btn_val.strip())
                    ):
                        _add(
                            "UI-DIALOG-SCHEMA",
                            "ERROR",
                            f"Mojang 'confirmation' dialog is missing required '{req_btn}' action definition.",
                            evidence=req_btn,
                        )
            elif raw_type == "multi_action":
                acts = doc.get("actions")
                if not isinstance(acts, list) or len(acts) == 0:
                    _add(
                        "UI-DIALOG-SCHEMA",
                        "ERROR",
                        "Mojang 'multi_action' dialog requires a non-empty 'actions' list.",
                        evidence="actions",
                    )
            elif raw_type == "dialog_list":
                dlgs = doc.get("dialogs")
                if not (
                    (isinstance(dlgs, list) and len(dlgs) > 0)
                    or (isinstance(dlgs, str) and dlgs.strip())
                ):
                    _add(
                        "UI-DIALOG-SCHEMA",
                        "ERROR",
                        "Mojang 'dialog_list' dialog requires a non-empty 'dialogs' list or tag reference.",
                        evidence="dialogs",
                    )

    for top_key in doc.keys():
        if str(top_key) not in ALLOWED_DIALOG_TOP_KEYS:
            _add(
                "UI-DIALOG-KEY",
                "WARN",
                f"Unrecognized top-level dialog YAML key '{top_key}'.",
                evidence=str(top_key),
            )

    for esc_key in ("can-close-with-escape", "can_close_with_escape", "pause"):
        if esc_key in doc and not isinstance(doc[esc_key], bool):
            _add("UI-DIALOG-ATTR", "ERROR", f"'{esc_key}' must be a boolean.")

    if "rate-limit-ms" in doc:
        rl = doc["rate-limit-ms"]
        if not _is_strict_int(rl) or rl < 0:
            _add("UI-DIALOG-ATTR", "ERROR", f"'rate-limit-ms' must be a non-negative integer (got {rl!r}).")

    if "timeout-seconds" in doc:
        ts = doc["timeout-seconds"]
        if not _is_strict_int(ts) or ts <= 0:
            _add("UI-DIALOG-ATTR", "ERROR", f"'timeout-seconds' must be a positive integer (got {ts!r}).")

    for pos_int_key in ("columns", "button_width"):
        if pos_int_key in doc:
            pv = doc[pos_int_key]
            if not _is_strict_int(pv) or pv <= 0:
                _add("UI-DIALOG-ATTR", "ERROR", f"'{pos_int_key}' must be a positive integer (got {pv!r}).")

    fallback_menu_ref: Optional[str] = None
    if "fallback-menu" in doc and doc["fallback-menu"] is not None:
        raw_fb = doc["fallback-menu"]
        if not isinstance(raw_fb, str) or not raw_fb.strip():
            _add("UI-DIALOG-FALLBACK", "ERROR", f"'fallback-menu' must be a non-empty string (got {raw_fb!r}).")
        else:
            fallback_menu_ref = raw_fb.strip()

    inputs_raw = doc.get("inputs")
    input_count = 0
    if inputs_raw is not None:
        if not isinstance(inputs_raw, list):
            _add("UI-DIALOG-INPUTS", "ERROR", "Dialog 'inputs' must be a list of input definitions.")
        else:
            seen_keys: Set[str] = set()
            for i_idx, inp in enumerate(inputs_raw):
                if not isinstance(inp, dict):
                    _add("UI-DIALOG-INPUTS", "ERROR", f"Dialog input[{i_idx}] must be a mapping.")
                    continue
                input_count += 1
                ikey = inp.get("key")
                if not isinstance(ikey, str) or not ikey.strip():
                    _add("UI-DIALOG-INPUT-KEY", "ERROR", f"Dialog input[{i_idx}] missing non-empty 'key'.")
                elif ikey in seen_keys:
                    _add(
                        "UI-DIALOG-INPUT-KEY",
                        "ERROR",
                        f"Duplicate dialog input key '{ikey}'.",
                        evidence=ikey,
                    )
                else:
                    seen_keys.add(ikey)

                raw_itype = str(inp.get("type", "")).strip().lower()
                if raw_itype.startswith("minecraft:"):
                    raw_itype = raw_itype[len("minecraft:") :]
                if raw_itype not in VALID_DIALOG_INPUT_TYPES:
                    _add(
                        "UI-DIALOG-INPUT-TYPE",
                        "ERROR",
                        f"Dialog input '{ikey}' has invalid type '{inp.get('type')}'. Expected one of {sorted(VALID_DIALOG_INPUT_TYPES)}.",
                        evidence=str(inp.get("type")),
                    )
                    continue

                if raw_itype == "number_range":
                    lo = inp.get("min", inp.get("start"))
                    hi = inp.get("max", inp.get("end"))
                    step = inp.get("step")
                    lo_ok = _is_strict_number(lo)
                    hi_ok = _is_strict_number(hi)
                    if not lo_ok or not hi_ok or lo >= hi:
                        _add(
                            "UI-DIALOG-INPUT-BOUNDS",
                            "ERROR",
                            f"NUMBER_RANGE input '{ikey}' requires numeric min < max (got min={lo!r}, max={hi!r}).",
                            evidence=str(ikey),
                        )
                    if step is not None and (not _is_strict_number(step) or step <= 0):
                        _add(
                            "UI-DIALOG-INPUT-BOUNDS",
                            "ERROR",
                            f"NUMBER_RANGE input '{ikey}' step must be numeric > 0 (got {step!r}).",
                            evidence=str(ikey),
                        )
                    default_v = inp.get("default", inp.get("initial"))
                    if default_v is not None:
                        if not _is_strict_number(default_v):
                            _add(
                                "UI-DIALOG-INPUT-BOUNDS",
                                "ERROR",
                                f"NUMBER_RANGE input '{ikey}' default must be numeric (got {default_v!r}).",
                                evidence=str(ikey),
                            )
                        elif lo_ok and hi_ok and not (lo <= default_v <= hi):
                            _add(
                                "UI-DIALOG-INPUT-BOUNDS",
                                "ERROR",
                                f"NUMBER_RANGE input '{ikey}' default {default_v} outside [{lo}, {hi}].",
                                evidence=str(ikey),
                            )
                elif raw_itype == "boolean":
                    default_b = inp.get("default", inp.get("initial"))
                    if default_b is not None and not isinstance(default_b, bool):
                        _add(
                            "UI-DIALOG-INPUT-BOUNDS",
                            "ERROR",
                            f"BOOLEAN input '{ikey}' default must be a boolean (got {default_b!r}).",
                            evidence=str(ikey),
                        )
                elif raw_itype == "text":
                    has_min = "min-length" in inp or "min_length" in inp
                    has_max = "max-length" in inp or "max_length" in inp
                    min_l = inp.get("min-length", inp.get("min_length", 0))
                    max_l = inp.get("max-length", inp.get("max_length"))
                    min_ok = _is_strict_int(min_l) and min_l >= 0
                    if has_min and not min_ok:
                        _add(
                            "UI-DIALOG-INPUT-BOUNDS",
                            "ERROR",
                            f"TEXT input '{ikey}' min-length must be a non-negative integer (got {min_l!r}).",
                            evidence=str(ikey),
                        )
                    max_ok = True
                    if has_max and max_l is not None:
                        max_ok = _is_strict_int(max_l) and max_l > 0
                        if not max_ok:
                            _add(
                                "UI-DIALOG-INPUT-BOUNDS",
                                "ERROR",
                                f"TEXT input '{ikey}' max-length must be a positive integer (got {max_l!r}).",
                                evidence=str(ikey),
                            )
                    if min_ok and max_ok and max_l is not None and max_l < min_l:
                        _add(
                            "UI-DIALOG-INPUT-BOUNDS",
                            "ERROR",
                            f"TEXT input '{ikey}' max-length ({max_l}) < min-length ({min_l}).",
                            evidence=str(ikey),
                        )
                    if isinstance(inp.get("regex"), str):
                        try:
                            re.compile(inp["regex"])
                        except re.error as exc:
                            _add(
                                "UI-DIALOG-INPUT-BOUNDS",
                                "ERROR",
                                f"TEXT input '{ikey}' has invalid regex '{inp['regex']}': {exc}",
                                evidence=str(ikey),
                            )
                elif raw_itype == "single_option":
                    opts = inp.get("options")
                    if not isinstance(opts, list) or len(opts) == 0:
                        _add(
                            "UI-DIALOG-INPUT-OPTIONS",
                            "ERROR",
                            f"SINGLE_OPTION input '{ikey}' must declare a non-empty 'options' list.",
                            evidence=str(ikey),
                        )
                    else:
                        opt_ids: Set[str] = set()
                        for opt in opts:
                            if isinstance(opt, str) and opt.strip():
                                oid = opt.strip()
                            elif isinstance(opt, dict) and ("id" in opt or "value" in opt):
                                oid = str(opt.get("id", opt.get("value")))
                            else:
                                continue
                            if oid in opt_ids:
                                _add(
                                    "UI-DIALOG-INPUT-OPTIONS",
                                    "ERROR",
                                    f"SINGLE_OPTION input '{ikey}' has duplicate option id '{oid}'.",
                                    evidence=oid,
                                )
                            opt_ids.add(oid)
                        default_opt = inp.get("default", inp.get("initial"))
                        if default_opt is not None and opt_ids and str(default_opt) not in opt_ids:
                            _add(
                                "UI-DIALOG-INPUT-OPTIONS",
                                "ERROR",
                                f"SINGLE_OPTION input '{ikey}' default '{default_opt}' is not in declared option ids {sorted(opt_ids)}.",
                                evidence=str(default_opt),
                            )

    # Validate materials on Dialog body item entries (body[].material and body[].item.id).
    body_raw = doc.get("body")
    body_entries = body_raw if isinstance(body_raw, list) else ([body_raw] if isinstance(body_raw, dict) else [])
    for b_idx, b_entry in enumerate(body_entries):
        if not isinstance(b_entry, dict):
            continue
        mat_candidates: List[Tuple[str, Any]] = []
        if "material" in b_entry and b_entry["material"] is not None:
            mat_candidates.append((f"body[{b_idx}].material", b_entry["material"]))
        item_obj = b_entry.get("item")
        if isinstance(item_obj, dict) and "id" in item_obj and item_obj["id"] is not None:
            mat_candidates.append((f"body[{b_idx}].item.id", item_obj["id"]))
        for field_label, raw_mat in mat_candidates:
            mat_sev, mat_msg = _validate_material_value(
                raw_mat,
                valid_materials=valid_materials,
                allowed_namespaces=allowed_namespaces,
            )
            if mat_sev != "OK":
                _add(
                    "UI-MENU-MATERIAL",
                    mat_sev,
                    f"Dialog {field_label}: {mat_msg}",
                    evidence=str(raw_mat),
                )

    if omni_lint is not None:
        for viol in omni_lint.lint_text(raw_text, virtual_path):
            _add(
                f"UI-LINT-{viol.rule_id}",
                "ERROR",
                f"Line {viol.line}: {viol.message}",
                evidence=viol.snippet[:100],
            )

    _apply_yaml_inline_suppressions(findings, _extract_yaml_inline_suppressions(raw_text))

    err_count = sum(
        1 for f in findings if f["severity"] == "ERROR" and not f.get("suppressed")
    )
    warn_count = sum(
        1 for f in findings if f["severity"] == "WARN" and not f.get("suppressed")
    )
    summary = {
        "file": virtual_path,
        "kind": "dialog",
        "id": str(doc.get("id") or Path(virtual_path).stem),
        "dialog_type": dialog_type_norm,
        "input_count": input_count,
        "fallback_menu": fallback_menu_ref,
        "error_count": err_count,
        "warn_count": warn_count,
        "suppressed_count": sum(1 for f in findings if f.get("suppressed")),
        "valid": err_count == 0,
    }
    return summary, findings


def _classify_ui_path(rel_path: str) -> Optional[str]:
    norm = rel_path.replace("\\", "/").lower()
    if not norm.endswith((".yml", ".yaml")):
        return None
    parts = [p for p in norm.split("/") if p]
    if "menus" in parts[:-1]:
        return "menu"
    if "dialogs" in parts[:-1]:
        return "dialog"
    return None


def audit_ui_target(
    target_path: Path,
    paper_jar: Optional[Path] = None,
    allow_namespaces: Optional[Sequence[str]] = None,
    waivers: Optional[Sequence[WaiverRule]] = None,
    as_of_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Audit all menus/*.yml and dialogs/*.yml inside a directory or .zip setup archive."""
    if not target_path.exists():
        raise FileNotFoundError(f"Target path does not exist: {target_path}")

    if paper_jar is not None:
        valid_materials, _legacy_mats = extract_bukkit_materials_from_jar(paper_jar)
    else:
        valid_materials = get_embedded_bukkit_materials()

    extra_ns: Set[str] = set()
    for raw_ns in allow_namespaces or ():
        for part in str(raw_ns).split(","):
            tok = part.strip().lower()
            if tok:
                extra_ns.add(tok)
    allowed_ns = DEFAULT_ALLOWED_MATERIAL_NAMESPACES | extra_ns

    entries: List[Tuple[str, str, str]] = []  # (kind, virtual_path, raw_text)
    if target_path.is_file() and target_path.suffix.lower() == ".zip":
        source_type = "zip"
        with zipfile.ZipFile(target_path, "r") as zf:
            for name in sorted(zf.namelist()):
                if name.endswith("/"):
                    continue
                kind = _classify_ui_path(name)
                if kind is None:
                    continue
                raw = zf.read(name).decode("utf-8", errors="replace")
                entries.append((kind, name, raw))
    elif target_path.is_dir():
        source_type = "dir"
        for fpath in sorted(target_path.rglob("*")):
            if not fpath.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in fpath.parts):
                continue
            rel = str(fpath.relative_to(target_path)).replace("\\", "/")
            kind = _classify_ui_path(rel)
            if kind is None:
                continue
            raw = fpath.read_text(encoding="utf-8", errors="replace")
            entries.append((kind, rel, raw))
    else:
        raise ValueError(f"Expected a directory or .zip archive, got: {target_path}")

    file_summaries: List[Dict[str, Any]] = []
    all_findings: List[Dict[str, Any]] = []
    menus_audited = 0
    dialogs_audited = 0

    def _ui_scope_prefix(vpath: str, marker: str) -> str:
        norm = vpath.replace("\\", "/")
        parts = norm.split("/")
        for idx, part in enumerate(parts[:-1]):
            if part.lower() == marker:
                return "/".join(parts[:idx])
        return ""

    menu_refs_by_scope: Dict[str, Set[str]] = {}
    all_menu_refs: Set[str] = set()
    for kind, vpath, raw in entries:
        if kind == "menu":
            menus_audited += 1
            summ, fnds = _validate_menu_yaml(
                vpath,
                raw,
                valid_materials=valid_materials,
                allowed_namespaces=allowed_ns,
            )
            scope = _ui_scope_prefix(vpath, "menus")
            p = Path(vpath)
            ids = {str(summ.get("id") or ""), p.stem, p.name}
            ids.discard("")
            menu_refs_by_scope.setdefault(scope, set()).update(ids)
            all_menu_refs.update(ids)
        else:
            dialogs_audited += 1
            summ, fnds = _validate_dialog_yaml(
                vpath,
                raw,
                valid_materials=valid_materials,
                allowed_namespaces=allowed_ns,
            )
        file_summaries.append(summ)
        all_findings.extend(fnds)

    # Cross-reference dialog fallback-menu declarations against discovered menus.
    for summ in file_summaries:
        if summ.get("kind") != "dialog":
            continue
        fb = summ.get("fallback_menu")
        if not fb:
            continue
        vpath = str(summ["file"])
        scope = _ui_scope_prefix(vpath, "dialogs")
        scoped_menus = menu_refs_by_scope.get(scope, set())
        fb_norm = fb[:-4] if fb.lower().endswith(".yml") else (fb[:-5] if fb.lower().endswith(".yaml") else fb)
        exists = (
            fb in scoped_menus
            or fb_norm in scoped_menus
            or (not scope and (fb in all_menu_refs or fb_norm in all_menu_refs))
        )
        if not exists:
            finding = {
                "rule_id": "UI-DIALOG-FALLBACK",
                "severity": "ERROR",
                "file": vpath,
                "kind": "dialog",
                "message": f"Dialog references fallback-menu '{fb}' which does not match any menu YAML in scope.",
                "evidence": fb,
            }
            all_findings.append(finding)
            summ["error_count"] = int(summ.get("error_count", 0)) + 1
            summ["valid"] = False

    raw_error_count = sum(1 for f in all_findings if f["severity"] == "ERROR")
    raw_warn_count = sum(1 for f in all_findings if f["severity"] == "WARN")
    error_count = sum(
        1 for f in all_findings if f["severity"] == "ERROR" and not f.get("suppressed")
    )
    warn_count = sum(
        1 for f in all_findings if f["severity"] == "WARN" and not f.get("suppressed")
    )
    suppressed_count = sum(1 for f in all_findings if f.get("suppressed"))
    by_rule = Counter(f["rule_id"] for f in all_findings if not f.get("suppressed"))

    report: Dict[str, Any] = {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": str(target_path),
        "source_type": source_type,
        "summary": {
            "menus_audited": menus_audited,
            "dialogs_audited": dialogs_audited,
            "total_files_audited": len(entries),
            "valid_files": sum(1 for s in file_summaries if s.get("valid")),
            "error_count": error_count,
            "warn_count": warn_count,
            "raw_error_count": raw_error_count,
            "raw_warn_count": raw_warn_count,
            "suppressed_count": suppressed_count,
            "expired_waivers": [],
            "unused_waivers": [],
            "passed": error_count == 0,
            "findings_by_rule": dict(sorted(by_rule.items())),
        },
        "files": file_summaries,
        "findings": all_findings,
    }
    if waivers:
        apply_waivers_to_ui_report(report, waivers, as_of_date=as_of_date)
    return report


# ---------------------------------------------------------------------------
# CI Audit Regression Differ (diff-audit)
# ---------------------------------------------------------------------------


def _detect_audit_report_kind(report: Any, label: str) -> str:
    if not isinstance(report, dict):
        raise ValueError(
            f"Invalid {label} audit report: expected a JSON object, got {type(report).__name__}."
        )
    has_jars = isinstance(report.get("jars"), list)
    has_files = isinstance(report.get("files"), list)
    has_findings = isinstance(report.get("findings"), list)
    summary = report.get("summary")
    is_summary_dict = isinstance(summary, dict)

    if has_jars and (
        (is_summary_dict and "jars_audited" in summary)
        or report.get("tool") == TOOL_NAME
        or all(isinstance(j, dict) and "findings" in j for j in report["jars"])
    ):
        if not has_jars or not all(isinstance(j, dict) for j in report["jars"]):
            raise ValueError(f"Invalid {label} audit-jar report: 'jars' must be a list of objects.")
        return "audit-jar"

    if has_findings and (
        (is_summary_dict and ("menus_audited" in summary or "dialogs_audited" in summary))
        or (has_files and report.get("tool") == TOOL_NAME)
    ):
        return "audit-ui"

    raise ValueError(
        f"Unrecognized {label} audit report schema: expected omni-devtest 'audit-jar' or 'audit-ui' JSON."
    )


def _extract_audit_findings(
    report: Dict[str, Any],
    kind: str,
) -> List[Tuple[Dict[str, Any], str]]:
    """Return list of (finding_dict, normalized_artifact_key)."""
    out: List[Tuple[Dict[str, Any], str]] = []
    if kind == "audit-jar":
        for jar in report.get("jars", []):
            if not isinstance(jar, dict) or not isinstance(jar.get("findings"), list):
                continue
            jar_plugin_name = jar.get("plugin_name")
            jar_name_fallback = str(jar.get("jar_name") or "")
            for f in jar["findings"]:
                if isinstance(f, dict) and not f.get("suppressed"):
                    raw_name = str(f.get("jar_name") or jar_name_fallback)
                    norm_key = _normalize_jar_name(raw_name, jar_plugin_name)
                    out.append((f, norm_key))
        return out

    for f in report.get("findings", []):
        if isinstance(f, dict) and not f.get("suppressed"):
            raw_file = str(f.get("file") or f.get("jar_name") or "unknown")
            out.append((f, raw_file))
    return out


def _finding_fingerprint(finding: Dict[str, Any], normalized_artifact: Optional[str] = None) -> Tuple[str, ...]:
    artifact = normalized_artifact if normalized_artifact is not None else _normalize_jar_name(
        str(finding.get("jar_name") or finding.get("file") or "")
    )
    loc, _line = _split_location_and_line(str(finding.get("location") or ""), None)
    return (
        artifact,
        str(finding.get("rule_id") or ""),
        str(finding.get("severity") or ""),
        loc,
        str(finding.get("class_name") or ""),
        str(finding.get("method_name") or ""),
        str(finding.get("evidence") or ""),
    )


def diff_audit_reports(baseline_path: Path, current_path: Path) -> Dict[str, Any]:
    """Compare two schema-compatible audit JSON reports and classify introduced vs fixed findings."""
    if not baseline_path.is_file():
        raise FileNotFoundError(f"Baseline audit JSON not found: {baseline_path}")
    if not current_path.is_file():
        raise FileNotFoundError(f"Current audit JSON not found: {current_path}")

    base_doc = json.loads(baseline_path.read_text(encoding="utf-8"))
    curr_doc = json.loads(current_path.read_text(encoding="utf-8"))

    base_kind = _detect_audit_report_kind(base_doc, "baseline")
    curr_kind = _detect_audit_report_kind(curr_doc, "current")
    if base_kind != curr_kind:
        raise ValueError(
            f"Incompatible audit report schemas: baseline is '{base_kind}', current is '{curr_kind}'."
        )

    base_pairs = _extract_audit_findings(base_doc, base_kind)
    curr_pairs = _extract_audit_findings(curr_doc, curr_kind)

    base_counts: Counter[Tuple[str, ...]] = Counter()
    base_examples: Dict[Tuple[str, ...], List[Tuple[Dict[str, Any], str]]] = {}
    for f, norm_art in base_pairs:
        fp = _finding_fingerprint(f, norm_art)
        base_counts[fp] += 1
        base_examples.setdefault(fp, []).append((f, norm_art))

    curr_counts: Counter[Tuple[str, ...]] = Counter()
    curr_examples: Dict[Tuple[str, ...], List[Tuple[Dict[str, Any], str]]] = {}
    for f, norm_art in curr_pairs:
        fp = _finding_fingerprint(f, norm_art)
        curr_counts[fp] += 1
        curr_examples.setdefault(fp, []).append((f, norm_art))

    introduced_pairs: List[Tuple[Dict[str, Any], str]] = []
    fixed_pairs: List[Tuple[Dict[str, Any], str]] = []
    unchanged_count = 0

    for fp in sorted(set(base_counts.keys()) | set(curr_counts.keys())):
        b_n = base_counts.get(fp, 0)
        c_n = curr_counts.get(fp, 0)
        unchanged_count += min(b_n, c_n)
        if c_n > b_n:
            introduced_pairs.extend(curr_examples[fp][: c_n - b_n])
        elif b_n > c_n:
            fixed_pairs.extend(base_examples[fp][: b_n - c_n])

    introduced = [f for f, _ in introduced_pairs]
    fixed = [f for f, _ in fixed_pairs]

    base_by_rule = Counter(str(f.get("rule_id", "")) for f, _ in base_pairs)
    curr_by_rule = Counter(str(f.get("rule_id", "")) for f, _ in curr_pairs)
    rule_deltas: Dict[str, Dict[str, int]] = {}
    for rid in sorted(set(base_by_rule.keys()) | set(curr_by_rule.keys())):
        b_c = base_by_rule.get(rid, 0)
        c_c = curr_by_rule.get(rid, 0)
        rule_deltas[rid] = {"baseline": b_c, "current": c_c, "delta": c_c - b_c}

    artifact_names = sorted({art for _, art in base_pairs + curr_pairs})
    jar_deltas: Dict[str, Dict[str, int]] = {}
    for art in artifact_names:
        b_j = sum(1 for _, a in base_pairs if a == art)
        c_j = sum(1 for _, a in curr_pairs if a == art)
        intro_j = sum(1 for _, a in introduced_pairs if a == art)
        fixed_j = sum(1 for _, a in fixed_pairs if a == art)
        jar_deltas[art] = {
            "baseline": b_j,
            "current": c_j,
            "introduced": intro_j,
            "fixed": fixed_j,
        }

    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "report_kind": base_kind,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "baseline": str(baseline_path),
        "current": str(current_path),
        "summary": {
            "baseline_findings": len(base_pairs),
            "current_findings": len(curr_pairs),
            "introduced_count": len(introduced),
            "fixed_count": len(fixed),
            "unchanged_count": unchanged_count,
            "introduced_errors": sum(1 for f in introduced if str(f.get("severity", "")).upper() == "ERROR"),
            "introduced_warns": sum(1 for f in introduced if str(f.get("severity", "")).upper() == "WARN"),
            "has_regression": len(introduced) > 0,
        },
        "rule_deltas": rule_deltas,
        "jar_deltas": jar_deltas,
        "introduced": introduced,
        "fixed": fixed,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Static JVM bytecode auditor and Gradle 8.14 test scaffold generator for Minecraft plugins and mods.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_p = subparsers.add_parser(
        "audit-jar",
        aliases=["audit"],
        help="Audit one JAR or a directory of JARs using pure-Python JVMS bytecode and whole-JAR call graph analysis.",
    )
    audit_p.add_argument("target", help="Path to a .jar file or directory containing .jar files.")
    audit_p.add_argument("--sarif", dest="sarif_out", help="Write SARIF 2.1.0 report to this path.")
    audit_p.add_argument("--json", dest="json_out", help="Write structured JSON report to this path.")
    audit_p.add_argument(
        "--strict",
        action="store_true",
        help="Fail with exit code 1 on any WARN finding as well as ERROR findings.",
    )
    audit_p.add_argument(
        "--no-javap",
        action="store_true",
        help="Disable Tier 2 method-body bytecode analysis (Tier 1 constant pool only).",
    )
    audit_p.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Parallel worker count when auditing a directory of JARs (default: 4).",
    )
    audit_p.add_argument(
        "--suppress",
        dest="suppress_paths",
        action="append",
        default=[],
        help="Path to a version-1 YAML waiver file (repeatable).",
    )
    audit_p.add_argument(
        "--as-of",
        dest="as_of",
        help="Override current UTC date (YYYY-MM-DD) when evaluating waiver expiry.",
    )
    audit_p.add_argument(
        "--allow-permanent-waivers",
        action="store_true",
        help="Allow waivers without an ISO-8601 expires date.",
    )
    audit_p.add_argument(
        "--no-recursive",
        action="store_true",
        help="Scan only top-level .jar files in a directory without descending into subdirectories.",
    )

    scaff_p = subparsers.add_parser(
        "scaffold-tests",
        help="Generate a Gradle 8.14 Kotlin DSL unit/GameTest project scaffold.",
    )
    scaff_p.add_argument(
        "--type",
        dest="scaffold_type",
        choices=("paper-mockbukkit", "fabric-gametest"),
        required=True,
        help="Scaffold framework type.",
    )
    scaff_p.add_argument(
        "--package",
        dest="package_name",
        required=True,
        help="Root Java package (e.g. gg.omnisamp.demo).",
    )
    scaff_p.add_argument(
        "--plugin",
        dest="plugin_name",
        required=True,
        help="Plugin or mod CamelCase name (e.g. OmniDemo).",
    )
    scaff_p.add_argument(
        "--out",
        dest="out_dir",
        required=True,
        help="Output directory for generated project files.",
    )
    scaff_p.add_argument(
        "--allow-missing-wrapper",
        action="store_true",
        help="Allow generating wrapper scripts even if gradle-wrapper.jar cannot be resolved.",
    )

    ui_p = subparsers.add_parser(
        "audit-ui",
        help="Validate Chest menus/*.yml and Paper/Mojang dialogs/*.yml in a directory or .zip setup.",
    )
    ui_p.add_argument("target", help="Path to a config directory or .zip setup archive.")
    ui_p.add_argument("--out", help="Optional JSON report output path.")
    ui_p.add_argument("--sarif", dest="sarif_out", help="Optional SARIF 2.1.0 report output path.")
    ui_p.add_argument(
        "--paper-jar",
        "--material-jar",
        dest="paper_jar",
        help="Override canonical Bukkit Material registry by reading org/bukkit/Material.class from a Paper or paper-api JAR.",
    )
    ui_p.add_argument(
        "--allow-namespace",
        dest="allow_namespaces",
        action="append",
        default=[],
        help="Additional custom item namespace(s) to permit in material fields (repeatable or comma-separated).",
    )
    ui_p.add_argument(
        "--suppress",
        dest="suppress_paths",
        action="append",
        default=[],
        help="Path to a version-1 YAML waiver file (repeatable).",
    )
    ui_p.add_argument(
        "--as-of",
        dest="as_of",
        help="Override current UTC date (YYYY-MM-DD) when evaluating waiver expiry.",
    )
    ui_p.add_argument(
        "--allow-permanent-waivers",
        action="store_true",
        help="Allow waivers without an ISO-8601 expires date.",
    )

    diff_p = subparsers.add_parser(
        "diff-audit",
        help="Compare two schema-compatible audit JSON reports for newly introduced regressions vs fixed findings.",
    )
    diff_p.add_argument("baseline", help="Baseline audit JSON report.")
    diff_p.add_argument("current", help="Current audit JSON report.")
    diff_p.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="Exit with code 1 if any newly introduced findings appear.",
    )
    diff_p.add_argument("--out", help="Optional JSON diff report output path.")

    return parser


def _cmd_audit_jar(args: argparse.Namespace) -> int:
    target = Path(args.target)
    try:
        jars = collect_target_jars(target, recursive=not bool(getattr(args, "no_recursive", False)))
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not jars:
        print(f"ERROR: No .jar files found at {target}", file=sys.stderr)
        return 2

    as_of_date: Optional[date] = None
    if args.as_of:
        try:
            as_of_date = _parse_iso_date(args.as_of, "--as-of")
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    waivers: List[WaiverRule] = []
    if args.suppress_paths:
        try:
            waivers = load_waivers(
                [Path(p) for p in args.suppress_paths],
                allow_permanent=bool(args.allow_permanent_waivers),
            )
        except (FileNotFoundError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    use_javap = not args.no_javap
    is_fleet_dir = target.is_dir()
    summaries: List[JarAuditSummary] = []

    if len(jars) == 1 or args.workers <= 1:
        for jar in jars:
            try:
                summaries.append(audit_single_jar(jar, use_javap=use_javap))
            except (zipfile.BadZipFile, OSError) as exc:
                if is_fleet_dir:
                    summaries.append(_corrupt_jar_summary(jar, exc))
                else:
                    print(f"ERROR: Corrupt JAR '{jar}': {exc}", file=sys.stderr)
                    return 2
    else:
        with ThreadPoolExecutor(max_workers=min(args.workers, len(jars))) as pool:
            future_map = {pool.submit(audit_single_jar, jar, use_javap): jar for jar in jars}
            for fut in as_completed(future_map):
                jar = future_map[fut]
                try:
                    summaries.append(fut.result())
                except (zipfile.BadZipFile, OSError) as exc:
                    if is_fleet_dir:
                        summaries.append(_corrupt_jar_summary(jar, exc))
                    else:
                        print(f"ERROR: Corrupt JAR '{jar}': {exc}", file=sys.stderr)
                        return 2

    summaries.sort(key=lambda s: (s.jar_name.lower(), s.jar_path.lower()))
    waiver_meta: Optional[Dict[str, Any]] = None
    if waivers:
        waiver_meta = apply_waivers_to_jar_summaries(
            summaries, waivers, as_of_date=as_of_date
        )
        for ew in waiver_meta["expired_waivers"]:
            print(
                f"[{TOOL_NAME}] WARN WAIVER-EXPIRED: Waiver '{ew['id']}' expired on {ew['expires']} and was not applied.",
                file=sys.stderr,
            )

    print_human_summary(summaries)

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        report = build_json_report(
            str(target), summaries, use_javap=use_javap, waiver_meta=waiver_meta
        )
        json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"[{TOOL_NAME}] Wrote JSON report to {json_path}")

    if args.sarif_out:
        sarif_path = Path(args.sarif_out)
        sarif_path.parent.mkdir(parents=True, exist_ok=True)
        sarif_doc = build_sarif_report(
            summaries,
            target_root=target if is_fleet_dir else None,
            waiver_meta=waiver_meta,
        )
        sarif_path.write_text(json.dumps(sarif_doc, indent=2) + "\n", encoding="utf-8")
        print(f"[{TOOL_NAME}] Wrote SARIF 2.1.0 report to {sarif_path}")

    total_errors = sum(s.error_count for s in summaries)
    total_warns = sum(s.warn_count for s in summaries)
    if total_errors > 0 or (args.strict and total_warns > 0):
        return 1
    return 0


def _cmd_scaffold_tests(args: argparse.Namespace) -> int:
    if not VALID_PACKAGE_RE.match(args.package_name):
        print(
            f"ERROR: Invalid Java package '{args.package_name}'. Expected lowercase dot-separated identifier (e.g. gg.omnisamp.demo).",
            file=sys.stderr,
        )
        return 2
    if not VALID_PLUGIN_RE.match(args.plugin_name):
        print(
            f"ERROR: Invalid plugin name '{args.plugin_name}'. Expected CamelCase identifier (e.g. OmniDemo).",
            file=sys.stderr,
        )
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    allow_missing = bool(getattr(args, "allow_missing_wrapper", False))

    try:
        if args.scaffold_type == "paper-mockbukkit":
            created = scaffold_paper_mockbukkit(
                args.package_name,
                args.plugin_name,
                out_dir,
                allow_missing_wrapper=allow_missing,
            )
        else:
            created = scaffold_fabric_gametest(
                args.package_name,
                args.plugin_name,
                out_dir,
                allow_missing_wrapper=allow_missing,
            )
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(
        f"[{TOOL_NAME}] Generated {args.scaffold_type} scaffold for {args.plugin_name} "
        f"({len(created)} files) in {out_dir}"
    )
    return 0


def _cmd_audit_ui(args: argparse.Namespace) -> int:
    as_of_date: Optional[date] = None
    if args.as_of:
        try:
            as_of_date = _parse_iso_date(args.as_of, "--as-of")
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    waivers: List[WaiverRule] = []
    if args.suppress_paths:
        try:
            waivers = load_waivers(
                [Path(p) for p in args.suppress_paths],
                allow_permanent=bool(args.allow_permanent_waivers),
            )
        except (FileNotFoundError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    paper_jar = Path(args.paper_jar) if args.paper_jar else None
    try:
        report = audit_ui_target(
            Path(args.target),
            paper_jar=paper_jar,
            allow_namespaces=args.allow_namespaces,
            waivers=waivers or None,
            as_of_date=as_of_date,
        )
    except (FileNotFoundError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    summ = report["summary"]
    for ew in summ.get("expired_waivers") or []:
        print(
            f"[{TOOL_NAME}:audit-ui] WARN WAIVER-EXPIRED: Waiver '{ew['id']}' expired on {ew['expires']} and was not applied.",
            file=sys.stderr,
        )
    status = "PASS" if summ["passed"] else "FAIL"
    print(
        f"[{TOOL_NAME}:audit-ui] {status}: {args.target} "
        f"(menus={summ['menus_audited']}, dialogs={summ['dialogs_audited']}, "
        f"errors={summ['error_count']}, warns={summ['warn_count']}, "
        f"suppressed={summ.get('suppressed_count', 0)})"
    )
    for f in report["findings"][:25]:
        sup_tag = " [SUPPRESSED]" if f.get("suppressed") else ""
        print(f"  - [{f['severity']}]{sup_tag} {f['rule_id']} {f['file']}: {f['message']}")
    if len(report["findings"]) > 25:
        print(f"  ... ({len(report['findings']) - 25} more findings omitted; see JSON report)")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"[{TOOL_NAME}:audit-ui] Wrote JSON report to {out_path}")

    if args.sarif_out:
        sarif_path = Path(args.sarif_out)
        sarif_path.parent.mkdir(parents=True, exist_ok=True)
        sarif_doc = build_ui_sarif_report(report, waiver_meta=report.get("waivers"))
        sarif_path.write_text(json.dumps(sarif_doc, indent=2) + "\n", encoding="utf-8")
        print(f"[{TOOL_NAME}:audit-ui] Wrote SARIF 2.1.0 report to {sarif_path}")

    return 0 if summ["passed"] else 1


def _cmd_diff_audit(args: argparse.Namespace) -> int:
    try:
        diff = diff_audit_reports(Path(args.baseline), Path(args.current))
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    summ = diff["summary"]
    status = "REGRESSION" if summ["has_regression"] else "CLEAN"
    print(
        f"[{TOOL_NAME}:diff-audit] {status}: baseline={summ['baseline_findings']} "
        f"current={summ['current_findings']} introduced={summ['introduced_count']} "
        f"fixed={summ['fixed_count']} unchanged={summ['unchanged_count']}"
    )
    for rid, rd in diff["rule_deltas"].items():
        if rd["delta"] != 0:
            sign = "+" if rd["delta"] > 0 else ""
            print(f"  - {rid}: {rd['baseline']} -> {rd['current']} ({sign}{rd['delta']})")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(diff, indent=2) + "\n", encoding="utf-8")
        print(f"[{TOOL_NAME}:diff-audit] Wrote JSON diff report to {out_path}")

    if args.fail_on_regression and summ["has_regression"]:
        return 1
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.command in ("audit-jar", "audit"):
        return _cmd_audit_jar(args)
    if args.command == "scaffold-tests":
        return _cmd_scaffold_tests(args)
    if args.command == "audit-ui":
        return _cmd_audit_ui(args)
    if args.command == "diff-audit":
        return _cmd_diff_audit(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
