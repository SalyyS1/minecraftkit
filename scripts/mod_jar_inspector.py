"""Static diagnostics for a built Fabric / NeoForge / Forge mod jar.

Checks, all offline and read-only:
- loader metadata (fabric.mod.json, META-INF/neoforge.mods.toml, META-INF/mods.toml)
  against the published specs (Fabric fabric.mod.json spec, NeoForge "Mod Files" docs);
- referenced files exist (entrypoints, mixin configs, class tweakers / access
  transformers, nested jars, refmaps);
- mixin configs: listed classes exist and carry @Mixin, no non-mixin classes in a
  mixin package, no direct references to mixin classes, compatibilityLevel vs bytecode;
- side safety: classes reachable from common entrypoints that reference
  net.minecraft.client / com.mojang.blaze3d, and common mixin configs targeting client classes;
- bytecode Java level vs the Minecraft version's Java runtime;
- optionally, mixin class and injector method targets against a Minecraft jar
  (meaningful for unobfuscated 26.1+ jars, where runtime names equal dev names).
"""

from __future__ import annotations

import json
import re
import zipfile
from collections import deque
from io import BytesIO
from pathlib import Path
from typing import Any

import mod_toolchain_versions as toolchain
from mod_classfile_scan import ScannedClass, declared_methods, safe_scan

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    tomllib = None  # type: ignore[assignment]  # optional stdlib module on 3.10

MAX_ENTRIES = 60_000
MAX_CLASS_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
CLIENT_PREFIXES = ("net/minecraft/client/", "com/mojang/blaze3d/")
MIXIN = "Lorg/spongepowered/asm/mixin/Mixin;"
FABRIC_ENV = "Lnet/fabricmc/api/Environment;"
NEO_MOD = "Lnet/neoforged/fml/common/Mod;"
NEO_SUBSCRIBER = "Lnet/neoforged/fml/common/EventBusSubscriber;"
ONLY_IN = ("Lnet/neoforged/api/distmarker/OnlyIn;", "Lnet/minecraftforge/api/distmarker/OnlyIn;")
INJECTORS = {
    "Lorg/spongepowered/asm/mixin/injection/Inject;",
    "Lorg/spongepowered/asm/mixin/injection/Redirect;",
    "Lorg/spongepowered/asm/mixin/injection/ModifyArg;",
    "Lorg/spongepowered/asm/mixin/injection/ModifyArgs;",
    "Lorg/spongepowered/asm/mixin/injection/ModifyVariable;",
    "Lorg/spongepowered/asm/mixin/injection/ModifyConstant;",
    "Lcom/llamalad7/mixinextras/injector/wrapoperation/WrapOperation;",
    "Lcom/llamalad7/mixinextras/injector/ModifyReturnValue;",
    "Lcom/llamalad7/mixinextras/injector/ModifyExpressionValue;",
    "Lcom/llamalad7/mixinextras/injector/wrapmethod/WrapMethod;",
}
FABRIC_ID = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
NEO_ID = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
FABRIC_PREDICATE = re.compile(r"^(?:\*|(?:[<>]=?|=|\^|~)?[0-9A-Za-z][0-9A-Za-z.+*\-]*)$")
MAVEN_RANGE = re.compile(r"^(?:\*|[^\[\]()]+|(?:[\[(][^\[\]()]*[\])])(?:\s*,\s*[\[(][^\[\]()]*[\])])*)$")


def _lenient_json(raw: bytes, where: str, report: "Report") -> Any:
    """Parse JSON the way Fabric Loader / Mixin (lenient Gson) would, flagging non-strict input."""
    text = raw.decode("utf-8-sig")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    relaxed = re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE)
    relaxed = re.sub(r",(\s*[}\]])", r"\1", relaxed)
    value = json.loads(relaxed, strict=False)  # raises JSONDecodeError if still invalid
    report.add("warning", "json.non_strict", "Not strict JSON (comments, trailing commas or raw control characters); "
               "lenient Gson accepts it but other tools may not.", where)
    return value


