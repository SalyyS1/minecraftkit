"""Build the "Real output" showcases on web/docs.html by running the kit's own MCP tools.

Every showcase is produced through the same JSON-RPC ``tools/call`` path an AI client uses. Outputs
are trimmed (cuts are marked with "…"), machine paths are replaced with placeholders such as
``<tmp>``, and each record stores the kit version, the generation date and a reproduce command.

Usage:
    python scripts/build_docs_showcases.py run [--only ID ...] [--aseprite PATH]
        [--mod-jar PATH] [--minecraft-jar PATH]
    python scripts/build_docs_showcases.py render     # re-render docs.html from the stored data
    python scripts/build_docs_showcases.py check      # fail if docs.html or the data are stale/invalid

Nothing here contacts a Minecraft server, a hosting panel or an SFTP host. The mods showcase reads
version metadata from the official Fabric/Mojang endpoints (marked "live" or "pinned" in the output).
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import docs_showcase_support as support  # noqa: E402

SAIGON = timezone(timedelta(hours=7), "Asia/Saigon")
SHOWCASE_IDS = ("bot-qa", "hosting", "diagnostics", "plugin-apis", "packs", "aseprite", "custom-content", "mods", "skills")

SAMPLE_CRASH_REPORT = """---- Minecraft Crash Report ----
// Sample input written for the docs page.
Time: 2026-12-04 09:12:44
Description: Ticking entity

java.lang.NullPointerException: Cannot invoke "net.minecraft.world.entity.ai.goal.Goal.tick()" because "goal" is null
    at net.minecraft.world.entity.ai.goal.GoalSelector.tick(GoalSelector.java:120)
    at net.minecraft.world.entity.Mob.serverAiStep(Mob.java:812)
    at net.minecraft.world.entity.LivingEntity.aiStep(LivingEntity.java:3100)

-- Entity being ticked --
Details:
    Entity Type: minecraft:zombie (net.minecraft.world.entity.monster.Zombie)
    Entity ID: 5521
    Entity Name: Dungeon Guard
    Entity's Exact location: 312.50, 64.00, -88.50
    Entity's Block location: World: (312,64,-89)

-- System Details --
Details:
    Minecraft Version: 26.3
    Paper: true
