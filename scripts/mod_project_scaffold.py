"""Generate a minimal, buildable Fabric or NeoForge mod project.

The file layout mirrors the official templates (FabricMC/fabric-example-mod and
NeoForgeMDKs/MDK-<mc>-ModDevGradle, both read on 2026-12-03); versions come from
``mod_toolchain_versions.resolve_toolchain`` so they are current at generation
time. The Gradle wrapper JAR is binary and is not generated: run
``gradle wrapper --gradle-version <gradle>`` once, or copy the wrapper from the
official template.
"""

from __future__ import annotations

import json
import keyword
import re
from pathlib import Path
from typing import Any

import mod_toolchain_versions as toolchain

FABRIC_MOD_ID = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")   # fabric.mod.json spec
NEOFORGE_MOD_ID = re.compile(r"^[a-z][a-z0-9_]{1,63}$")   # NeoForge docs: lowercase, digits, '_', 2..64
PACKAGE = re.compile(r"^[a-z_][a-z0-9_]*(?:\.[a-z_][a-z0-9_]*)+$")
MAX_TEXT = 200


def _text(args: dict[str, Any], key: str, default: str) -> str:
    value = args.get(key, default)
    if not isinstance(value, str):
        raise ValueError(f"'{key}' must be a string.")
    value = value.strip() or default
    if len(value) > MAX_TEXT or any(ch in value for ch in '"\\\n\r\t$`'):
        raise ValueError(f"'{key}' must be at most {MAX_TEXT} characters without quotes, backslashes, '$' or newlines.")
    return value


def class_name_for(mod_id: str) -> str:
    name = "".join(part[:1].upper() + part[1:] for part in re.split(r"[-_]", mod_id) if part)
    if not name[:1].isalpha():
        name = "Mod" + name
    return name + ("" if name.endswith("Mod") else "Mod")


def validate_request(args: dict[str, Any]) -> dict[str, Any]:
    loader = str(args.get("loader", "")).strip().lower()
    if loader not in {"fabric", "neoforge"}:
        raise ValueError("'loader' must be 'fabric' or 'neoforge'.")
    mod_id = args.get("mod_id")
    pattern = FABRIC_MOD_ID if loader == "fabric" else NEOFORGE_MOD_ID
    if not isinstance(mod_id, str) or not pattern.match(mod_id):
        raise ValueError(f"'mod_id' must match {pattern.pattern} for {loader}.")
    package = args.get("package", f"com.example.{mod_id.replace('-', '_')}")
    if not isinstance(package, str) or not PACKAGE.match(package) or any(
        keyword.iskeyword(part) for part in package.split(".")
    ):
        raise ValueError("'package' must be a lowercase dotted Java package with at least two segments.")
    include_mixins = args.get("include_mixins", True)
    if not isinstance(include_mixins, bool):
        raise ValueError("'include_mixins' must be a boolean.")
    mappings = args.get("mappings", "auto")
    if not isinstance(mappings, str):
        raise ValueError("'mappings' must be a string.")
    return {
        "loader": loader,
        "mc_version": toolchain.validate_mc_version(args.get("mc_version")),
        "mod_id": mod_id,
        "package": package,
        "mod_name": _text(args, "mod_name", mod_id),
        "license": _text(args, "license", "All-Rights-Reserved"),
        "author": _text(args, "author", "Unknown"),
        "mod_version": _text(args, "mod_version", "1.0.0"),
        "mappings": mappings.strip().lower() or "auto",
        "include_mixins": include_mixins,
    }


def _wrapper_properties(gradle: str) -> str:
    return (
        "distributionBase=GRADLE_USER_HOME\n"
        "distributionPath=wrapper/dists\n"
        f"distributionUrl=https\\://services.gradle.org/distributions/gradle-{gradle}-bin.zip\n"
        "networkTimeout=10000\n"
        "validateDistributionUrl=true\n"
        "zipStoreBase=GRADLE_USER_HOME\n"
        "zipStorePath=wrapper/dists\n"
    )


GITIGNORE = "\n".join([".gradle/", "build/", "out/", "run/", "runs/", "*.iml", ".idea/", "repo/", ""])


