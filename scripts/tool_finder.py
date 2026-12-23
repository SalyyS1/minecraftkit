"""Find the tools that fit a need written in plain English or Vietnamese.

Names and descriptions say what a tool does in technical words. People write "server is lagging",
"bị văng game" or "my textures are purple", so KEYWORDS adds what they say. Accents, upper case, word
endings and small typing mistakes do not matter. No package and no network is needed.
"""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from typing import Any, Iterable

# tool name: what people say when they need it, separated by commas.
KEYWORDS: dict[str, str] = {
    # look things up
    "mc_route_skill": "background music, add music, music for my spawn, own sounds, nhạc nền, thêm nhạc, thêm âm thanh, where do i start, which skill, which guide, not sure how to begin, bắt đầu từ đâu, nên dùng gì, hướng dẫn nào",
    "mc_version_capabilities": "minecraft version, java version, which java, pack format number, protocol number, latest version, phiên bản, bản mới nhất, java mấy, cần java nào",
    "mc_search_api": "api, method name, function of plugin, does this method exist, event name, class name, find a method, tìm hàm, tên hàm, tên class, gọi api",
    "mc_inspect_type": "methods of a class, signature, constructor, class details, xem class, chi tiết class",
    "mc_list_plugins": "which plugins do you know, supported plugins, plugin api list, hỗ trợ plugin nào",
    "mc_search_sources": "github, open source, repository, example project, library for, source code of, mã nguồn, dự án mẫu, thư viện",
    "mc_bot_probe_protocol_matrix": "can older clients join, client version join, viaversion, viabackwards, outdated client, outdated server, người chơi bản cũ, vào được bản nào, khác phiên bản",
    # models
    "mc_studio_prompt_to_3d": "make a 3d model from text, model of a sword, create a boss model, 3d weapon, tạo model 3d, làm model, làm mô hình, mô hình kiếm",
    "mc_studio_generate_3d_asset": "ready made model, preset model, weapon model, furniture model, pet model, mẫu có sẵn, model có sẵn, model thú cưng, nội thất",
    "mc_studio_voxel_sculpt_3d": "voxel, carve from drawings, front side top view, điêu khắc, khối voxel",
    "mc_studio_remake_model": "fix my model, broken model, floating cubes, wrong pivot, repair bbmodel, sửa model, model bị lỗi, khối bị lơ lửng",
    "mc_studio_judge_model": "rate my model, is my model good, score a model, chấm điểm model, đánh giá model",
    "mc_studio_audit_3d_geometry": "z fighting, flickering faces, overlapping cubes, model too big, model nhấp nháy, mặt bị nháy, khối chồng nhau",
    "mc_studio_render_blockbench_gifs": "ảnh động cho model, model chuyển động, preview a model, render bbmodel, gif of my model, turntable, show the animation, xem trước model, xem model, ảnh gif model",
    "mc_studio_export_bb_plugin": "geckolib, geo.json, blockbench plugin, export to geckolib, xuất geckolib",
    # packs
    "mc_studio_generate_2d_or_ui_pack": "item icon, item sprite, gui texture, hud, menu background, 16x16, 32x32, icon vật phẩm, vẽ icon, giao diện gui, ảnh menu",
    "mc_aseprite_status": "is aseprite installed, find aseprite, có aseprite chưa",
    "mc_aseprite_draw_sprite": "draw pixel art, aseprite, sprite sheet, vẽ pixel, vẽ sprite",
    "mc_aseprite_export_pack_asset": "aseprite into resource pack, png into resource pack, animated texture, armor trim, đưa ảnh vào pack, texture động",
    "mc_studio_compile_multiversion_pack": "zip resource pack, build resource pack, make a resource pack from a folder, pack sha1, đóng gói resource pack, nén pack, tạo resource pack",
    "mc_generate_pack_overlay": "make my pack work on several versions, pack work on 1 20 and 1 21, pack.mcmeta, overlays, support several versions, pack for many versions, incompatible pack, made for an older version, pack nhiều phiên bản, pack không tương thích",
    "mc_pack_validate_textures": "texture does not show, texture doesnt show, textures broken, validate resource pack, resource pack broken, pack does not work, purple black texture, missing texture, pink texture, texture not showing, invisible item, check my pack, pack bị lỗi, texture tím đen, mất texture, lỗi texture, không hiện texture, resource pack lỗi",
    "mc_pack_audit_bundle": "check pack json text, font glyph conflict, item definition json, kiểm tra json pack",
    "mc_pack_verify_parity": "item model missing in pack, custom model data mismatch, mmoitems texture missing, itemsadder items look wrong, oraxen item invisible, plugin items without model, item plugin không có model",
    "mc_pack_deploy_custom_content": "nexo, craftengine, itemsadder config, add custom items to server, thêm item custom, cấu hình itemsadder",
    "mc_validate_item_components": "item components, give command error, custom name lore nbt, old nbt to components, item model definition, lệnh give lỗi, chuyển nbt",
    "mc_audit_datapack": "datapack text, recipe json, predicate, mcfunction, công thức chế tạo, recipe lỗi",
    "mc_audit_datapack_integrity": "datapack not loading, datapack broken, datapack folder, function not found, datapack không chạy, datapack lỗi, datapack không load",
    "mc_audit_shader_pack": "shader does not compile, glsl error, shader broken, shader pack, shader lỗi, lỗi shader",
    # plugin development
    "mc_audit_gradle_build": "build failed, gradle error, build.gradle, shadow jar, dependency problem, plugin does not compile, build lỗi, gradle lỗi, không build được",
    "mc_ops_audit_plugin_yml": "plugin.yml, plugin does not load, main class missing, api-version, plugin không load, plugin không chạy, plugin không nhận",
    "mc_audit_paper_plugin_yml": "paper-plugin.yml, load order, bootstrapper, thứ tự load",
    "mc_devtest_audit_plugin_jar": "check my jar, is this plugin safe, does this jar support folia, inspect plugin jar, kiểm tra file jar, kiểm tra plugin, jar có hỗ trợ folia",
    "mc_folia_migration_advisor": "make my plugin work on folia, folia support, bukkitscheduler on folia, port to folia, hỗ trợ folia, chuyển sang folia",
    "mc_analyze_folia_scheduler_trace": "folia thread error, wrong region thread, thread dump folia, cannot be accessed from another thread, lỗi thread folia",
    "mc_audit_server_exploits": "dupe, duplication glitch, item dupe, duping, exploit in my plugin, hack, plugin security, sql injection, lỗi dupe, nhân đồ, nhân đôi vật phẩm, dup đồ, lỗ hổng, bảo mật plugin",
    "mc_audit_packet_codec": "packet, custom packet, netty, bytebuf leak, gói tin",
    "mc_audit_sql_persistence": "database code, sql query, save player data to mysql, sqlite code, lưu dữ liệu người chơi, code database",
    "mc_profile_chunk_io_barriers": "chunk loading code, sync chunk load, chunk ticket, load chunk chậm, tải chunk",
    # mods
    "mc_mod_resolve_toolchain": "fabric version, neoforge version, loom, mappings, yarn, which fabric api, phiên bản fabric",
    "mc_mod_generate_scaffold": "new mod, start a mod, create a fabric mod, mod template, tạo mod, làm mod",
    "mc_mod_inspect_jar": "mod does not load, check mod jar, mod crash on server, fabric.mod.json, mod không chạy, kiểm tra mod",
    # settings
    "mc_audit_server_properties": "server.properties, view distance, online mode, server settings, best settings, cấu hình server, cài đặt server, tối ưu server",
    "mc_ops_audit_paper_config": "optimize paper, paper config, bukkit.yml, spigot.yml, mob limits, reduce lag with settings, too many mobs, tối ưu paper, giảm lag, quá nhiều mob, cấu hình paper",
    "mc_audit_plugin_matrix": "plugin conflict, plugins do not work together, duplicate plugins, missing dependency, too many plugins, xung đột plugin, plugin đụng nhau, thiếu plugin phụ thuộc",
    "mc_audit_permissions_rbac": "everyone can use admin commands, admin commands, lệnh admin, ai cũng dùng được lệnh, permissions, luckperms, everyone is op, players have op, ranks, group rights, phân quyền, quyền người chơi, rank, ai cũng có op",
    "mc_audit_database_pool": "mysql connection, too many connections, database config, hikari, lỗi kết nối mysql, cấu hình database",
    "mc_bot_diagnose_auth_plugin": "authme, nlogin, login plugin, password hashing, limboauth, plugin đăng nhập, đăng ký đăng nhập, bảo mật tài khoản",
    "mc_bot_audit_anti_cheat_compat": "anticheat, anti cheat, false kick, grim, vulcan, matrix, kicked for flying, hacker, chống hack, kick nhầm, chống gian lận",
    "mc_audit_mythic_mmo_yaml": "mythicmobs, mmoitems, mythiccrucible, boss skill config, mob skill lag, quái mythicmobs, skill boss",
    "mc_bot_audit_economy_config": "essentials worth, shopgui, auction house, shop config, prices, cấu hình shop, giá shop, chợ, đấu giá",
    "mc_bot_simulate_economy_stress": "infinite money, money glitch, endless money, sell for more than buy, tiền vô hạn, lỗi tiền, bug tiền, mua rẻ bán đắt",
    "mc_ops_audit_skript_code": "skript, .sk file, skript lag, script skript, lỗi skript",
    "mc_ops_audit_worldguard_regions": "worldguard, protect spawn, region flags, players can break spawn, grief spawn, bảo vệ spawn, phá spawn, khu vực bảo vệ",
    # proxies
    "mc_audit_proxy_topology": "velocity, cannot join through proxy, proxy does not work, fake names, bungeecord ip forwarding, players can fake their name, uuid spoof, network setup, giả mạo tên, mạng nhiều server",
    "mc_ops_audit_velocity_config": "cannot join through velocity, kicked by proxy, players cannot join through proxy, velocity.toml, velocity config, bungee config.yml, forwarding secret, cấu hình velocity, unable to authenticate through proxy",
    "mc_ops_audit_geyser_config": "bedrock không vô được, bedrock vô không được, geyser config, floodgate, bedrock players cannot join, phone players, mobile players, người chơi điện thoại, bedrock không vào được, chơi trên điện thoại",
    "mc_ops_plan_proxy_migration": "move from bungeecord to velocity, waterfall to velocity, chuyển sang velocity, chuyển bungee",
    # crashes and lag
    "mc_diagnose_crash_report": "crash, crashed, crash report, game closes, game crashes, server crashed, exit code, crash game, bị crash, văng game, bị văng, game tự tắt, sập server, server bị sập",
    "mc_diagnose_server_log": "latest.log, error in console, red text in console, stack trace, exception, plugin error, server does not start, could not load plugin, lỗi console, log lỗi, đọc log, chữ đỏ, lỗi đỏ, dòng đỏ, báo đỏ, bị lỗi, lỗi rồi, server lỗi, lỗi server, plugin lỗi, lỗi plugin, server is broken, server has errors, read my log, pasted log, server không khởi động, server không chạy, không mở được server",
    "mc_ops_diagnose_spark_binary": "sparkprofile file, spark profile file, spark report, lag, lagging, tps, low tps, why is my server slow, giật lag, server lag, bị lag, tụt tps, file spark",
    "mc_ops_audit_spark_profile": "spark summary, timings, lag, tps, mspt, slow server, tick time, server giật, kết quả spark",
    "mc_audit_spark_flamegraph": "flamegraph, collapsed stacks, what uses tick time, call tree",
    "mc_correlate_spark_jfr_traces": "server freezes, freeze now and then, server bị đơ, đứng hình, lag spikes, jfr, compare gc and spark, lag spike every minute, lâu lâu lại lag, giật từng cơn",
    "mc_ops_audit_spark_heap_summary": "memory leak, heap dump, ram keeps growing, tràn ram, ram tăng dần, rò rỉ bộ nhớ",
    "mc_ops_audit_jvm_gc_log": "gc log, garbage collection, gc pause, log gc",
    "mc_bridge_plugin_query": "live tps, current tps, loaded chunks, entities now, bridge plugin, xem tps, tps hiện tại",
    # hosting
    "mc_hosting_connect_plan": "pterodactyl, pelican, crafty, connect my host, hosting panel, panel login, kết nối hosting, đăng nhập panel",
    "mc_hosting_server_action": "restart my server, start server on host, stop server, hosting console command, server status on panel, khởi động lại server, bật server, tắt server, hosting",
    "mc_hosting_console_stream_plan": "live console, watch the console, console websocket, xem console trực tiếp",
    "mc_sftp_operations": "copy a file to the vps, copy file lên vps, copy file lên server, sftp, ftp, upload plugin, upload a file to my server, download log from host, edit config on host, tải plugin lên, đưa plugin lên server, tải file lên, sửa file trên host",
    "mc_ops_rcon_execute": "rcon, run a console command, send command to server, chạy lệnh console, gửi lệnh",
    "mc_ops_profile_vault": "save my server login, remember connection, saved servers, lưu thông tin server, lưu kết nối",
    "mc_ops_vps_ssh_preflight": "vps, how much ram, java flags, aikar flags, xmx, start command, firewall, bao nhiêu ram, lệnh chạy server, tường lửa, thuê vps",
    "mc_ops_generate_systemd_unit": "after a reboot, server start by itself, start automatically, start server on boot, systemd, linux service, auto restart, tự khởi động, tự chạy khi bật máy",
    "mc_ops_generate_docker_stack": "docker compose server, run paper in docker, server bằng docker, docker",
    # worlds
    "mc_world_audit_integrity": "world corrupted, broken chunks, level.dat, check my world, world does not load, lỗi world, hỏng world, map bị hỏng, chunk lỗi",
    "mc_world_patch_anvil_mca": "đổi block, edit blocks in world, replace blocks in the world, delete chunks, edit region file, reset chunks, remove a block everywhere, thay block, xoá chunk, sửa file mca",
    "mc_hosting_backup_verify": "is my backup ok, last backup, check backups, kiểm tra backup, backup có ổn",
    "mc_ops_audit_crontab_backups": "backup script, crontab, cron, script backup",
    "mc_ops_plan_disaster_recovery": "backup my world, automatic backup, restore, restic, sao lưu, tự động backup, khôi phục, backup server",
    # bots
    "mc_bot_ping_server": "is my server online, server status, motd, how many players, ping server, server có online, kiểm tra server, bao nhiêu người chơi",
    "mc_bot_ping_bedrock": "ping bedrock, bedrock server online, ping geyser, server bedrock online",
    "mc_bot_fingerprint_server": "what software does this server run, server brand, server dùng gì, phần mềm server",
    "mc_bot_login_handshake_probe": "cannot join my server, friend cannot join, cannot join server, players cannot join, cannot connect, connection refused, kicked on join, failed to verify, không vào được server, không vào được, không kết nối được, bị kick khi vào",
    "mc_bot_play_command_probe": "test a command, does my command work, thử lệnh, test lệnh",
    "mc_bot_stress_benchmark": "nhiều bot cùng lúc, many bots at once, stress test, many logins at once, can my server handle players, chịu được bao nhiêu người, test tải",
    "mc_bot_run_stages": "make bots join my server, let bots join, bots join server, send bots to my server, cho bot vào server, test plugin with a fake player, fake player, test my plugin with a bot, bot joins and clicks, test gui, test shop menu, bot tham gia, bot test plugin, test menu, thử plugin bằng bot",
    "mc_bot_generate_stage_preset": "ready test steps, test steps for lobby, kịch bản test, kịch bản có sẵn",
    "mc_bot_export_stage_yaml": "save test steps, stages yaml, lưu kịch bản",
    "mc_bot_validate_stage_yaml": "check test steps file, kiểm tra kịch bản",
    "mc_bot_session_start": "bot join server, let a bot join, bot stays online, control a bot, play with a bot, điều khiển bot, bot ở trong server",
    "mc_bot_session_action": "make the bot walk, bot send chat, bot click, bot di chuyển, cho bot nói",
    "mc_bot_session_stop": "disconnect the bot, bot leave, cho bot thoát, dừng bot",
    "mc_bot_capture_timelapse": "video of the bot session, timelapse, quay video bot",
    "mc_bot_inspect_session": "draw inventory state, status card, vẽ trạng thái bot",
    "mc_bot_visual_diff": "compare two menus, what changed in the gui, so sánh hai ảnh, so sánh menu",
    "mc_bot_plan_resources": "how many bots can i run, memory for bots, chạy được bao nhiêu bot, ram cho bot",
    "mc_bot_plan_multiserver_mesh": "bots over several servers, bot nhiều server",
    "mc_bot_plan_soak_test": "long test for memory leaks, soak test, overnight test, test qua đêm, test lâu dài",
    "mc_bot_generate_docker_grid": "bots in docker, bot docker",
    "mc_bot_generate_cloud_deploy": "bots in the cloud, fly.io, kubernetes, bot trên cloud",
    "mc_bot_generate_fabric_capture_script": "real game screenshot, record the real client, chụp màn hình game, quay game thật",
    # reports
    "mc_kit_self_doctor": "tool does not work, is everything installed, missing program, check my computer, kiểm tra máy, thiếu phần mềm, công cụ không chạy",
    "mc_suite_full_ecosystem_doctor": "check all companion tools, everything installed, kiểm tra tất cả công cụ",
    "mc_suite_catalog": "command line tools, companion tools, mcstage, foliascan, packmerge, công cụ đi kèm",
    "mc_suite_orchestrate": "run mcstage, run foliascan, run packmerge, merge two resource packs, gộp resource pack",
    "mc_run_qa_pipeline": "bot steps and plan the checks, qa pipeline",
    "mc_qa_run_full_lifecycle": "test my plugin completely, test my server, is my plugin ready, full test, test plugin, kiểm tra toàn bộ, test toàn bộ plugin",
    "mc_suite_generate_mcstage_suite": "mcstage.yml, test on several server versions, test nhiều phiên bản",
    "mc_bot_generate_ci_workflow": "github actions, automatic tests on push, ci, tự động test",
    "mc_bot_record_stage_gif": "storyboard, gif of the test, gif kết quả test",
    "mc_bot_compare_stage_runs": "compare two test runs, regression, so sánh hai lần test",
    "mc_bot_export_markdown_proof": "test results as markdown, proof for pull request, kết quả test markdown",
    "mc_bot_generate_load_test_report": "load test report, join times, báo cáo test tải",
    "mc_qa_generate_html_report": "html report, test report page, báo cáo html, báo cáo test",
    "mc_qa_generate_executive_scorecard": "go or no go, ready for release, có nên phát hành",
    "mc_qa_generate_discord_webhook_payload": "discord webhook, post results to discord, gửi discord, thông báo discord",
    "mc_qa_generate_release_notes": "changelog, release notes, what is new, ghi chú phát hành, viết changelog",
    "mc_publish_compile_bundle": "spigotmc page, modrinth page, hangar listing, builtbybit, publish my plugin, sell my plugin, đăng plugin, bán plugin, bài đăng plugin",
}