class Report:
    def __init__(self) -> None:
        self.findings: list[dict[str, str]] = []

    def add(self, severity: str, code: str, message: str, where: str = "") -> None:
        item = {"severity": severity, "code": code, "message": message}
        if where:
            item["where"] = where
        self.findings.append(item)


def _class_path(dotted: str) -> str:
    return dotted.replace(".", "/") + ".class"


def _read_jar(path: Path) -> tuple[dict[str, bytes], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Jar not found: {path}")
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as error:
        raise ValueError(f"{path} is not a valid jar/zip: {error}") from error
    with archive:
        infos = [i for i in archive.infolist() if not i.is_dir()]
        if len(infos) > MAX_ENTRIES:
            raise ValueError(f"{path} has {len(infos)} entries (limit {MAX_ENTRIES}).")
        if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
            raise ValueError(f"{path} expands beyond {MAX_TOTAL_BYTES // (1024 * 1024)} MB; refusing to inspect.")
        wanted = {}
        for info in infos:
            name = info.filename
            if name.endswith(".class") and info.file_size > MAX_CLASS_BYTES:
                continue
            if name.endswith((".class", ".json", ".toml", ".cfg", ".accesswidener", ".classtweaker", ".mf", ".MF")):
                wanted[name] = archive.read(info)
        return wanted, [i.filename for i in infos]


def _minecraft_classes(path: Path) -> set[str]:
    """Class entries of a Minecraft client jar, or of the jar nested in a 1.18+ server bundler."""
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if "META-INF/versions.list" in names:
            listing = archive.read("META-INF/versions.list").decode("utf-8", "replace").split()
            nested = next((n for n in listing if n.endswith(".jar")), None)
            if nested:
                with zipfile.ZipFile(BytesIO(archive.read(f"META-INF/versions/{nested}"))) as inner:
                    return {n for n in inner.namelist() if n.endswith(".class")}
        return {n for n in names if n.endswith(".class")}


def _minecraft_methods(path: Path, class_entry: str) -> set[str] | None:
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if "META-INF/versions.list" in names:
            listing = archive.read("META-INF/versions.list").decode("utf-8", "replace").split()
            nested = next((n for n in listing if n.endswith(".jar")), None)
            if nested:
                with zipfile.ZipFile(BytesIO(archive.read(f"META-INF/versions/{nested}"))) as inner:
                    return declared_methods(inner.read(class_entry)) if class_entry in inner.namelist() else None
        return declared_methods(archive.read(class_entry)) if class_entry in names else None


# --------------------------------------------------------------------------- metadata
def _check_fabric(meta: Any, files: set[str], report: Report, ctx: dict[str, Any]) -> None:
    where = "fabric.mod.json"
    if not isinstance(meta, dict):
        report.add("error", "fabric.invalid", "fabric.mod.json must be a JSON object.", where)
        return
    if meta.get("schemaVersion") != 1:
        report.add("warning", "fabric.schema", "schemaVersion should be 1 (missing means the legacy v0 format).", where)
    mod_id = meta.get("id")
    if not isinstance(mod_id, str) or not FABRIC_ID.match(mod_id):
        report.add("error", "fabric.id", f"id {mod_id!r} must match {FABRIC_ID.pattern}.", where)
    else:
        ctx["mod_ids"].append(mod_id)
    if not isinstance(meta.get("version"), str) or not meta.get("version"):
        report.add("error", "fabric.version", "version is mandatory.", where)
    env = meta.get("environment", "*")
    envs = env if isinstance(env, list) else [env]
    if any(e not in {"*", "client", "server"} for e in envs):
        report.add("error", "fabric.environment", f"environment {env!r} must be '*', 'client' or 'server'.", where)
    entrypoints = meta.get("entrypoints", {})
    if isinstance(entrypoints, dict):
        for kind, values in entrypoints.items():
            for value in values if isinstance(values, list) else []:
                target = value.get("value") if isinstance(value, dict) else value
                adapter = value.get("adapter", "default") if isinstance(value, dict) else "default"
                if not isinstance(target, str):
                    continue
                cls = target.split("::", 1)[0]
                if adapter == "default" and _class_path(cls) not in files:
                    core = kind in {"main", "client", "server"}
                    report.add("error" if core else "warning", "fabric.entrypoint_missing",
                               f"{kind} entrypoint {cls} is not in the jar"
                               f"{'' if core else ' (only fails when the mod that reads this entrypoint is installed)'}.",
                               where)
                bucket = "client_roots" if kind == "client" else "common_roots"
                if kind in {"main", "server", "client"}:
                    ctx[bucket].add(cls.replace(".", "/"))
    for entry in meta.get("mixins", []) if isinstance(meta.get("mixins"), list) else []:
        config = entry.get("config") if isinstance(entry, dict) else entry
        environment = entry.get("environment", "*") if isinstance(entry, dict) else "*"
        if isinstance(config, str):
            ctx["mixin_configs"].append((config, environment == "client"))
    tweaker = meta.get("accessWidener")
    if isinstance(tweaker, str) and tweaker not in files:
        report.add("error", "fabric.class_tweaker_missing", f"accessWidener/class tweaker {tweaker} is not in the jar.", where)
    for nested in meta.get("jars", []) if isinstance(meta.get("jars"), list) else []:
        jar_file = nested.get("file") if isinstance(nested, dict) else None
        if isinstance(jar_file, str) and jar_file not in files:
            report.add("error", "fabric.nested_jar_missing", f"Nested jar {jar_file} is declared but absent.", where)
    for section in ("depends", "recommends", "suggests", "conflicts", "breaks"):
        deps = meta.get(section, {})
        if not isinstance(deps, dict):
            continue
        for dep_id, ranges in deps.items():
            for item in ranges if isinstance(ranges, list) else [ranges]:
                tokens = item.split() if isinstance(item, str) else [None]
                if not tokens or any(t is None or not FABRIC_PREDICATE.match(t) for t in tokens):
                    report.add("error", "fabric.version_range",
                               f"{section}.{dep_id} range {item!r} is not a valid Fabric version predicate.", where)
        if section == "depends" and "fabric" in deps:
            mc_floor = _first_version_number(deps.get("minecraft"))
            modern = bool(mc_floor) and toolchain.version_key(mc_floor) >= (26, 1)
            report.add("error" if modern else "info", "fabric.legacy_fabric_id",
                       "depends on mod id 'fabric'; Fabric API stopped providing it in 26.1"
                       f"{'' if modern else ' (fine for this target, breaks when porting to 26.1+)'}. Use 'fabric-api'.",
                       where)
    depends = meta.get("depends", {}) if isinstance(meta.get("depends"), dict) else {}
    ctx["declared_java"] = _first_version_number(depends.get("java"))
    ctx["minecraft_range"] = depends.get("minecraft")


def _first_version_number(raw: Any) -> str | None:
    text = " ".join(raw) if isinstance(raw, list) else raw
    if not isinstance(text, str):
        return None
    match = re.search(r"(\d+(?:\.\d+){0,2})", text)
    return match.group(1) if match else None


def _check_mods_toml(raw: bytes, name: str, files: set[str], report: Report, ctx: dict[str, Any]) -> None:
    if tomllib is None:
        report.add("info", "toml.unavailable", f"{name} not parsed: Python 3.11+ (tomllib) is required.", name)
        return
    try:
        doc = tomllib.loads(raw.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        report.add("error", "toml.invalid", f"{name} is not valid TOML: {error}", name)
        return
    neo = name.endswith("neoforge.mods.toml")
    if not isinstance(doc.get("license"), str) or not doc["license"].strip():
        report.add("error", "toml.license", "license is mandatory.", name)
    mods = doc.get("mods")
    if not isinstance(mods, list) or not mods:
        report.add("error", "toml.mods", "At least one [[mods]] entry is mandatory.", name)
        mods = []
    for mod in mods:
        mod_id = mod.get("modId") if isinstance(mod, dict) else None
        if not isinstance(mod_id, str) or not NEO_ID.match(mod_id):
            report.add("error", "toml.mod_id", f"modId {mod_id!r} must match {NEO_ID.pattern}.", name)
        else:
            ctx["mod_ids"].append(mod_id)
    deps = doc.get("dependencies", {})
    for owner, entries in (deps.items() if isinstance(deps, dict) else []):
        for dep in entries if isinstance(entries, list) else []:
            if not isinstance(dep, dict):
                continue
            label = f"dependencies.{owner} -> {dep.get('modId')}"
            if "mandatory" in dep and neo:
                report.add("warning", "toml.legacy_mandatory",
                           f"{label} uses Forge's 'mandatory'; NeoForge reads type=required|optional|incompatible|discouraged.", name)
            dep_type = dep.get("type", "required")
            if neo and str(dep_type).lower() not in {"required", "optional", "incompatible", "discouraged"}:
                report.add("error", "toml.dep_type", f"{label} has unknown type {dep_type!r}.", name)
            if str(dep.get("side", "BOTH")).upper() not in {"BOTH", "CLIENT", "SERVER"}:
                report.add("error", "toml.dep_side", f"{label} side must be BOTH, CLIENT or SERVER.", name)
            if str(dep.get("ordering", "NONE")).upper() not in {"NONE", "BEFORE", "AFTER"}:
                report.add("error", "toml.dep_ordering", f"{label} ordering must be NONE, BEFORE or AFTER.", name)
            version_range = dep.get("versionRange", "*")
            if not isinstance(version_range, str) or not MAVEN_RANGE.match(version_range.strip()):
                report.add("error", "toml.version_range", f"{label} versionRange {version_range!r} is not a Maven range.", name)
            if dep.get("modId") == "minecraft" and isinstance(version_range, str):
                ctx["minecraft_range"] = version_range
            if dep.get("modId") == "neoforge":
                ctx["legacy_neoforge"] = not neo
    for block in doc.get("mixins", []) if isinstance(doc.get("mixins"), list) else []:
        config = block.get("config") if isinstance(block, dict) else None
        if isinstance(config, str):
            ctx["mixin_configs"].append((config, False))
        else:
            report.add("error", "toml.mixin_config", "[[mixins]] entries need a 'config' string.", name)
    for block in doc.get("accessTransformers", []) if isinstance(doc.get("accessTransformers"), list) else []:
        at_file = block.get("file") if isinstance(block, dict) else None
        if not isinstance(at_file, str) or at_file not in files:
            report.add("error", "toml.at_missing", f"Access transformer {at_file!r} is not in the jar.", name)


def _check_jarjar(raw: bytes, files: set[str], report: Report) -> None:
    where = "META-INF/jarjar/metadata.json"
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        report.add("error", "jarjar.invalid", f"Invalid JSON: {error}", where)
        return
    for jar in doc.get("jars", []) if isinstance(doc, dict) else []:
        nested = jar.get("path") if isinstance(jar, dict) else None
        if isinstance(nested, str) and nested not in files:
            report.add("error", "jarjar.missing", f"Nested jar {nested} is declared but absent.", where)


# --------------------------------------------------------------------------- mixins
def _mixin_targets(scanned: ScannedClass) -> list[str]:
    values = scanned.annotations.get(MIXIN, {})
    targets = [v["class"][1:-1] for v in values.get("value", []) if isinstance(v, dict) and "class" in v]
    targets += [t.replace(".", "/") for t in values.get("targets", []) if isinstance(t, str)]
    return targets


def _check_mixins(blobs: dict[str, bytes], files: set[str], classes: dict[str, ScannedClass],
                  report: Report, ctx: dict[str, Any]) -> None:
    mixin_packages: set[str] = set()
    for config_name, client_env in ctx["mixin_configs"]:
        if config_name not in blobs:
            report.add("error", "mixin.config_missing", f"Mixin config {config_name} is not in the jar.", config_name)
            continue
        try:
            config = _lenient_json(blobs[config_name], config_name, report)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            report.add("error", "mixin.config_invalid", f"Invalid JSON: {error}", config_name)
            continue
        package = config.get("package") if isinstance(config, dict) else None
        if not isinstance(package, str) or not package:
            report.add("error", "mixin.package", "Mixin config needs a 'package'.", config_name)
            continue
        pkg_path = package.replace(".", "/") + "/"
        mixin_packages.add(pkg_path)
        refmap = config.get("refmap")
        if isinstance(refmap, str) and refmap not in files:
            report.add("info", "mixin.refmap_missing",
                       f"refmap {refmap} is declared but absent; harmless when no injector needs remapping "
                       "(always true on unobfuscated 26.1+).", config_name)
        if isinstance(config.get("plugin"), str):
            ctx["mixin_plugins"].append(config["plugin"])
        for key in ("mixins", "client", "server"):
            for simple in config.get(key, []) or []:
                if not isinstance(simple, str):
                    continue
                internal = pkg_path + simple.replace(".", "/")
                scanned = classes.get(internal)
                if scanned is None:
                    report.add("error", "mixin.class_missing", f"{key} entry {simple} -> {internal}.class is not in the jar.",
                               config_name)
                    continue
                if MIXIN not in scanned.annotations:
                    report.add("error", "mixin.not_annotated", f"{internal} is listed but has no @Mixin annotation.",
                               config_name)
                is_client = client_env or key == "client"
                ctx["mixin_classes"][internal] = is_client
                if is_client:
                    ctx["client_roots"].add(internal)
                for target in _mixin_targets(scanned):
                    if not is_client and target.startswith(CLIENT_PREFIXES):
                        report.add("warning", "side.common_mixin_client_target",
                                   f"{internal} targets client class {target} but is listed under '{key}' "
                                   "without a client environment; move it to the 'client' array.", config_name)
    for internal, scanned in classes.items():
        if MIXIN in scanned.annotations and internal not in ctx["mixin_classes"] and not ctx["mixin_plugins"]:
            report.add("info", "mixin.unlisted",
                       f"{internal} has @Mixin but no mixin config lists it (dead code unless added dynamically).")
    # Interfaces (accessor/invoker mixins) are meant to be cast to. Everything else in a mixin package is
    # off-limits to ordinary code: Mixin raises IllegalClassLoadError when the game loads such a class.
    in_mixin_pkg = {
        n for n, c in classes.items()
        if any(n.startswith(p) for p in mixin_packages) and not c.access & 0x0200 and not n.endswith("package-info")
    }
    for internal, scanned in classes.items():
        if internal in in_mixin_pkg or any(internal.startswith(p) for p in mixin_packages):
            continue
        for ref in sorted(scanned.refs & in_mixin_pkg):
            is_mixin = MIXIN in classes[ref].annotations
            report.add("error" if is_mixin else "warning", "mixin.direct_reference",
                       f"{internal} references {'mixin class' if is_mixin else 'class'} {ref} from a mixin package; "
                       "the game classloader may not load classes from a mixin package (cast to an interface the "
                       "mixin implements, or move helpers out of the package).")
            break


def _check_mixin_targets(minecraft_jar: Path, classes: dict[str, ScannedClass], report: Report,
                         ctx: dict[str, Any]) -> dict[str, Any]:
    mc_classes = _minecraft_classes(minecraft_jar)
    if "net/minecraft/server/MinecraftServer.class" not in mc_classes:
        report.add("info", "targets.obfuscated_jar",
                   "The supplied Minecraft jar has no net/minecraft/server/MinecraftServer.class (obfuscated or not "
                   "a Minecraft jar); mixin target checks were skipped. They are reliable for 26.1+ jars.")
        return {"checked": False}
    checked_classes = checked_methods = 0
    for internal in ctx["mixin_classes"]:
        scanned = classes.get(internal)
        if scanned is None:
            continue
        for target in _mixin_targets(scanned):
            if not target.startswith(("net/minecraft/", "com/mojang/")):
                continue
            checked_classes += 1
            entry = target + ".class"
            if entry not in mc_classes:
                report.add("error", "targets.class_missing", f"{internal} targets {target}, which is not in the Minecraft jar.")
                continue
            methods = _minecraft_methods(minecraft_jar, entry) or set()
            for method_name, _, annotations in scanned.methods:
                for ann, values in annotations.items():
                    if ann not in INJECTORS:
                        continue
                    for selector in values.get("method", []) or []:
                        if not isinstance(selector, str) or any(c in selector for c in "*^/"):
                            continue
                        name = selector.split(";", 1)[-1] if selector.startswith("L") and ";" in selector else selector
                        name = name.split("(", 1)[0].split(":", 1)[0]
                        if not name:
                            continue
                        checked_methods += 1
                        if name not in methods:
                            report.add("error", "targets.method_missing",
                                       f"{internal}.{method_name} injects into {target}.{name}, which that class does not declare.")
    return {"checked": True, "target_classes": checked_classes, "injector_selectors": checked_methods}


# --------------------------------------------------------------------------- side safety
def _client_marked(scanned: ScannedClass) -> bool:
    env = scanned.annotations.get(FABRIC_ENV, {}).get("value")
    if isinstance(env, dict) and env.get("value") == "CLIENT":
        return True
    for marker in ONLY_IN:
        value = scanned.annotations.get(marker, {}).get("value")
        if isinstance(value, dict) and value.get("value") == "CLIENT":
            return True
    for marker in (NEO_MOD, NEO_SUBSCRIBER):
        dist = scanned.annotations.get(marker, {}).get("dist" if marker == NEO_MOD else "value")
        dists = dist if isinstance(dist, list) else [dist] if dist else []
        if dists and all(isinstance(d, dict) and d.get("value") == "CLIENT" for d in dists):
            return True
    return False


def _check_side_safety(classes: dict[str, ScannedClass], report: Report, ctx: dict[str, Any]) -> int:
    client_only = set(ctx["client_roots"]) | {n for n, c in classes.items() if _client_marked(c)}
    for name, scanned in classes.items():
        if NEO_MOD in scanned.annotations and name not in client_only:
            ctx["common_roots"].add(name)
            mod_value = scanned.annotations[NEO_MOD].get("value")
            if isinstance(mod_value, str) and ctx["mod_ids"] and mod_value not in ctx["mod_ids"]:
                report.add("error", "neoforge.mod_value", f"@Mod(\"{mod_value}\") on {name} matches no modId in mods.toml.")
    for name, is_client in ctx["mixin_classes"].items():
        if not is_client:
            ctx["common_roots"].add(name)
    parents: dict[str, str | None] = {}
    queue: deque[str] = deque()
    for root in sorted(ctx["common_roots"]):
        if root in classes and root not in client_only:
            parents[root] = None
            queue.append(root)
    flagged = 0
    while queue:
        current = queue.popleft()
        scanned = classes[current]
        client_refs = sorted(r for r in scanned.refs if r.startswith(CLIENT_PREFIXES))
        if client_refs and current not in ctx["mixin_classes"]:
            chain, node = [], current
            while node is not None:
                chain.append(node)
                node = parents[node]
            flagged += 1
            report.add("warning", "side.client_ref_from_common",
                       f"{current} references {client_refs[0]}"
                       f"{f' (+{len(client_refs) - 1} more)' if len(client_refs) > 1 else ''} and is reachable from "
                       f"common code via {' -> '.join(reversed(chain))}. A dedicated server lacks client classes; make "
                       "sure this path only runs on the physical client.")
        for ref in sorted(scanned.refs):
            if ref in classes and ref not in parents and ref not in client_only:
                parents[ref] = current
                queue.append(ref)
    return len(parents)


# --------------------------------------------------------------------------- entry point
def inspect_mod_jar(jar_path: str | Path, *, minecraft_jar: str | Path | None = None) -> dict[str, Any]:
    path = Path(jar_path).expanduser()
    blobs, names = _read_jar(path)
    files = set(names)
    report = Report()
    ctx: dict[str, Any] = {
        "mod_ids": [], "mixin_configs": [], "mixin_plugins": [], "mixin_classes": {}, "client_roots": set(), "common_roots": set(),
        "declared_java": None, "minecraft_range": None, "legacy_neoforge": False,
    }
    loaders = []
    if "fabric.mod.json" in blobs:
        loaders.append("fabric")
        try:
            _check_fabric(_lenient_json(blobs["fabric.mod.json"], "fabric.mod.json", report), files, report, ctx)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            report.add("error", "fabric.invalid", f"fabric.mod.json is not valid JSON: {error}", "fabric.mod.json")
    if "quilt.mod.json" in blobs:
        loaders.append("quilt")
        report.add("info", "quilt.unchecked", "quilt.mod.json found; Quilt metadata is not validated by this tool.")
    if "META-INF/neoforge.mods.toml" in blobs:
        loaders.append("neoforge")
        _check_mods_toml(blobs["META-INF/neoforge.mods.toml"], "META-INF/neoforge.mods.toml", files, report, ctx)
    if "META-INF/mods.toml" in blobs:
        _check_mods_toml(blobs["META-INF/mods.toml"], "META-INF/mods.toml", files, report, ctx)
        loaders.append("neoforge-legacy" if ctx["legacy_neoforge"] else "forge")
    if "META-INF/jarjar/metadata.json" in blobs:
        _check_jarjar(blobs["META-INF/jarjar/metadata.json"], files, report)
    if not loaders:
        report.add("error", "loader.none", "No fabric.mod.json, quilt.mod.json, neoforge.mods.toml or mods.toml found; "
                   "this is not a mod jar for a supported loader.")

    classes: dict[str, ScannedClass] = {}
    unreadable = 0
    for name, data in blobs.items():
        if not name.endswith(".class") or name.startswith("META-INF/") or name.endswith("module-info.class"):
            continue
        scanned = safe_scan(data)
        if scanned is None:
            unreadable += 1
            continue
        classes[scanned.name] = scanned
    if unreadable:
        report.add("warning", "classes.unreadable", f"{unreadable} class file(s) could not be parsed.")

    _check_mixins(blobs, files, classes, report, ctx)
    reachable = _check_side_safety(classes, report, ctx) if classes else 0

    max_major = max((c.major for c in classes.values()), default=0)
    bytecode_java = max_major - 44 if max_major else None
    mc_hint = _first_version_number(ctx["minecraft_range"])
    runtime_java = None
    if mc_hint:
        try:
            runtime_java = toolchain.pinned_java_for(toolchain.validate_mc_version(mc_hint))
        except ValueError:
            runtime_java = None
    if bytecode_java and runtime_java and bytecode_java > runtime_java:
        report.add("error", "java.too_new", f"Bytecode targets Java {bytecode_java} but Minecraft {mc_hint} ships "
                   f"Java {runtime_java} (Mojang javaVersion); players on the bundled runtime cannot load it.")
    declared = ctx["declared_java"]
    if bytecode_java and declared and declared.isdigit() and bytecode_java > int(declared):
        report.add("warning", "java.declared_lower", f"depends.java allows Java {declared} but bytecode needs {bytecode_java}.")

    targets = {"checked": False}
    if minecraft_jar:
        mc_path = Path(minecraft_jar).expanduser()
        if not mc_path.is_file():
            raise FileNotFoundError(f"Minecraft jar not found: {mc_path}")
        targets = _check_mixin_targets(mc_path, classes, report, ctx)

    order = {"error": 0, "warning": 1, "info": 2}
    report.findings.sort(key=lambda f: order.get(f["severity"], 3))
    counts = {s: sum(1 for f in report.findings if f["severity"] == s) for s in order}
    return {
        "jar": str(path),
        "loaders": loaders,
        "mod_ids": ctx["mod_ids"],
        "verdict": "fail" if counts["error"] else ("warn" if counts["warning"] else "pass"),
        "counts": counts,
        "stats": {
            "entries": len(names),
            "classes": len(classes),
            "bytecode_java": bytecode_java,
            "minecraft_range": ctx["minecraft_range"],
            "mixin_configs": [c for c, _ in ctx["mixin_configs"]],
            "mixin_classes": len(ctx["mixin_classes"]),
            "classes_reachable_from_common": reachable,
            "mixin_target_check": targets,
        },
        "findings": report.findings,
        "limits": [
            "Side-safety is a static reference walk: a flagged path is safe if it is guarded so it only runs on the "
            "physical client; an unflagged jar can still crash through reflection or string class names.",
            "Mixin target checks need minecraft_jar and are only meaningful for unobfuscated (26.1+) Minecraft.",
        ],
    }