def _workflow(java: int) -> str:
    return f"""name: build
on: [pull_request, push]

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: gradle/actions/wrapper-validation@v4
      - uses: actions/setup-java@v4
        with:
          java-version: '{java}'
          distribution: 'temurin'
      - run: chmod +x ./gradlew
      - run: ./gradlew build
      - uses: actions/upload-artifact@v4
        with:
          name: Artifacts
          path: build/libs/
"""


def _mixin_config(package: str, java: int, key: str, names: list[str]) -> str:
    return json.dumps({
        "required": True,
        "package": package,
        "compatibilityLevel": f"JAVA_{java}",
        key: names,
        "injectors": {"defaultRequire": 1},
        "overwrites": {"requireAnnotations": True},
    }, indent="\t") + "\n"


SERVER_MIXIN = """package {pkg};

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftServer.class)
public class ExampleMixin {{
\t@Inject(at = @At("HEAD"), method = "loadLevel")
\tprivate void {mod}$onLoadLevel(CallbackInfo info) {{
\t\t// Runs at the start of MinecraftServer.loadLevel() on both physical sides.
\t}}
}}
"""

CLIENT_MIXIN = """package {pkg};

import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Minecraft.class)
public class ExampleClientMixin {{
\t@Inject(at = @At("HEAD"), method = "run")
\tprivate void {mod}$onRun(CallbackInfo info) {{
\t\t// Client-only: this config is registered with environment "client".
\t}}
}}
"""