# Words that say nothing about which tool is meant.
_STOP = set("""
a an and any are as at be been but by can could do does doing for from get got give had has have help hey how i if im
in is it its just know make me my need not of on one or our please should show so some that the their them there they
this to too try up use want was way we what when where which who why will with without wont work works would you your
ai anh ban bi cac cai can cho co con cua cung dang de di duoc em gi giup hay khi khong la lai lam len minh mot muon
nay nhu nhung nhieu no o qua roi sao se tai the thi toi tren trong tu va vao ve viet voi xem
minecraft mc server plugin tool tools check return returns file files text
""".split())
# Different words for one idea; both the need and the tools are read this way.
_SAME = {
    "thru": "through", "enter": "join", "connect": "join", "vào": "join", "vô": "join", "players": "player",
    "ppl": "player", "people": "player", "bungee": "bungeecord", "waterfall": "bungeecord", "textures": "texture",
    "worlds": "world", "map": "world", "pics": "picture", "freeze": "lag", "laggy": "lag", "stutter": "lag",
    "phone": "bedrock", "mobile": "bedrock", "điện thoại": "bedrock",
}
# A product somebody names is the subject of the need, so tools about it come first.
_PRODUCTS = set("""
    velocity bungeecord geyser floodgate bedrock luckperms worldguard mythicmobs mmoitems itemsadder oraxen nexo
    craftengine skript authme nlogin limboauth mysql sqlite hikari spark aseprite blockbench geckolib fabric neoforge
    folia gradle docker pterodactyl pelican crafty discord github rcon sftp viaversion mcstage modrinth spigotmc
""".split())
# Tools that write up results somebody already has; they come first only when the need speaks of results.
_REPORTS = {
    "mc_bot_generate_load_test_report", "mc_bot_export_markdown_proof", "mc_qa_generate_html_report",
    "mc_qa_generate_executive_scorecard", "mc_qa_generate_discord_webhook_payload", "mc_bot_record_stage_gif",
    "mc_bot_compare_stage_runs",
}
_RESULT_WORDS = set("report result summary proof compare storyboard gif webhook discord scorecard markdown html release "
                    "bao ket".split())