"""

BROKEN_ITEM_STACK = {
    "id": "minecraft:diamond_sword",
    "Count": 1,
    "tag": "{Legacy:1b}",
    "components": {
        "minecraft:hide_tooltip": {},
        "minecraft:custom_model_data": 1001,
        "minecraft:unbreakable": {"show_in_tooltip": False},
        "minecraft:max_damage": 500,
        "minecraft:max_stack_size": 64,
    },
}


class ToolRunner:
    """Calls MCP tools in-process through ``handle_message`` (the real JSON-RPC path)."""

    def __init__(self, root: Path) -> None:
        import mcp_server

        self.server = mcp_server.MinecraftKitMcpServer(root=root)
        self._next_id = 0

    def call(self, tool: str, arguments: dict[str, Any]) -> tuple[Any, list[bytes]]:
        self._next_id += 1
        request = {"jsonrpc": "2.0", "id": self._next_id, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
        response = json.loads(self.server.handle_message(json.dumps(request)) or "{}")
        if "error" in response:
            raise RuntimeError(f"{tool} JSON-RPC error: {response['error']}")
        result = response["result"]
        texts = [block["text"] for block in result["content"] if block["type"] == "text"]
        images = [base64.b64decode(block["data"]) for block in result["content"] if block["type"] == "image"]
        if result.get("isError"):
            raise RuntimeError(f"{tool} returned an error: {texts[0][:400] if texts else ''}")
        payload: Any = texts[0] if texts else ""
        try:
            payload = json.loads(payload)
        except (TypeError, ValueError):
            pass
        return payload, images


class Context:
    def __init__(self, root: Path, tmp: Path, args: argparse.Namespace, redactor: support.Redactor) -> None:
        self.root = root
        self.tmp = tmp
        self.args = args
        self.redact = redactor
        self.tools = ToolRunner(root)
        self.exported_pack: Path | None = None

    def step(self, label_en: str, label_vi: str, tool: str, arguments: dict[str, Any], shape: Callable[[Any], Any] | None = None,
             *, max_lines: int = support.MAX_OUTPUT_LINES, max_list: int = support.MAX_LIST) -> tuple[dict[str, Any], Any, list[bytes]]:
        payload, images = self.tools.call(tool, arguments)
        shaped = shape(payload) if shape else payload
        value = shaped if isinstance(shaped, str) else support.trim_value(shaped, max_list=max_list)
        text, trimmed = support.format_output(value, max_lines=max_lines)
        record = {
            "label": {"en": label_en, "vi": label_vi},
            "call": self.redact(support.format_call(tool, arguments)),
            "output": self.redact(text),
            "trimmed": trimmed,
        }
        return record, payload, images


def write_webp(root: Path, name: str, png: bytes, max_width: int = 640) -> tuple[str, int, int]:
    """Convert a PNG produced by a tool into a lossless .webp under web/assets/docs/."""
    from PIL import Image  # Pillow is only needed when regenerating images.

    image = Image.open(io.BytesIO(png))
    image.load()
    if image.width > max_width:
        height = round(image.height * max_width / image.width)
        image = image.resize((max_width, height), Image.NEAREST)
    target = root / support.IMAGE_DIRECTORY / f"{name}.webp"
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "WEBP", lossless=True, method=6)
    return f"assets/docs/{name}.webp", image.width, image.height


def tree(directory: Path) -> str:
    """List files under ``directory`` relative to it, one per line."""
    return "\n".join(sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()))


# --- Showcases -----------------------------------------------------------------------------


def showcase_bot_qa(ctx: Context) -> dict[str, Any]:
    stages = [
        {"name": "Join", "action": "join"},
        {"name": "Auto register", "action": "auth"},
        {"name": "Open shop", "action": "command", "command": "/shop",
         "mock_gui": {"title": "RPG Shop", "slots": [{"slot": 13, "name": "Iron Sword", "count": 1}]}},
        {"name": "Shop GUI is open", "action": "assert_gui", "title_pattern": "RPG Shop", "min_populated_slots": 1},
        {"name": "TPS at least 19", "action": "assert_tps", "min_tps": 19.0},
        {"name": "Snapshot", "action": "capture"},
    ]
    arguments = {
        "host": "127.0.0.1", "port": 25565, "username": "DocsBot", "password": "ExamplePass123", "mode": "simulate",
        "initial_state": {"chat": ["[AuthMe] Please register: /register <password> <password>"],
                          "scoreboard": {"title": "RPG Hub", "lines": ["Rank: Warrior"]}, "tps": 19.8},
        "stages": stages, "capture_snapshot": True,
    }

    def shape(payload: dict[str, Any]) -> dict[str, Any]:
        state = payload.get("state", {})
        return {
            "execution_backend": payload.get("execution_backend"),
            "summary": payload.get("summary"),
            "chat": state.get("chat"),
            "stages": [{"name": s.get("name"), "passed": s.get("passed"), "detail": s.get("detail")} for s in state.get("stages", [])],
        }

    step, _, images = ctx.step("Run six stages in simulate mode", "Chạy sáu bước ở chế độ simulate", "mc_bot_run_stages", arguments, shape)
    image_records = []
    if images:
        src, width, height = write_webp(ctx.root, "bot-qa-snapshot", images[0])
        image_records.append({"src": src, "width": width, "height": height,
                              "alt": {"en": "Bot snapshot card rendered by the kit", "vi": "Ảnh trạng thái bot do kit vẽ"},
                              "caption": {"en": "The PNG card the tool returned to the chat (converted to WebP).",
                                          "vi": "Ảnh PNG công cụ trả về khung chat (đã chuyển sang WebP)."}})
    return {
        "kind": "simulation",
        "title": {"en": "a scripted bot run", "vi": "một lượt chạy bot theo kịch bản"},
        "note": {
            "en": "Simulation: no server was contacted. The chat prompt, GUI contents and TPS are inputs given in initial_state and mock_gui. "
                  "What is real is the stage runner, the auth-prompt detection, the password redaction and the PNG renderer. "
                  "A live run needs a repository clone (see Live bots above).",
            "vi": "Mô phỏng: không kết nối server nào. Dòng chat, nội dung GUI và TPS là dữ liệu đầu vào khai trong initial_state và mock_gui. "
                  "Phần chạy thật là bộ chạy các bước, nhận diện lời nhắc đăng nhập, che mật khẩu và vẽ ảnh PNG. "
                  "Muốn chạy với server thật cần bản clone của repo (xem mục Bot vào server thật ở trên).",
        },
        "steps": [step],
        "images": image_records,
    }


def showcase_hosting(ctx: Context) -> dict[str, Any]:
    vault = ctx.tmp / "vault" / "profiles.json"
    fields = {"sftp_host": "sftp.example.net", "sftp_port": 2022, "sftp_username": "srv_demo",
              "sftp_password": "env:MCKIT_SFTP_PASSWORD", "api_key": "ptlc_inline_demo_key"}
    save, _, _ = ctx.step("Save a profile (one inline secret, one env: reference)", "Lưu profile (một secret ghi thẳng, một tham chiếu env:)",
                          "mc_ops_profile_vault", {"action": "save", "name": "staging", "vault_path": str(vault), "fields": fields})
    get, _, _ = ctx.step("Read it back", "Đọc lại profile", "mc_ops_profile_vault",
                         {"action": "get", "name": "staging", "vault_path": str(vault)})
    deploy, _, _ = ctx.step(
        "Plan a jar deploy (dry run, nothing is sent)", "Lên kế hoạch đẩy jar (dry run, không gửi gì)", "mc_sftp_operations",
        {"host": "sftp.example.net", "port": 2022, "username": "srv_demo", "operation": "deploy_jar",
         "local_path": "build/libs/MyPlugin.jar", "remote_path": "/plugins/MyPlugin.jar", "dry_run": True},
        lambda p: support.pick(p, ["dry_run", "target", "operation", "safety_checks", "atomic_deploy_steps"]),
    )
    return {
        "kind": "real",
        "title": {"en": "profile vault and an SFTP deploy plan", "vi": "kho profile và kế hoạch deploy qua SFTP"},
        "note": {
            "en": "Run against a throwaway vault file in a temp folder and the reserved host sftp.example.net with dry_run on, so no connection was made. "
                  "The inline api_key comes back masked; the env: reference is kept as a reference.",
            "vi": "Chạy với file vault tạm trong thư mục tạm và host dành riêng sftp.example.net ở chế độ dry run, nên không có kết nối nào. "
                  "api_key ghi thẳng bị che khi đọc lại; tham chiếu env: được giữ nguyên là tham chiếu.",
        },
        "steps": [save, get, deploy],
    }


def showcase_diagnostics(ctx: Context) -> dict[str, Any]:
    step, _, _ = ctx.step(
        "Diagnose a crash report", "Chẩn đoán một crash report", "mc_diagnose_crash_report",
        {"crash_report": SAMPLE_CRASH_REPORT, "server_flavor": "paper"},
        lambda p: support.pick(p, ["status", "root_cause_category", "offending_component", "summary", "remediation_steps"]),
    )
    return {
        "kind": "real",
        "title": {"en": "crash report triage", "vi": "phân loại crash report"},
        "note": {
            "en": "The crash report is a short sample written for this page (shown in the call). The diagnosis is the tool's real output.",
            "vi": "Crash report là mẫu ngắn viết cho trang này (có trong lời gọi). Phần chẩn đoán là kết quả thật của công cụ.",
        },
        "steps": [step],
    }


def showcase_plugin_apis(ctx: Context) -> dict[str, Any]:
    def shape(payload: dict[str, Any]) -> dict[str, Any]:
        return {"total": payload.get("total"), "results": [
            support.pick(r, ["plugin", "owner", "name", "kind", "return_type", "catalog"]) for r in payload.get("results", [])]}

    ecosystem, _, _ = ctx.step("Ecosystem catalog: WorldGuard", "Bộ hệ sinh thái: WorldGuard", "mc_search_api",
                               {"terms": "getRegionContainer", "plugin": "WorldGuard", "catalog": "ecosystem", "limit": 3}, shape)
    rpg, _, _ = ctx.step("RPG catalog: ModelEngine", "Bộ RPG: ModelEngine", "mc_search_api",
                         {"terms": "getActiveModel", "catalog": "rpg", "limit": 3}, shape)
    return {
        "kind": "real",
        "title": {"en": "two catalog lookups", "vi": "hai lần tra cứu catalog"},
        "note": {"en": "Offline lookups against the catalogs shipped in the kit.", "vi": "Tra cứu offline trên các catalog có sẵn trong kit."},
        "steps": [ecosystem, rpg],
    }


def showcase_packs(ctx: Context) -> dict[str, Any]:
    step, _, _ = ctx.step(
        "Validate an item stack for 26.3", "Kiểm tra một item stack cho 26.3", "mc_validate_item_components",
        {"payload": BROKEN_ITEM_STACK, "target_version": "26.3"},
    )
    return {
        "kind": "real",
        "title": {"en": "item component validation", "vi": "kiểm tra item component"},
        "note": {"en": "The item stack is a deliberately outdated sample. The findings are the tool's real output.",
                 "vi": "Item stack là mẫu cố tình viết theo kiểu cũ. Các lỗi tìm được là kết quả thật của công cụ."},
        "steps": [step],
    }


def showcase_aseprite(ctx: Context) -> dict[str, Any]:
    binary = ctx.args.aseprite or os.environ.get("ASEPRITE_PATH", "")
    if not binary:
        raise RuntimeError("aseprite showcase needs --aseprite PATH or ASEPRITE_PATH")
    ctx.redact.add(binary, "<aseprite>")
    spec = json.loads((ctx.root / "tests/fixtures/aseprite/ruby_gem_spec.json").read_text(encoding="utf-8"))
    art = ctx.tmp / "art" / "ruby.aseprite"
    pack = ctx.tmp / "pack"
    # The spec is long; call with the real object but show a short reference in the call text.
    payload, images = ctx.tools.call("mc_aseprite_draw_sprite", {"spec": spec, "output": str(art), "preview_scale": 12, "aseprite_binary": binary})
    draw_text, draw_trimmed = support.format_output(support.trim_value(payload))
    draw = {
        "label": {"en": "Draw the sprite from a JSON spec", "vi": "Vẽ sprite từ spec JSON"},
        "call": ctx.redact(support.format_call("mc_aseprite_draw_sprite", {
            "spec": "(contents of tests/fixtures/aseprite/ruby_gem_spec.json)", "output": str(art), "preview_scale": 12, "aseprite_binary": binary})),
        "output": ctx.redact(draw_text),
        "trimmed": draw_trimmed,
    }
    export, _, _ = ctx.step(
        "Export it as an item into a pack folder", "Xuất thành item vào thư mục pack", "mc_aseprite_export_pack_asset",
        {"kind": "item", "pack_dir": str(pack), "namespace": "docs_demo", "name": "ruby", "source": str(art),
         "tag": "sparkle", "aseprite_binary": binary},
    )
    mcmeta = pack / "assets/docs_demo/textures/item/ruby.png.mcmeta"
    files = {
        "label": {"en": "Files written (pack tree) and the generated .mcmeta", "vi": "Các file đã ghi (cây thư mục pack) và file .mcmeta sinh ra"},
        "call": "(directory listing of <tmp>/pack after the export)",
        "output": tree(pack) + "\n\n# assets/docs_demo/textures/item/ruby.png.mcmeta\n" + mcmeta.read_text(encoding="utf-8").strip(),
        "trimmed": False,
    }
    validate, _, _ = ctx.step("Validate the pack", "Kiểm tra pack", "mc_pack_validate_textures", {"pack_dir": str(pack)})
    image_records = []
    if images:
        src, width, height = write_webp(ctx.root, "aseprite-ruby-preview", images[0])
        image_records.append({"src": src, "width": width, "height": height,
                              "alt": {"en": "Ruby gem sprite preview drawn by Aseprite", "vi": "Ảnh xem trước viên hồng ngọc do Aseprite vẽ"},
                              "caption": {"en": "Preview returned by mc_aseprite_draw_sprite (upscaled, converted to WebP).",
                                          "vi": "Ảnh xem trước mc_aseprite_draw_sprite trả về (phóng to, chuyển sang WebP)."}})
    # Keep the exported pack for the custom-content showcase in the same run.
    ctx.exported_pack = pack
    return {
        "kind": "real",
        "title": {"en": "a sprite drawn and exported by Aseprite", "vi": "sprite do Aseprite vẽ và xuất"},
        "note": {"en": "Aseprite ran headless on this machine. The spec is the test fixture in the repository.",
                 "vi": "Aseprite chạy ngầm trên máy này. Spec là fixture kiểm thử có trong repo."},
        "steps": [draw, export, files, validate],
        "images": image_records,
    }


def showcase_custom_content(ctx: Context) -> dict[str, Any]:
    pack = ctx.exported_pack
    if pack is None:
        raise RuntimeError("custom-content showcase runs after the aseprite showcase in the same run (it deploys that pack)")
    server = ctx.tmp / "server"
    (server / "plugins").mkdir(parents=True, exist_ok=True)

    def spec(display_name: str) -> dict[str, Any]:
        return {"pack": {"name": "docs_demo_gear", "namespace": "docs_demo"},
                "items": [{"id": "ruby", "display_name": display_name, "texture": "docs_demo:item/ruby", "lore": ["<!i><gray>Shiny"]}]}

    def base(display_name: str) -> dict[str, Any]:
        return {"spec": spec(display_name), "pack_dir": str(pack), "platforms": ["nexo", "craftengine"],
                "target": "local", "server_root": str(server)}

    def shape_first_plan(payload: dict[str, Any]) -> Any:
        return {"dry_run": payload.get("dry_run"), "counts": payload.get("counts"),
                "plan": [f"{entry.get('status')}  {entry.get('path')}" for entry in payload.get("plan", [])]}

    def shape_apply(payload: dict[str, Any]) -> Any:
        return support.pick(payload, ["backup_id", "counts", "written", "skipped"])

    def shape_diff_plan(payload: dict[str, Any]) -> Any:
        changed = [entry for entry in payload.get("plan", []) if entry.get("status") == "changed"]
        lines = [f"counts: {json.dumps(payload.get('counts'))}"]
        for entry in changed:
            diff = entry.get("diff", "")
            diff_lines = [str(line).rstrip("\n") for line in diff] if isinstance(diff, list) else str(diff).rstrip().split("\n")
            lines += [""] + diff_lines
        return "\n".join(lines)

    first, _, _ = ctx.step("1. Plan against an empty server folder (writes nothing)", "1. Plan với thư mục server trống (không ghi gì)",
                           "mc_pack_deploy_custom_content", {"action": "plan", **base("<red>Ruby")}, shape_first_plan, max_list=20)
    applied, _, _ = ctx.step("2. Apply (backs up, then writes)", "2. Apply (sao lưu rồi mới ghi)",
                             "mc_pack_deploy_custom_content", {"action": "apply", **base("<red>Ruby")}, shape_apply)
    second, _, _ = ctx.step("3. Rename the item and plan again: only the changed lines show up", "3. Đổi tên item rồi plan lại: chỉ hiện các dòng thay đổi",
                            "mc_pack_deploy_custom_content", {"action": "plan", **base("<gold>Ruby of Embers")}, shape_diff_plan)
    payload, _ = ctx.tools.call("mc_pack_deploy_custom_content", {"action": "generate", **base("<gold>Ruby of Embers")})
    yaml_files = payload.get("configs", {}) if isinstance(payload, dict) else {}
    if not yaml_files:
        raise RuntimeError("mc_pack_deploy_custom_content generate returned no configs")
    generated_text, generated_trimmed = support.format_output(
        "\n".join(f"# {path}\n{text.strip()}\n" for path, text in sorted(yaml_files.items())), max_lines=60)
    generated = {
        "label": {"en": "4. The generated YAML (action: generate)", "vi": "4. YAML được sinh ra (action: generate)"},
        "call": ctx.redact(support.format_call("mc_pack_deploy_custom_content", {"action": "generate", **base("<gold>Ruby of Embers")})),
        "output": ctx.redact(generated_text),
        "trimmed": generated_trimmed,
    }
    return {
        "kind": "real",
        "title": {"en": "plan, apply and a diff for Nexo and CraftEngine", "vi": "plan, apply và diff cho Nexo và CraftEngine"},
        "note": {"en": "The pack is the one exported in the Aseprite showcase. The server is an empty temp folder, so apply wrote to disk only there.",
                 "vi": "Pack là pack vừa xuất ở phần Aseprite. Server là một thư mục tạm trống, nên apply chỉ ghi vào đó."},
        "steps": [first, applied, second, generated],
    }


def showcase_mods(ctx: Context) -> dict[str, Any]:
    resolve, _, _ = ctx.step("Resolve the Fabric toolchain for 26.3", "Tra toolchain Fabric cho 26.3", "mc_mod_resolve_toolchain",
                             {"loader": "fabric", "mc_version": "26.3"},
                             lambda p: {key: (value if not isinstance(value, dict) else support.pick(value, ["value", "source"]))
                                        for key, value in p.items()})

    def shape_scaffold(payload: dict[str, Any]) -> dict[str, Any]:
        return {"files": sorted(payload.get("files", {})), **support.pick(payload, ["next_steps"])}

    scaffold, _, _ = ctx.step("Generate a scaffold (in memory, no output_dir)", "Tạo khung dự án (trong bộ nhớ, không có output_dir)",
                              "mc_mod_generate_scaffold", {"loader": "fabric", "mc_version": "26.3", "mod_id": "docs_demo"}, shape_scaffold,
                              max_list=20)
    steps = [resolve, scaffold]
    note_en = "Version values are fetched from the official endpoints; each one says live or pinned."
    note_vi = "Các phiên bản được lấy từ nguồn chính thức; mỗi giá trị ghi rõ live hay pinned."
    if ctx.args.mod_jar:
        jar = Path(ctx.args.mod_jar).resolve()
        ctx.redact.add(jar.parent.as_posix(), "build/libs")
        arguments: dict[str, Any] = {"jar_path": jar.as_posix()}
        if ctx.args.minecraft_jar:
            minecraft_jar = Path(ctx.args.minecraft_jar).resolve()
            ctx.redact.add(minecraft_jar.parent.as_posix(), "<minecraft>")
            arguments["minecraft_jar"] = minecraft_jar.as_posix()
        inspect, _, _ = ctx.step("Inspect a jar built from that kind of scaffold", "Kiểm tra jar build từ khung dự án như vậy",
                                 "mc_mod_inspect_jar", arguments)
        steps.append(inspect)
        note_en += (" The inspected jar was built with ./gradlew build (Temurin 25) from a 26.3 Fabric scaffold generated by the kit;"
                    " the check ran against the official 26.3 client.jar.")
        note_vi += (" File jar được kiểm tra build bằng ./gradlew build (Temurin 25) từ khung dự án Fabric 26.3 do kit tạo;"
                    " phần kiểm tra mixin chạy với client.jar 26.3 chính thức.")
    return {"kind": "real", "title": {"en": "toolchain, scaffold and jar check", "vi": "toolchain, khung dự án và kiểm tra jar"},
            "note": {"en": note_en, "vi": note_vi}, "steps": steps}


def showcase_skills(ctx: Context) -> dict[str, Any]:
    step, _, _ = ctx.step("Ask which skill fits a task", "Hỏi kỹ năng nào hợp với việc cần làm", "mc_route_skill",
                          {"task": "Make my RPG dungeon teleport work on Folia"},
                          lambda p: support.pick(p, ["task", "primary_route", "secondary_routes", "recommended_references"]))
    return {"kind": "real", "title": {"en": "skill routing", "vi": "chọn kỹ năng"},
            "note": {"en": "Routing is offline keyword and signal matching over the 14 routes.",
                     "vi": "Việc chọn kỹ năng chạy offline, dựa trên từ khóa và tín hiệu của 14 tuyến."},
            "steps": [step]}


BUILDERS: dict[str, Callable[[Context], dict[str, Any]]] = {
    "bot-qa": showcase_bot_qa, "hosting": showcase_hosting, "diagnostics": showcase_diagnostics,
    "plugin-apis": showcase_plugin_apis, "packs": showcase_packs, "aseprite": showcase_aseprite,
    "custom-content": showcase_custom_content, "mods": showcase_mods, "skills": showcase_skills,
}
REPRODUCE_EXTRA = {
    "aseprite": " --aseprite <path-to-aseprite>",
    "custom-content": " --aseprite <path-to-aseprite>",
    "mods": " --mod-jar <built-mod.jar> --minecraft-jar <26.3-client.jar>",
}


def kit_version(root: Path) -> str:
    return str(json.loads((root / "manifest.json").read_text(encoding="utf-8"))["version"])


def run(root: Path, args: argparse.Namespace) -> int:
    selected = list(args.only or SHOWCASE_IDS)
    if "custom-content" in selected and "aseprite" not in selected:
        selected.insert(selected.index("custom-content"), "aseprite")
    selected.sort(key=SHOWCASE_IDS.index)
    data = support.load_data(root)
    existing = {entry["id"]: entry for entry in data.get("showcases", [])}
    today = datetime.now(SAIGON).date().isoformat()
    version = kit_version(root)
    tmp = Path(tempfile.mkdtemp(prefix="mckit-showcase-"))
    redactor = support.Redactor()
    redactor.add(tmp, "<tmp>")
    redactor.add(root, "<kit>")
    redactor.add(Path.home(), "~")
    try:
        ctx = Context(root, tmp, args, redactor)
        for ident in selected:
            record = BUILDERS[ident](ctx)
            record = {"id": ident, **record, "kit_version": version, "generated": today,
                      "reproduce": f"python scripts/build_docs_showcases.py run --only {ident}{REPRODUCE_EXTRA.get(ident, '')}"}
            problems = support.validate_showcase(record)
            if problems:
                raise RuntimeError("; ".join(problems))
            existing[ident] = record
            print(f"showcase {ident}: ok ({record['kind']})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    data["showcases"] = [existing[ident] for ident in SHOWCASE_IDS if ident in existing]
    data["kit_version"] = version
    support.save_data(root, data)
    return render(root)


def render(root: Path) -> int:
    page_path = root / support.PAGE_RELATIVE
    page = page_path.read_text(encoding="utf-8")
    page_path.write_text(support.render_page(page, support.load_data(root)), encoding="utf-8", newline="\n")
    return 0


def check(root: Path) -> list[str]:
    """Return problems: invalid records, missing images, or a docs.html that differs from the data."""
    data = support.load_data(root)
    problems: list[str] = []
    ids = [entry.get("id") for entry in data.get("showcases", [])]
    if sorted(ids) != sorted(SHOWCASE_IDS):
        problems.append(f"showcase ids {ids} do not match {list(SHOWCASE_IDS)}")
    for entry in data.get("showcases", []):
        problems += support.validate_showcase(entry)
        for image in entry.get("images", []):
            if not (root / "web" / image["src"]).is_file():
                problems.append(f"{entry['id']}: missing image {image['src']}")
    page = (root / support.PAGE_RELATIVE).read_text(encoding="utf-8")
    try:
        if support.render_page(page, data) != page:
            problems.append("web/docs.html showcase blocks are stale; run: python scripts/build_docs_showcases.py render")
    except ValueError as error:
        problems.append(str(error))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=SCRIPTS_DIR.parent)
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="Run the tools and refresh data, images and docs.html.")
    run_parser.add_argument("--only", nargs="+", choices=SHOWCASE_IDS)
    run_parser.add_argument("--aseprite", default="", help="Aseprite executable (or set ASEPRITE_PATH).")
    run_parser.add_argument("--mod-jar", default="", help="A built Fabric mod jar for the mods showcase.")
    run_parser.add_argument("--minecraft-jar", default="", help="Official client.jar for the mixin target check.")
    sub.add_parser("render", help="Re-render docs.html from data/docs-showcases.json.")
    sub.add_parser("check", help="Validate the data and fail if docs.html is stale.")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == "run":
        return run(root, args)
    if args.command == "render":
        return render(root)
    problems = check(root)
    for problem in problems:
        print(f"- {problem}")
    print("docs showcases:", "FAIL" if problems else "OK")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