def _fabric_files(req: dict[str, Any], tc: dict[str, Any]) -> dict[str, str]:
    java = int(tc["java"]["value"])
    mod_id, pkg = req["mod_id"], req["package"]
    cls = class_name_for(mod_id)
    pkg_path = pkg.replace(".", "/")
    unobf = tc["unobfuscated"]
    mod_conf = "implementation" if unobf else "modImplementation"
    mappings_line = ""
    if tc["mappings"] == "mojmap":
        mappings_line = "\tmappings loom.officialMojangMappings()\n"
    elif tc["mappings"] == "yarn":
        mappings_line = f"\tmappings \"net.fabricmc:yarn:{tc['yarn']['value']}:v2\"\n"
    fabric_api = tc["fabric_api"]["value"]
    api_line = f"\t{mod_conf} \"net.fabricmc.fabric-api:fabric-api:${{project.fabric_api_version}}\"\n" if fabric_api else ""
    files: dict[str, str] = {
        "settings.gradle": (
            "pluginManagement {\n\trepositories {\n"
            "\t\tmaven {\n\t\t\tname = 'Fabric'\n\t\t\turl = 'https://maven.fabricmc.net/'\n\t\t}\n"
            "\t\tmavenCentral()\n\t\tgradlePluginPortal()\n\t}\n}\n\n"
            f"rootProject.name = '{mod_id}'\n"
        ),
        "gradle.properties": (
            "org.gradle.jvmargs=-Xmx1G\norg.gradle.parallel=true\norg.gradle.configuration-cache=true\n\n"
            f"# Resolved {tc['pinned_snapshot_date'] if tc['resolution'] != 'live' else 'live'} by minecraftkit; "
            "check https://fabricmc.net/develop before release\n"
            f"minecraft_version={req['mc_version']}\n"
            f"loader_version={tc['fabric_loader']['value']}\n"
            f"loom_version={tc['loom']['value']}\n\n"
            f"version={req['mod_version']}\ngroup={pkg}\n"
            + (f"\nfabric_api_version={fabric_api}\n" if fabric_api else "")
        ),
        "build.gradle": (
            f"plugins {{\n\tid '{tc['loom_plugin_id']}' version \"${{loom_version}}\"\n\tid 'maven-publish'\n}}\n\n"
            "loom {\n\tsplitEnvironmentSourceSets()\n\n"
            f"\tmods {{\n\t\t\"{mod_id}\" {{\n\t\t\tsourceSet sourceSets.main\n\t\t\tsourceSet sourceSets.client\n\t\t}}\n\t}}\n}}\n\n"
            "dependencies {\n"
            "\tminecraft \"com.mojang:minecraft:${project.minecraft_version}\"\n"
            f"{mappings_line}"
            f"\t{mod_conf} \"net.fabricmc:fabric-loader:${{project.loader_version}}\"\n"
            f"{api_line}}}\n\n"
            "processResources {\n\tdef version = project.version\n\tinputs.property \"version\", version\n\n"
            "\tfilesMatching(\"fabric.mod.json\") {\n\t\texpand \"version\": version\n\t}\n}\n\n"
            f"tasks.withType(JavaCompile).configureEach {{\n\tit.options.release = {java}\n}}\n\n"
            f"java {{\n\twithSourcesJar()\n\tsourceCompatibility = JavaVersion.VERSION_{java}\n"
            f"\ttargetCompatibility = JavaVersion.VERSION_{java}\n}}\n\n"
            "publishing {\n\tpublications {\n\t\tcreate(\"mavenJava\", MavenPublication) {\n"
            "\t\t\tfrom components.java\n\t\t}\n\t}\n}\n"
        ),
        "gradle/wrapper/gradle-wrapper.properties": _wrapper_properties(tc["gradle"]["value"]),
        ".gitignore": GITIGNORE,
        ".github/workflows/build.yml": _workflow(java),
        f"src/main/java/{pkg_path}/{cls}.java": (
            f"package {pkg};\n\nimport net.fabricmc.api.ModInitializer;\n"
            "import org.slf4j.Logger;\nimport org.slf4j.LoggerFactory;\n\n"
            f"public class {cls} implements ModInitializer {{\n"
            f"\tpublic static final String MOD_ID = \"{mod_id}\";\n"
            "\tpublic static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);\n\n"
            "\t@Override\n\tpublic void onInitialize() {\n"
            "\t\t// Common entrypoint: runs on the client and the dedicated server. Never touch net.minecraft.client here.\n"
            f"\t\tLOGGER.info(\"{req['mod_name']} initialised\");\n\t}}\n}}\n"
        ),
        f"src/client/java/{pkg_path}/client/{cls}Client.java": (
            f"package {pkg}.client;\n\nimport net.fabricmc.api.ClientModInitializer;\n\n"
            f"public class {cls}Client implements ClientModInitializer {{\n"
            "\t@Override\n\tpublic void onInitializeClient() {\n"
            "\t\t// Client-only entrypoint (src/client source set): rendering, key binds, screens.\n\t}\n}\n"
        ),
    }
    depends: dict[str, str] = {
        "fabricloader": f">={tc['fabric_loader']['value']}",
        "minecraft": f"~{req['mc_version']}",
        "java": f">={java}",
    }
    if fabric_api:
        depends["fabric-api"] = "*"
    metadata: dict[str, Any] = {
        "schemaVersion": 1,
        "id": mod_id,
        "version": "${version}",
        "name": req["mod_name"],
        "description": "",
        "authors": [req["author"]],
        "license": req["license"],
        "environment": "*",
        "entrypoints": {"main": [f"{pkg}.{cls}"], "client": [f"{pkg}.client.{cls}Client"]},
        "depends": depends,
    }
    if req["include_mixins"]:
        metadata["mixins"] = [f"{mod_id}.mixins.json", {"config": f"{mod_id}.client.mixins.json", "environment": "client"}]
        mod_token = mod_id.replace("-", "_")
        files[f"src/main/resources/{mod_id}.mixins.json"] = _mixin_config(f"{pkg}.mixin", java, "mixins", ["ExampleMixin"])
        files[f"src/client/resources/{mod_id}.client.mixins.json"] = _mixin_config(
            f"{pkg}.client.mixin", java, "client", ["ExampleClientMixin"])
        files[f"src/main/java/{pkg_path}/mixin/ExampleMixin.java"] = SERVER_MIXIN.format(pkg=f"{pkg}.mixin", mod=mod_token)
        files[f"src/client/java/{pkg_path}/client/mixin/ExampleClientMixin.java"] = CLIENT_MIXIN.format(
            pkg=f"{pkg}.client.mixin", mod=mod_token)
    files["src/main/resources/fabric.mod.json"] = json.dumps(metadata, indent="\t") + "\n"
    return files