_ENDINGS = ("ing", "ies", "ed", "es", "s")


def plain(text: str) -> str:
    """Lower case without accents; every other sign becomes a space."""
    text = unicodedata.normalize("NFD", re.sub("['’`]", "", text.lower()).replace("đ", "d"))
    text = re.sub(r"\bcan ?not\b", "cant", text)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in text if not unicodedata.combining(c))).split())


def _stem(word: str) -> str:
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[:-len(ending)] + ("y" if ending == "ies" else "")
            break
    return word[:-1] if len(word) > 3 and word[-1] == word[-2] else word


def _sequence(text: str) -> list[str]:
    """All words in order, with one word per idea."""
    for word, same in _SAME.items():
        if not word.isascii():  # Vietnamese words lose their meaning without the accents
            text = re.sub(rf"(?<!\w){word}(?!\w)", same, text.lower())
    return [_stem(_SAME.get(word, word)) for word in plain(text).split()]


def _words(text: str) -> list[str]:
    return [word for word in _sequence(text) if word not in _STOP_STEMS and len(word) > 1]


_STOP_STEMS = _STOP | {_stem(word) for word in _STOP}
_PRODUCT_STEMS = {_stem(word) for word in _PRODUCTS}


def _phrases(name: str) -> list[list[str]]:
    return [_sequence(phrase) for phrase in KEYWORDS.get(name, "").split(",") if phrase.strip()]