def _neoforge_files(req: dict[str, Any], tc: dict[str, Any]) -> dict[str, str]:
    java = int(tc["java"]["value"])
    mod_id, pkg = req["mod_id"], req["package"]
    cls = class_name_for(mod_id)
    pkg_path = pkg.replace(".", "/")
    mc = req["mc_version"]
    parchment = tc.get("parchment", {}).get("value") if tc["mappings"] == "parchment" else None
    parchment_block = (
        "\n    parchment {\n        mappingsVersion = project.parchment_mappings_version\n"
        "        minecraftVersion = project.parchment_minecraft_version\n    }\n" if parchment else ""
    )
    mixins_toml = f'\n[[mixins]]\nconfig="{mod_id}.mixins.json"\n' if req["include_mixins"] else ""
    files: dict[str, str] = {
        "settings.gradle": (
            "pluginManagement {\n    repositories {\n        gradlePluginPortal()\n    }\n}\n\n"
            "plugins {\n    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'\n}\n\n"
            f"rootProject.name = '{mod_id}'\n"
        ),
        "gradle.properties": (
            "org.gradle.jvmargs=-Xmx1G\norg.gradle.daemon=true\norg.gradle.parallel=true\n"
            "org.gradle.caching=true\norg.gradle.configuration-cache=true\n\n"
            + (f"parchment_minecraft_version={mc}\nparchment_mappings_version={parchment}\n" if parchment else "")
            + f"minecraft_version={mc}\nminecraft_version_range=[{mc}]\n"
            f"neo_version={tc['neoforge']['value']}\n\n"
            f"mod_id={mod_id}\nmod_name={req['mod_name']}\nmod_license={req['license']}\n"
            f"mod_version={req['mod_version']}\nmod_group_id={pkg}\nmod_authors={req['author']}\n"
        ),
        "build.gradle": (
            "plugins {\n    id 'java-library'\n    id 'maven-publish'\n"
            f"    id 'net.neoforged.moddev' version '{tc['moddevgradle']['value']}'\n}}\n\n"
            "version = mod_version\ngroup = mod_group_id\n\n"
            "base {\n    archivesName = mod_id\n}\n\n"
            f"java.toolchain.languageVersion = JavaLanguageVersion.of({java})\n\n"
            "neoForge {\n    version = project.neo_version\n"
            f"{parchment_block}\n"
            "    runs {\n        client {\n            client()\n        }\n"
            "        server {\n            server()\n            programArgument '--nogui'\n        }\n    }\n\n"
            "    mods {\n        \"${mod_id}\" {\n            sourceSet(sourceSets.main)\n        }\n    }\n}\n\n"
            "var generateModMetadata = tasks.register('generateModMetadata', ProcessResources) {\n"
            "    var replaceProperties = [\n"
            "            minecraft_version_range: minecraft_version_range,\n"
            "            neo_version            : neo_version,\n"
            "            mod_id                 : mod_id,\n"
            "            mod_name               : mod_name,\n"
            "            mod_license            : mod_license,\n"
            "            mod_version            : mod_version,\n"
            "            mod_authors            : mod_authors,\n"
            "    ]\n    inputs.properties replaceProperties\n    expand replaceProperties\n"
            "    from 'src/main/templates'\n    into 'build/generated/sources/modMetadata'\n}\n"
            "sourceSets.main.resources.srcDir generateModMetadata\n"
            "neoForge.ideSyncTask generateModMetadata\n\n"
            "tasks.withType(JavaCompile).configureEach {\n    options.encoding = 'UTF-8'\n}\n"
        ),
        "gradle/wrapper/gradle-wrapper.properties": _wrapper_properties(tc["gradle"]["value"]),
        ".gitignore": GITIGNORE,
        ".github/workflows/build.yml": _workflow(java),
        "src/main/templates/META-INF/neoforge.mods.toml": (
            'license="${mod_license}"\n\n[[mods]]\nmodId="${mod_id}"\nversion="${mod_version}"\n'
            'displayName="${mod_name}"\nauthors="${mod_authors}"\ndescription=\'\'\'\n\'\'\'\n'
            f"{mixins_toml}\n"
            '[[dependencies.${mod_id}]]\n    modId="neoforge"\n    type="required"\n'
            '    versionRange="[${neo_version},)"\n    ordering="NONE"\n    side="BOTH"\n\n'
            '[[dependencies.${mod_id}]]\n    modId="minecraft"\n    type="required"\n'
            '    versionRange="${minecraft_version_range}"\n    ordering="NONE"\n    side="BOTH"\n'
        ),
        f"src/main/java/{pkg_path}/{cls}.java": (
            f"package {pkg};\n\nimport com.mojang.logging.LogUtils;\n"
            "import net.neoforged.bus.api.IEventBus;\nimport net.neoforged.fml.ModContainer;\n"
            "import net.neoforged.fml.common.Mod;\nimport org.slf4j.Logger;\n\n"
            f"@Mod({cls}.MOD_ID)\npublic class {cls} {{\n"
            f"    public static final String MOD_ID = \"{mod_id}\";\n"
            "    public static final Logger LOGGER = LogUtils.getLogger();\n\n"
            f"    public {cls}(IEventBus modEventBus, ModContainer modContainer) {{\n"
            "        // Common entrypoint: loaded on both physical sides. Never touch net.minecraft.client here.\n"
            f"        LOGGER.info(\"{req['mod_name']} initialised\");\n    }}\n}}\n"
        ),
        f"src/main/java/{pkg_path}/client/{cls}Client.java": (
            f"package {pkg}.client;\n\nimport {pkg}.{cls};\n"
            "import net.neoforged.api.distmarker.Dist;\nimport net.neoforged.fml.ModContainer;\n"
            "import net.neoforged.fml.common.Mod;\n\n"
            "// Loaded only on the physical client, so client classes are safe to reference here.\n"
            f"@Mod(value = {cls}.MOD_ID, dist = Dist.CLIENT)\npublic class {cls}Client {{\n"
            f"    public {cls}Client(ModContainer container) {{\n"
            f"        {cls}.LOGGER.info(\"client setup for {{}}\", container.getModId());\n    }}\n}}\n"
        ),
    }
    if req["include_mixins"]:
        files[f"src/main/resources/{mod_id}.mixins.json"] = json.dumps({
            "required": True,
            "package": f"{pkg}.mixin",
            "compatibilityLevel": f"JAVA_{java}",
            "mixins": ["ExampleMixin"],
            "client": [],
            "injectors": {"defaultRequire": 1},
            "overwrites": {"requireAnnotations": True},
        }, indent=4) + "\n"
        files[f"src/main/java/{pkg_path}/mixin/ExampleMixin.java"] = SERVER_MIXIN.format(
            pkg=f"{pkg}.mixin", mod=mod_id).replace("\t", "    ")
    return files