@lru_cache(maxsize=4)
def _index(tools: tuple[tuple[str, str, str], ...]) -> tuple[dict[str, Counter[str]], dict[str, float]]:
    """Return per tool the weight of each word, and for each word how telling it is."""
    weights: dict[str, Counter[str]] = {}
    for name, title, description in tools:
        found: Counter[str] = Counter()
        for text, weight in ((name.removeprefix("mc_").replace("_", " "), 1.5), (title, 1.5), (description, 0.7),
                             (KEYWORDS.get(name, "").replace(",", " "), 1.5)):
            for word in set(_words(text)):
                found[word] = max(found[word], weight)
        weights[name] = found
    documents = Counter(word for found in weights.values() for word in found)
    return weights, {word: math.log(1 + len(tools) / count) for word, count in documents.items()}


def _contains(words: list[str], phrase: list[str]) -> bool:
    """True when the phrase occurs in order, with at most two other words between two of its words."""
    for start, word in enumerate(words):
        if word != phrase[0]:
            continue
        position = start
        for wanted in phrase[1:]:
            window = words[position + 1:position + 4]
            if wanted not in window:
                break
            position += 1 + window.index(wanted)
        else:
            return True
    return False


def rank(definitions: Iterable[dict[str, Any]], need: str) -> list[tuple[float, dict[str, Any]]]:
    """Return (score, definition) of every tool that fits at all, best first."""
    by_name = {tool["name"]: tool for tool in definitions}
    weights, telling = _index(tuple((tool["name"], tool["title"], tool["description"]) for tool in by_name.values()))
    everything = _sequence(need)
    wanted = []
    for word in dict.fromkeys(_words(need)):
        if word not in telling and len(word) >= 5:
            word = next(iter(difflib.get_close_matches(word, telling, n=1, cutoff=0.82)), word)
        wanted.append(word)
    asked = re.sub(r"\W+", "_", need.strip().lower())
    ranked = []
    for name, tool in by_name.items():
        score = sum(weights[name][word] * telling[word] for word in wanted if word in weights[name])
        # A whole phrase people use is much stronger evidence than single words.
        matched = [len(phrase) for phrase in _phrases(name) if _contains(everything, phrase)]
        score += sum(sorted((3.0 + 3.0 * size for size in matched), reverse=True)[:3])
        # The product must be what the tool is about, not something its description mentions.
        products = [word for word in wanted if word in _PRODUCT_STEMS]
        about = sum(weights[name][word] >= 1.5 for word in products)
        score = score + 5.0 * about if about or not products else score * 0.5
        if name in _REPORTS and not _RESULT_WORDS & set(everything):
            score *= 0.4
        if name == asked:
            score += 100
        if score > 1.5:
            ranked.append((score, tool))
    ranked.sort(key=lambda item: (-item[0], item[1]["name"]))
    return ranked