def generate_scaffold(args: dict[str, Any], *, resolver: toolchain.ToolchainResolver | None = None) -> dict[str, Any]:
    """Return {'toolchain', 'files', 'next_steps'} for a validated scaffold request."""
    req = validate_request(args)
    tc = toolchain.resolve_toolchain(req["loader"], req["mc_version"], mappings=req["mappings"], resolver=resolver)
    files = _fabric_files(req, tc) if req["loader"] == "fabric" else _neoforge_files(req, tc)
    java = tc["java"]["value"]
    steps = [
        f"Install JDK {java} and point Gradle at it (Gradle must itself run on Java {java} for Minecraft "
        f"{'26.1+, per the Fabric 26.1 announcement' if tc['unobfuscated'] else req['mc_version']}).",
        f"Add the wrapper scripts: run `gradle wrapper --gradle-version {tc['gradle']['value']}` in a scratch "
        "folder containing only an empty settings.gradle, then copy gradlew, gradlew.bat and gradle/wrapper/gradle-wrapper.jar in (running it inside the "
        "project fails when your local Gradle is older than the Loom/MDG plugin requires), or copy them from the "
        "official template. gradle-wrapper.properties is already generated.",
        "Run `./gradlew build`; the mod jar lands in build/libs/.",
        "Inspect the built jar with mc_mod_inspect_jar before publishing.",
    ]
    if tc["resolution"] != "live":
        steps.insert(0, f"Some versions came from the pinned {tc['pinned_snapshot_date']} snapshot "
                        "(network lookup failed); re-run online before release.")
    return {"request": req, "toolchain": tc, "files": files, "next_steps": steps}


def write_scaffold(output_dir: str | Path, files: dict[str, str], *, overwrite: bool = False) -> list[str]:
    """Write files under ``output_dir``; refuses path escapes and, unless ``overwrite``, existing files."""
    root = Path(output_dir).expanduser().resolve()
    targets: list[tuple[Path, str]] = []
    for rel, content in files.items():
        target = (root / rel).resolve()
        if root != target and root not in target.parents:
            raise ValueError(f"Refusing to write outside the output directory: {rel}")
        if target.exists() and not overwrite:
            raise FileExistsError(f"{target} already exists; pass overwrite=true to replace generated files.")
        targets.append((target, content))
    written = []
    for target, content in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        written.append(str(target))
    return written
