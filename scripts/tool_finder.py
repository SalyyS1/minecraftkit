"""Find the tools that fit a need written in plain English or Vietnamese.

Names and descriptions say what a tool does in technical words. People write "server is lagging",
"bị văng game" or "my textures are purple", so KEYWORDS adds what they say. Accents, upper case, word
endings and small typing mistakes do not matter. No package and no network is needed.

A wrong tool is worse than none: the assistant would run it. So a tool is only named when enough of the need speaks for it
(FITS below), and a wish for a kind of server or for something the kit does not make ("auction house", "sv prison") names no
tool at all unless the sentence speaks of trouble or a check. An empty list means "nothing fits".
"""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

# tool name: what people say when they need it, separated by commas.
KEYWORDS: dict[str, str] = {
    # look things up
    "mc_route_skill": "background music, add music, music for my spawn, own sounds, nhạc nền, thêm nhạc, thêm âm thanh, where do i start, which skill, which guide, not sure how to begin, bắt đầu từ đâu, nên dùng gì, hướng dẫn nào",
    "mc_version_capabilities": "phiên bản minecraft, phiên bản nào, minecraft version, java version, which java, pack format number, protocol number, latest version, bản mới nhất, java mấy, cần java nào",
    "mc_search_api": "api, method name, function of plugin, does this method exist, event name, class name, find a method, tìm hàm, tên hàm, tên class, gọi api",
    "mc_inspect_type": "methods of a class, signature, constructor, class details, xem class, chi tiết class",
    "mc_list_plugins": "which plugins do you know, supported plugins, plugin api list, hỗ trợ plugin nào",
    "mc_search_sources": "github, open source, repository, example project, library for, source code of, mã nguồn, dự án mẫu, thư viện",
    "mc_bot_probe_protocol_matrix": "older or newer minecraft can join, bản nào cũng vào được, can older clients join, client version join, viaversion, viabackwards, outdated client, outdated server, người chơi bản cũ, vào được bản nào, khác phiên bản, which versions can join, what versions can join, what version do players need, vào được bản mấy, server vào được bản nào, vô được bản mấy, vô được bản nào, cho bản nào vào, hỗ trợ bản nào",
    # models
    "mc_studio_prompt_to_3d": "make a 3d model from text, model of a sword, create a boss model, 3d weapon, tạo model 3d, làm model, làm mô hình, mô hình kiếm",
    "mc_studio_generate_3d_asset": "item 3d, 3d item, vũ khí 3d, bàn ghế, ghế ngồi, ready made model, preset model, weapon model, furniture model, pet model, mẫu có sẵn, model có sẵn, model thú cưng, nội thất",
    "mc_studio_voxel_sculpt_3d": "voxel, carve from drawings, front side top view, điêu khắc, khối voxel",
    "mc_studio_remake_model": "fix my model, broken model, floating cubes, wrong pivot, repair bbmodel, sửa model, model bị lỗi, khối bị lơ lửng, model sinks into the ground, model is tilted, model stands wrong, model bị nghiêng, model lún xuống đất, model bị lệch",
    "mc_studio_judge_model": "rate my model, is my model good, score a model, chấm điểm model, đánh giá model",
    "mc_studio_audit_3d_geometry": "z fighting, flickering faces, overlapping cubes, model too big, model nhấp nháy, mặt bị nháy, khối chồng nhau, model flickers, parts of my model flicker, model is flickering, model bị nhấp nháy, model cứ nhấp nháy, mô hình nhấp nháy, nhấp nháy vài chỗ",
    "mc_studio_render_blockbench_gifs": "ảnh động cho model, model chuyển động, preview a model, render bbmodel, gif of my model, turntable, show the animation, xem trước model, xem model, ảnh gif model",
    "mc_studio_export_bb_plugin": "geckolib, geo.json, blockbench plugin, export to geckolib, xuất geckolib",
    # packs
    "mc_studio_generate_2d_or_ui_pack": "health bar, health bars, thanh máu, item icon, item sprite, gui texture, hud, menu background, 16x16, 32x32, icon vật phẩm, vẽ icon, giao diện gui, ảnh menu",
    "mc_aseprite_status": "is aseprite installed, find aseprite, có aseprite chưa",
    "mc_aseprite_draw_sprite": "draw pixel art, aseprite, sprite sheet, vẽ pixel, vẽ sprite",
    "mc_aseprite_export_pack_asset": "aseprite into resource pack, png into resource pack, animated texture, armor trim, đưa ảnh vào pack, texture động",
    "mc_studio_compile_multiversion_pack": "texture server, gói tài nguyên server, pack server, zip resource pack, build resource pack, make a resource pack from a folder, pack sha1, đóng gói resource pack, nén pack, tạo resource pack",
    "mc_generate_pack_overlay": "chuyển pack lên bản mới, pack cũ không dùng được, old pack for the new version, update my pack, make my pack work on several versions, pack work on 1 20 and 1 21, pack.mcmeta, overlays, support several versions, pack for many versions, incompatible pack, made for an older version, pack nhiều phiên bản, pack không tương thích, pack is for an older version, texture pack from an old version, pack older version, texture pack works in the newest version, texture pack newest version, pack báo bản cũ, pack cho bản cũ hơn, texture pack bản cũ, pack bản cũ dùng cho bản mới",
    "mc_pack_validate_textures": "resource pack validation, texture does not show, texture doesnt show, textures broken, validate resource pack, resource pack broken, pack does not work, purple black texture, missing texture, pink texture, texture not showing, invisible item, check my pack, pack bị lỗi, texture tím đen, mất texture, lỗi texture, không hiện texture, resource pack lỗi, everything is pink and black, item shows purple, blocks are purple, ô tím đen, đồ bị tím, item bị tím, items are black and purple, đồ tím đen, tím đen hết, đồ nào cũng tím đen",
    "mc_pack_audit_bundle": "check pack json text, font glyph conflict, item definition json, kiểm tra json pack",
    "mc_pack_verify_parity": "item model missing in pack, custom model data mismatch, mmoitems texture missing, itemsadder items look wrong, oraxen item invisible, plugin items without model, item plugin không có model",
    "mc_pack_deploy_custom_content": "own items on the server, item custom, nexo, craftengine, itemsadder config, add custom items to server, thêm item custom, cấu hình itemsadder",
    "mc_validate_item_components": "item components, give command error, custom name lore nbt, old nbt to components, item model definition, lệnh give lỗi, chuyển nbt",
    "mc_audit_datapack": "datapack text, recipe json, predicate, mcfunction, công thức chế tạo, recipe lỗi",
    "mc_audit_datapack_integrity": "datapack not loading, datapack broken, datapack folder, function not found, datapack không chạy, datapack lỗi, datapack không load, my datapack does nothing, datapack not working, datapack has no effect, datapack không có tác dụng, datapack không ăn, data pack in the folder but nothing happens, put the data pack in the folder nothing, bỏ datapack vào mà không, thả datapack vào không có gì",
    "mc_audit_shader_pack": "shader will not compile, shader file does not work, shader không chạy, shader không compile, shader does not compile, glsl error, shader broken, shader pack, shader lỗi, lỗi shader, shaders throw errors, shader errors after the update, shader broke after the update, shader hỏng sau khi cập nhật, shader báo lỗi",
    # plugin development
    "mc_audit_gradle_build": "build failed, gradle error, build.gradle, shadow jar, dependency problem, plugin does not compile, build lỗi, gradle lỗi, không build được, plugin does not build any more, build stopped working, cannot build my plugin, wont build, plugin không build được, không build được nữa, sửa xong không build, không build dc, không compile được, code plugin bị lỗi build",
    "mc_ops_audit_plugin_yml": "plugin.yml, plugin does not load, main class missing, api-version, plugin không load, plugin không chạy, plugin không nhận, server ignores my plugin, server ignores the plugin, put plugin in folder nothing happens, dropped plugin folder ignores, plugin is not in the list, plugin does not show up, plugin does nothing, plugin red in the list, server không nhận plugin, bỏ plugin vào mà không, bỏ plugin vào folder không, plugin không hiện, plugin không lên, plugin màu đỏ",
    "mc_audit_paper_plugin_yml": "paper-plugin.yml, load order, bootstrapper, thứ tự load",
    "mc_devtest_audit_plugin_jar": "check my jar, is this plugin safe, does this jar support folia, inspect plugin jar, kiểm tra file jar, kiểm tra plugin, jar có hỗ trợ folia, is it safe to install, plugin safe to install, plugin from a random website, plugin from the internet safe, plugin có an toàn không, plugin có virus không, plugin lạ có an toàn",
    "mc_folia_migration_advisor": "make my plugin work on folia, folia support, bukkitscheduler on folia, port to folia, hỗ trợ folia, chuyển sang folia, plugin runs on folia too, plugin run on folia, plugin chạy trên folia, plugin chạy được trên folia",
    "mc_analyze_folia_scheduler_trace": "folia thread error, wrong region thread, thread dump folia, cannot be accessed from another thread, lỗi thread folia",
    "mc_audit_server_exploits": "bug đồ, duplicate items, duplicating items, trick to copy items, copy items, nhân bản đồ, copy đồ, dupe, duplication glitch, item dupe, duping, exploit in my plugin, plugin security, sql injection, lỗi dupe, nhân đồ, nhân đôi vật phẩm, dup đồ, lỗ hổng, bảo mật plugin, somebody duplicates items, players have too many diamonds, bug kim cương, ai đó nhân bản đồ, nhân đôi kim cương, nhân đôi đồ, kim cương vô hạn, infinite diamonds, duplicate diamonds, endless copies of diamonds",
    "mc_audit_packet_codec": "packet, custom packet, netty, bytebuf leak, gói tin",
    "mc_audit_sql_persistence": "database code, sql query, save player data to mysql, sqlite code, lưu dữ liệu người chơi, code database",
    "mc_profile_chunk_io_barriers": "chunk loading code, sync chunk load, chunk ticket, load chunk chậm, tải chunk",
    # mods
    "mc_mod_resolve_toolchain": "fabric version, neoforge version, loom, mappings, yarn, which fabric api, phiên bản fabric",
    "mc_mod_generate_scaffold": "make a mod, make my own mod, mod with ai, new mod, start a mod, create a fabric mod, mod template, tạo mod, làm mod, code my own mod, coding my own mod, start coding a mod, learn to make mods, program a mod, my first mod, write a mod, tự code mod, học làm mod, lập trình mod, viết mod",
    "mc_mod_inspect_jar": "mod does not load, check mod jar, mod crash on server, fabric.mod.json, mod không chạy, kiểm tra mod",
    # settings
    "mc_audit_server_properties": "server.properties, view distance, online mode, server settings, best settings, cấu hình server, cài đặt server, tối ưu server",
    "mc_ops_audit_paper_config": "optimize paper, paper config, bukkit.yml, spigot.yml, mob limits, reduce lag with settings, too many mobs, tối ưu paper, giảm lag, quá nhiều mob, cấu hình paper, too many animals, too many entities, mob farm lag, nhiều mob quá lag, nuôi nhiều quá lag, nhiều quái quá, farms are huge and it lags, big farms lag, cow farms lag, animal farms lag, trại bò lag, nuôi bò nhiều lag, farm nhiều quá lag",
    "mc_audit_plugin_matrix": "plugin conflict, plugins do not work together, duplicate plugins, missing dependency, too many plugins, xung đột plugin, plugin đụng nhau, thiếu plugin phụ thuộc, added a plugin and another one stopped, since i added a plugin, one plugin breaks another, another plugin stopped working, two plugins with the same command, plugins fight each other, thêm plugin thì plugin kia, cài thêm plugin plugin kia không chạy, cài thêm plugin xong lỗi, plugin này đá plugin kia, hai plugin trùng lệnh",
    "mc_audit_permissions_rbac": "rights of a rank, rank permissions, rank rights, quyền của rank, kiểm tra quyền, lộ quyền, misuse rights, players use admin commands, normal players have admin, xài được lệnh admin, dùng được lệnh admin, người thường dùng lệnh admin, everyone can use admin commands, admin commands, lệnh admin, ai cũng dùng được lệnh, permissions, luckperms, everyone is op, players have op, group rights, phân quyền, quyền người chơi, ai cũng có op, permissions they should not have, perms they should not have, moderators can do too much, helper can ban everyone, too many rights, mod có quyền gì, staff có quyền gì, dư quyền, quyền không nên có, kiểm tra quyền của mod",
    "mc_audit_database_pool": "mysql connection, too many connections, database config, hikari, lỗi kết nối mysql, cấu hình database, cannot connect to mysql, cant connect to the database, mysql does not connect, không kết nối được mysql, database không kết nối, không nối được database",
    "mc_bot_diagnose_auth_plugin": "offline mode, cracked server, tlauncher players, server crack, authme, nlogin, login plugin, password hashing, limboauth, plugin đăng nhập, đăng ký đăng nhập, bảo mật tài khoản, join with somebody elses name, join under my name, using the name of another player, steal my name, vào bằng tên người khác, giả tên người khác, dùng tên người khác lấy đồ",
    "mc_bot_audit_anti_cheat_compat": "kill aura, hacked client, hacked clients, bị hack, anticheat, anti cheat, false kick, grim, vulcan, matrix, kicked for flying, hacker, chống hack, kick nhầm, chống gian lận, anticheat kicks normal players, players get kicked for nothing, player flies around, có người bay, bay trong server, đá nhầm người chơi",
    "mc_audit_mythic_mmo_yaml": "mythicmobs, mmoitems, mythiccrucible, boss skill config, mob skill lag, quái mythicmobs, skill boss, mob does not use its skill, mythicmobs skill does not fire, quái không dùng skill, quái không ra chiêu, boss mythicmobs không ra skill",
    "mc_bot_audit_economy_config": "essentials worth, shopgui, auction house, shop config, prices, auction config, cấu hình shop, giá shop, đấu giá",
    "mc_bot_simulate_economy_stress": "shop gives items for free, buy for nothing, mua không mất tiền, prices that stay fair, cân bằng giá, lạm phát, infinite money, money glitch, endless money, sell for more than buy, tiền vô hạn, lỗi tiền, bug tiền, mua rẻ bán đắt, buy and sell again and again, buy cheap sell high, rich from the shop, rich by buying and selling, sell back for more, mua đi bán lại, mua rồi bán lại, giàu nhờ shop, bán lại lời, giá bán cao hơn giá mua",
    "mc_ops_audit_skript_code": "skript, .sk file, skript lag, script skript, lỗi skript, skript file error, skript errors after i changed, skript bug, file skript lỗi, sk lỗi",
    "mc_ops_audit_worldguard_regions": "worldguard, protect spawn, region flags, players can break spawn, grief spawn, bảo vệ spawn, phá spawn, khu vực bảo vệ, break the houses at spawn, smashing the houses at spawn, break blocks at spawn, destroy the spawn, people grief the spawn, everyone can break spawn, đập phá spawn, phá nhà ở spawn, đập nhà ở spawn, spawn bị phá, người ta phá spawn, đào spawn",
    # proxies
    "mc_audit_proxy_topology": "velocity, cannot join through proxy, proxy does not work, fake names, bungeecord ip forwarding, players can fake their name, uuid spoof, network setup, giả mạo tên, mạng nhiều server, kicked when i switch servers, kicked when changing servers, kicked going from lobby to survival, từ lobby qua survival bị, qua server khác bị văng, chuyển server bị văng, chuyển server bị kick",
    "mc_ops_audit_velocity_config": "cannot join through velocity, kicked by proxy, players cannot join through proxy, velocity.toml, velocity config, bungee config.yml, forwarding secret, cấu hình velocity, unable to authenticate through proxy",
    "mc_ops_audit_geyser_config": "phone players cannot get in, geyser does not work, có geyser mà không vào được, điện thoại không vào được, điện thoại không vô được, bedrock không vô được, bedrock vô không được, geyser config, floodgate, bedrock players cannot join, phone players, mobile players, người chơi điện thoại, bedrock không vào được, chơi trên điện thoại",
    "mc_ops_plan_proxy_migration": "move from bungeecord to velocity, waterfall to velocity, chuyển sang velocity, chuyển bungee",
    # crashes and lag
    "mc_diagnose_crash_report": "crash, crashed, crash report, game closes, game crashes, server crashed, exit code, crash game, bị crash, văng game, bị văng, game tự tắt, sập server, server bị sập, minecraft closes by itself, game closes by itself, closes when i join, tự thoát game, game bị tắt ngang, minecraft tự tắt",
    "mc_diagnose_server_log": "console đỏ, console toàn lỗi, server không mở được, server mở không lên, paste the console, latest.log, error in console, red text in console, stack trace, exception, plugin error, server does not start, could not load plugin, lỗi console, log lỗi, đọc log, chữ đỏ, lỗi đỏ, dòng đỏ, báo đỏ, bị lỗi, lỗi rồi, server lỗi, lỗi server, plugin lỗi, lỗi plugin, server is broken, server has errors, read my log, pasted log, server không khởi động, server không chạy, không mở được server, red error, huge red error, wall of red text, what does this error mean, printed an error, crashed and printed error, lỗi này là gì, báo lỗi gì, console báo lỗi, lỗi dài",
    "mc_ops_diagnose_spark_binary": "giật, sparkprofile file, spark profile file, spark report, lag, lagging, tps, low tps, why is my server slow, giật lag, server lag, bị lag, tụt tps, file spark, tps drops, tps falls, drops to 10 tps, tps goes down when many are online, tps tụt, tps rớt, tps còn 8, đông người là lag, nhiều người vào là lag, đông người tps",
    "mc_ops_audit_spark_profile": "spark summary, timings, lag, tps, mspt, slow server, tick time, server giật, kết quả spark",
    "mc_audit_spark_flamegraph": "flamegraph, collapsed stacks, what uses tick time, call tree",
    "mc_correlate_spark_jfr_traces": "server freezes, freeze now and then, server bị đơ, đứng hình, lag spikes, jfr, compare gc and spark, lag spike every minute, lâu lâu lại lag, giật từng cơn, freezes for a few seconds, freezes every few minutes, everything stands still, everything stops for a second, stands still for two seconds, đơ vài giây, vài phút lại đơ, cứ vài phút đơ, mọi thứ đứng im, khựng lại, lâu lâu đứng",
    "mc_ops_audit_spark_heap_summary": "memory leak, heap dump, ram keeps growing, tràn ram, ram tăng dần, rò rỉ bộ nhớ, eats more ram every hour, keeps eating ram, eating more ram, ram goes up every hour, uses more and more memory, out of memory after a few hours, ngốn ram, ăn ram, ram đầy dần, ram cứ tăng, càng chạy càng tốn ram",
    "mc_ops_audit_jvm_gc_log": "gc log, garbage collection, gc pause, log gc",
    "mc_bridge_plugin_query": "live tps, current tps, loaded chunks, entities now, bridge plugin, xem tps, tps hiện tại",
    # hosting
    "mc_hosting_connect_plan": "pterodactyl, pelican, crafty, connect my host, hosting panel, panel login, kết nối hosting, đăng nhập panel",
    "mc_hosting_server_action": "khởi động lại, on the hosting, server on my hosting panel, bật server trên hosting, restart my server, start server on host, stop server, hosting console command, server status on panel, khởi động lại server, bật server, tắt server",
    "mc_hosting_console_stream_plan": "live console, watch the console, console websocket, xem console trực tiếp",
    "mc_sftp_operations": "gửi file lên hosting, up file lên hosting, file from my computer to the server, up file lên server, up plugin lên server, đưa file lên server, copy a file to the vps, copy file lên vps, copy file lên server, sftp, ftp, upload plugin, upload a file to my server, download log from host, edit config on host, tải plugin lên, đưa plugin lên server, tải file lên, sửa file trên host, put my plugin on the server, upload my plugin to the server, get my file on the server, chép plugin lên server, tải file lên server, plugin từ máy lên host, up plugin từ máy lên, plugin from my pc to the host, plugin from my computer onto the server, get a plugin onto my host",
    "mc_ops_rcon_execute": "rcon, run a console command, send command to server, chạy lệnh console, gửi lệnh, command in the console from outside, run a command from outside, chạy lệnh từ ngoài, gõ lệnh console từ xa, lệnh console từ xa",
    "mc_ops_profile_vault": "save my server login, remember connection, saved servers, lưu thông tin server, lưu kết nối",
    "mc_ops_vps_ssh_preflight": "host on my own computer, server on my pc, chạy server trên máy mình, vps, how much ram, java flags, aikar flags, xmx, start command, firewall, bao nhiêu ram, lệnh chạy server, tường lửa, thuê vps, which vps do i need, how strong must the server be, how many gb of ram, cần bao nhiêu gb, thuê vps nào, cấu hình vps",
    "mc_ops_generate_systemd_unit": "after a power cut, come back after power loss, cúp điện, daily restart, restart hằng ngày, sập tự mở, tự mở lại, tự bật lại, máy bật lại thì server tự chạy, come back after a reboot, restart with the machine, after a reboot, server start by itself, start automatically, start server on boot, systemd, linux service, auto restart, tự khởi động, tự chạy khi bật máy, server starts by itself, start server after reboot, starts again after a crash, server tự chạy lại, tự khởi động lại, mở lại khi sập, does not come back after a restart, come back on its own, comes back alone after restart, server không tự mở lại, tự lên lại khi khởi động máy, bật máy lên server tự chạy",
    "mc_ops_generate_docker_stack": "docker compose server, run paper in docker, server bằng docker, docker, server in docker, run it in docker, chạy bằng docker, chạy sv bằng docker, chạy docker trên máy",
    # worlds
    "mc_world_audit_integrity": "lỗi chunk, world lỗi, world corrupted, broken chunks, level.dat, check my world, world does not load, lỗi world, hỏng world, map bị hỏng, chunk lỗi, part of the world is gone, part of the map is gone, piece of the map missing, chunks are gone, hole in the world, my builds disappeared, world broken after a power cut, mất một khúc map, mất một phần map, mất khúc map, map bị mất, thế giới bị thủng, mất chunk, nhà tự nhiên biến mất",
    "mc_world_patch_anvil_mca": "đổi block, edit blocks in world, replace blocks in the world, delete chunks, edit region file, reset chunks, remove a block everywhere, thay block, xoá chunk, sửa file mca, turn every block into, turn every stone into, swap all the stone, swap one block for another, change all blocks of one kind, replace all blocks in my world, đổi hết đá thành, đổi tất cả block, thay hết block, thay toàn bộ block",
    "mc_hosting_backup_verify": "is my backup ok, last backup, check backups, kiểm tra backup, backup có ổn",
    "mc_ops_audit_crontab_backups": "backup script, crontab, cron, script backup",
    "mc_ops_plan_disaster_recovery": "backup tự động, back up my world, world backed up, backed up every night, copy of the world every night, tự sao lưu mỗi đêm, backup my world, automatic backup, restore, restic, sao lưu, tự động backup, khôi phục, backup server, save the world every night, backup world every night, backup every night, sao lưu mỗi đêm, sao lưu thế giới, backup mỗi đêm, hỏng còn lấy lại, lỡ hư còn lấy lại, cứu lại map, deleted my world by mistake, lost my world, get my world back, lỡ tay xóa thế giới, lỡ xóa world, xóa nhầm world, lấy lại world, lấy lại thế giới",
    # bots
    "mc_bot_ping_server": "is my server online, server status, motd, ping server, server có online, kiểm tra server, bao nhiêu người chơi, how many players are online",
    "mc_bot_ping_bedrock": "ping bedrock, bedrock server online, ping geyser, server bedrock online",
    "mc_bot_fingerprint_server": "what software does this server run, server brand, server dùng gì, phần mềm server",
    "mc_bot_login_handshake_probe": "vào server bị lỗi, vào server báo lỗi, vào server bị báo lỗi, error when joining, error when he joins, gets an error joining, join server bị lỗi, bạn vào không được, cannot join my server, friend cannot join, cannot join server, players cannot join, cannot connect, connection refused, kicked on join, failed to verify, không vào được server, không vào được, không kết nối được, bị kick khi vào, friends cannot join, stuck on logging in, timed out when joining, bạn không vào được, bạn em không vào được, kẹt ở đăng nhập, vào cứ loading hoài, không kết nối được server",
    "mc_bot_play_command_probe": "test a command, does my command work, thử lệnh, test lệnh",
    "mc_bot_stress_benchmark": "can it hold 100 players, hold many players, how many players can it take, nhiều bot cùng lúc, many bots at once, stress test, many logins at once, can my server handle players, chịu được bao nhiêu người, test tải, fifty bots at once, bots at the same time, bot vào cùng lúc, cho nhiều bot vào, chịu nổi bao nhiêu người, chịu nổi không, bot vô 1 lượt, how many people can my server handle, how many players can it handle, how many players can my server handle, server chứa được bao nhiêu người",
    "mc_bot_run_stages": "test players join, people to test my server, người chơi thử, người chơi giả, cho người chơi thử vào server, make bots join my server, let bots join, bots join server, send bots to my server, cho bot vào server, test plugin with a fake player, fake player, test my plugin with a bot, bot joins and clicks, test gui, test shop menu, bot tham gia, bot test plugin, test menu, thử plugin bằng bot",
    "mc_bot_generate_stage_preset": "ready test steps, test steps for lobby, kịch bản test, kịch bản có sẵn",
    "mc_bot_export_stage_yaml": "save test steps, stages yaml, lưu kịch bản",
    "mc_bot_validate_stage_yaml": "check test steps file, kiểm tra kịch bản",
    "mc_bot_session_start": "bot join server, let a bot join, bot stays online, control a bot, play with a bot, điều khiển bot, bot ở trong server",
    "mc_bot_session_action": "make the bot walk, bot send chat, bot click, bot di chuyển, cho bot nói",
    "mc_bot_session_stop": "disconnect the bot, bot leave, cho bot thoát, dừng bot",
    "mc_bot_capture_timelapse": "quay lại cảnh bot chơi, video of the bot session, timelapse",
    "mc_bot_inspect_session": "draw inventory state, status card, vẽ trạng thái bot",
    "mc_bot_visual_diff": "compare two menus, what changed in the gui, so sánh hai ảnh, so sánh menu",
    "mc_bot_plan_resources": "how many bots can i run, memory for bots, chạy được bao nhiêu bot, ram cho bot",
    "mc_bot_plan_multiserver_mesh": "bots over several servers, bot nhiều server",
    "mc_bot_plan_soak_test": "long test for memory leaks, soak test, overnight test, test qua đêm, test lâu dài",
    "mc_bot_generate_docker_grid": "bots in docker, bot docker",
    "mc_bot_generate_cloud_deploy": "bots in the cloud, fly.io, kubernetes, bot trên cloud",
    "mc_bot_generate_fabric_capture_script": "real game screenshot, record the real client, chụp màn hình game, quay game thật, real picture of my menu, real picture from inside the game, picture from inside the game, chụp ảnh trong game, chụp ảnh menu trong game, ảnh thật trong game",
    # reports
    "mc_kit_self_doctor": "tool does not work, is everything installed, missing program, check my computer, kiểm tra máy, thiếu phần mềm, công cụ không chạy",
    "mc_suite_full_ecosystem_doctor": "check all companion tools, everything installed, kiểm tra tất cả công cụ",
    "mc_suite_catalog": "command line tools, companion tools, mcstage, foliascan, packmerge, công cụ đi kèm",
    "mc_suite_orchestrate": "run mcstage, run foliascan, run packmerge, merge two resource packs, gộp resource pack, two texture packs into one, make them one pack, combine two texture packs, merge texture packs, gộp hai pack, ghép hai pack, gộp 2 pack thành 1",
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
    "mc_qa_generate_release_notes": "changelog, release notes, what is new, ghi chú phát hành, viết changelog, what is new in the update, text about the update, update post, tell players what changed, có gì mới trong bản cập nhật, cái mới trong bản cập nhật, những cái mới trong bản, giới thiệu bản cập nhật, có gì mới trong bản update, bài viết update",
    "mc_publish_compile_bundle": "publish my pack, publish my map, đăng map, chia sẻ map, spigotmc page, modrinth page, hangar listing, builtbybit, publish my plugin, sell my plugin, đăng plugin, bán plugin, bài đăng plugin",
}

# Needs that no tool of the list serves, but a guide with a script of its own. Read without accents. (what it is, guide, first command, patterns, never beside)
_WHO = r"(?:some ?(?:body|one)|any ?(?:body|one)|strangers?|a (?:stranger|newcomer|new player|kid|child|tester|play ?tester)|new players?|real players?|other people|people|nguoi la|ai do|ai khac|nguoi moi|ai|nguoi choi moi|nguoi khac|mot nguoi|dua nao)"
GUIDES = (
    ("a test player with a mind of his own: a stranger plays the map for some minutes and says what is broken, confusing or fun", "references/player-with-a-mind.md", "python3 scripts/player.py evening, in the project folder and with the full path of the script; the guide says what to do first",
     re.compile(rf"\b(?:let|have|get|ask|find|want|need|invite) (?:\w+ )?{_WHO} (?:to )?(?:play|try|test|walk)|\b{_WHO} (?:to )?(?:play|try|test) (?:out )?(?:my|our|the|this|it)\b|\bplay ?test|\b(?:is|was) (?:(?:my|our|the|this) (?:\w+ )?)?(?:it|map|server|sv|spawn|lobby|hub|game|world|island|shop|quests?)(?: \w+){{0,2}} (?:fun|boring|confusing|good enough)\b"
                rf"|\bwould (?:people|players|anyone|they) (?:like|enjoy|understand|come back)|\bwhat (?:do|would|will) (?:new )?(?:players|people|strangers) (?:think|not understand|find)|\b(?:cho|nho|kiem|moi|tim) (?:\w+ )?{_WHO} (?:vao |vo )?(?:choi|thu)|\b{_WHO} (?:vao )?choi thu\b"
                r"|\bchoi (?:thu )?(?:co )?(?:vui|chan|hay) (?:khong|ko|k|hong|hem)\b|\b(?:map|sv|server|game|spawn)(?: \w+){0,3} (?:co )?(?:vui|chan|hay|de hieu|kho hieu) (?:khong|ko|k|hong|hem|chua)\b|\bnguoi moi (?:\w+ ){0,3}(?:hieu|biet)(?: \w+){0,2} (?:khong|ko|gi)\b"),
     re.compile(r"\b(?:bots?|gia|fake|command|lenh|plugin|join|phone|cannot|cant|loi|error|crash|100|50|hundred|how many|bao nhieu)\b")),
    ("a light test newcomer on a safe copy of a finished server: does he come in, do menu, island and shop answer, is the rest refused; no window and no model needed", "references/autonomous-bot-qa.md", "python3 scripts/server_setup.py visit FOLDER, own steps with --do; the guide says which, section 4",
     re.compile(r"\b(?:test|fake|light|pretend) ?(?:player|newcomer|visitor)s? (?:\w+ ){0,3}(?:visit|join|come|go|enter|look around|click)|\b(?:visit|try|test|check) (?:\w+ ){0,3}(?:finished|whole) (?:server|sv)\b"
                r"|\b(?:nguoi choi thu|khach thu|nguoi thu) (?:\w+ ){0,2}vao\b|\bcho (?:\w+ ){0,3}(?:nguoi choi thu|khach thu) \w+|\bchay thu (?:ban sao )?(?:server|sv)\b"),
     re.compile(r"\b(?:plugin|mod|bots|100|50|hundred|load|lag|upgrade|update|nang cap)\b")),
)


def guides(need: str) -> list[dict[str, str]]:
    """[{"about", "guide", "run"}] when a script with a guide of its own does it better than any tool of the list."""
    said = plain(need)
    return [{"about": about, "guide": guide, "run": run} for about, guide, run, wanted, other in GUIDES if wanted.search(said) and not other.search(said) and (Path(__file__).resolve().parents[1] / guide).is_file()]


# Words that say nothing about which tool is meant.
_STOP = set("""
a an and any are as at be been but by can could do does doing for from get got give had has have help hey how i if im
in is it its just know make me my need not of on one or our please should show so some that the their them there they
this to too try up use want was way we what when where which who why will with without wont work works would you your
ai anh ban bi cac cai can cho co con cua cung dang de di duoc em gi giup hay khi khong la lai lam len minh mot muon
nay nhu nhung nhieu no o qua roi sao se tai the thi toi tren trong tu va vao ve viet voi xem
minecraft mc server plugin tool tools check return returns file files text itself himself even list
""".split())
# Different words for one idea; both the need and the tools are read this way.
_SAME = {
    "thru": "through", "enter": "join", "connect": "join", "vào": "join", "vô": "join", "players": "player",
    "ppl": "player", "people": "player", "bungee": "bungeecord", "waterfall": "bungeecord", "textures": "texture",
    "worlds": "world", "pics": "picture", "freeze": "lag", "laggy": "lag", "stutter": "lag", "stutters": "lag",
    "phone": "bedrock", "mobile": "bedrock", "điện thoại": "bedrock", "đt": "bedrock", "sv": "server", "sever": "server",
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
_RESULT_WORDS = set("report result summary proof compare storyboard gif webhook scorecard markdown html release "
                    "bao ket".split())
# The look reader passes over these words; here they are what a need is about.
_TOPICS = {"spawn", "world", "join", "player"}
# Right as they are, although they look like a word of the tools: "crafty", "status", "world", "folder".
_NO_TYPO = {"craft", "statue", "sword", "older", "holder", "build", "builder", "store", "story", "score", "clean", "train", "trail", "price", "prison", "season", "minion", "minute", "mission", "friend", "event", "elevator", "banner", "seat", "chair"}
_ENDINGS = ("ing", "ies", "ed", "es", "s")
# How much has to speak for a tool: the part of the telling words of the need that it explains. Who has trouble tells a story around
# the one word that counts ("it lags every evening when my cousins are on"), so there less is enough.
FITS = {"long phrase": 0.15, "phrase": 0.3, "one word": 0.5, "words": 0.6}
FITS_IN_TROUBLE = {"long phrase": 0.1, "phrase": 0.15, "one word": 0.2, "words": 0.45}
# With one of these a sentence is about trouble or a check, not a wish for something new.
_TROUBLE = re.compile(r"\b(error|errors|broken|crash\w*|lag\w*|audit|fix|why|wrong|cant|cannot|dont|doesnt|didnt|isnt|wont|fail\w*|bug\w*|problem|issue|kick\w*|conflict\w*|leak\w*|slow|corrupt\w*|missing|stuck|tps|mspt|someone else\w*|for free|exploit\w*|dupe\w*|config|validate|test|"
                      r"loi|hong|bi|kiem tra|tai sao|sao lai|khong duoc|khong vao|khong chay|khong hien|khong load|cau hinh|log|do ruc|van|sap|giat|nham)\b")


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


class Word(str):
    """A word without accents and ending, for comparing; `said` keeps its accents, or is empty when it has none."""

    said: str = ""


def _sequence(text: str) -> list[Word]:
    """All words in order, with one word per idea."""
    text = unicodedata.normalize("NFC", re.sub("['’`]", "", text.lower()))
    for word, same in _SAME.items():
        if not word.isascii():  # one Vietnamese syllable loses its meaning without the accents, two keep it
            text = re.sub(rf"(?<!\w)(?:{word}{'|' + plain(word) if ' ' in word else ''})(?!\w)", same, text)
    text = re.sub(r"\bcan ?not\b", "cant", text)
    out = []
    for word in re.findall(r"[^\W_]+", text):
        bare = plain(word)
        found = Word(_stem(_SAME.get(bare, bare)))
        found.said = "" if word.isascii() else word
        out.append(found)
    return out


def _alike(typed: Word, meant: Word) -> bool:
    """The same word. Accents count when both have them: "lợi" is not "lỗi", but "loi" may be either."""
    return typed == meant and (not typed.said or not meant.said or typed.said == meant.said)


def _words(text: str) -> list[Word]:
    return [word for word in _sequence(text) if word not in _STOP_STEMS and len(word) > 1]


_STOP_STEMS = _STOP | {_stem(word) for word in _STOP}
_PRODUCT_STEMS = {_stem(word) for word in _PRODUCTS}


@lru_cache(maxsize=None)
def _phrases(name: str) -> tuple[tuple[Word, ...], ...]:
    """What people say, as written and as typed without accents ("vào" is "join", "vao" is not)."""
    out = {}
    for phrase in KEYWORDS.get(name, "").split(","):
        if phrase.strip():
            for form in (_sequence(phrase), _sequence(plain(phrase))):
                out.setdefault(tuple(map(str, form)), tuple(form))
    return tuple(out.values())


@lru_cache(maxsize=2)
def _idle(known: frozenset[str] = frozenset()) -> frozenset[str]:
    """Words of the kit's own list that say nothing ("đẹp", "nice", "please"): they neither help nor count as not understood.
    A Vietnamese one that looks like a word of the tools without its accents ("bớt" and "bot") is left out."""
    try:
        from mckit_themes import IDLE
    except ImportError:  # the search also works alone
        return frozenset()
    english = {_stem(word) for word in IDLE if word.isascii()}
    vietnamese = {_stem(part) for word in IDLE if not word.isascii() for part in plain(word).split()}
    return frozenset(english | vietnamese - known) - _TOPICS


@lru_cache(maxsize=4)
def _index(tools: tuple[tuple[str, str, str], ...]) -> tuple[dict[str, Counter[str]], dict[str, float]]:
    """Return per tool the weight of each word, and for each word how telling it is.

    A single syllable of a Vietnamese phrase means nothing ("cho" of "chợ", "mua" of "mua rẻ bán đắt"), so of these phrases
    only the English words in them count alone. The whole phrase counts in rank().
    """
    english = {word for name, title, description in tools for text in (name.removeprefix("mc_").replace("_", " "), title, description) for word in _words(text)}
    english |= {word for name in KEYWORDS for phrase in KEYWORDS[name].split(",") if phrase.isascii() for word in _words(phrase)}
    weights: dict[str, Counter[str]] = {}
    for name, title, description in tools:
        found: Counter[str] = Counter()
        said = " ".join(phrase if phrase.isascii() else " ".join(w for w in _words(phrase) if w in english and len(w) > 3) for phrase in KEYWORDS.get(name, "").split(","))
        for text, weight in ((name.removeprefix("mc_").replace("_", " "), 1.5), (title, 1.5), (description, 0.7), (said, 1.5)):
            for word in set(_words(text)):
                found[word] = max(found[word], weight)
        weights[name] = found
    documents = Counter(word for found in weights.values() for word in found)
    return weights, {word: math.log(1 + len(tools) / count) for word, count in documents.items()}


def _place(words: list[Word], phrase: tuple[Word, ...]) -> list[int] | None:
    """Where the phrase occurs in order. Up to two other words may stand between two of its words, three in a long phrase; the two
    syllables of a Vietnamese word stand together ("dòng đỏ" is not in "đồng bộ túi đồ")."""
    together = len(phrase) == 2 and phrase[0].said and phrase[1].said
    room = 1 if together else 3 + (len(phrase) > 3)
    for start, word in enumerate(words):
        if not _alike(word, phrase[0]):
            continue
        places = [start]
        for wanted in phrase[1:]:
            at = next((i for i in range(places[-1] + 1, min(len(words), places[-1] + 1 + room)) if _alike(words[i], wanted)), None)
            if at is None:
                break
            places.append(at)
        else:
            return places
    return None


def _wished(need: str) -> set[str] | None:
    """The words of a wish for a kind of server, or for something the kit does not make. None when it is neither."""
    try:
        import server_kinds
        found = server_kinds.read(need)
        table = server_kinds.table()["features"]
    except (ImportError, OSError, ValueError, KeyError):  # an old installation without the table
        return None
    said: list[str] = [w for kind in found["kinds"] if kind["id"] == found["kind"] and found["how_sure"] != "guess" for w in kind["words"]]
    said += [f["words"] for f in found["features"] if table[f["id"]]["have"] == "no"]
    if said and found["options"].get("phones"):
        said.append("phone console players")                               # for whom it is
    return {word for text in said for word in _sequence(text)} or None


def rank(definitions: Iterable[dict[str, Any]], need: str) -> list[tuple[float, dict[str, Any]]]:
    """Return (score, definition) of every tool for which enough speaks, best first. Empty: nothing fits."""
    by_name = {tool["name"]: tool for tool in definitions}
    asked = re.sub(r"\W+", "_", need.strip().lower())
    weights, telling = _index(tuple((tool["name"], tool["title"], tool["description"]) for tool in by_name.values()))
    everything = _sequence(need)
    unknown = max(telling.values(), default=1.0)
    wanted: dict[str, str] = {}  # the word of the tools: as it was said
    for word in dict.fromkeys(_words(need)):
        meant = word
        if word not in telling and len(word) >= 5 and word not in _NO_TYPO:
            meant = next(iter(difflib.get_close_matches(word, telling, n=1, cutoff=0.82)), word)
        wanted[meant] = word
    # A Vietnamese word has about two syllables, so one syllable nobody knows weighs half.
    syllables = {_stem(plain(word)) for word in re.findall(r"\w+", need.lower()) if not word.isascii()}
    idle = _idle(frozenset(telling))
    vietnamese = bool(syllables) or sum(word in idle for word in everything) > len(everything) / 2
    said = {word: telling.get(word, unknown) * (0.5 if vietnamese and word not in telling else 1) for word in wanted if not word.isdigit()}
    trouble = bool(_TROUBLE.search(re.sub(r"\b(?:(?:no|not|without|khong|ko|khoi|het) lag|(?:dont|do not) want)\b", "", plain(need))))      # "no lag" is a wish
    enough = FITS_IN_TROUBLE if trouble else FITS
    wish = _wished(need) if asked not in by_name and not trouble else None
    ranked, others = [], []
    for name, tool in by_name.items():
        words = [word for word in wanted if word in weights[name]]
        score = sum(weights[name][word] * telling[word] for word in words)
        # A whole phrase people use is much stronger evidence than single words. A phrase inside another one counts once.
        explained: set[int] = set()
        points, longest = [], 0
        for phrase in sorted(_phrases(name), key=len, reverse=True):
            places = _place(everything, phrase)
            if places and not set(places) <= explained:
                explained |= set(places)
                points.append(3.0 + 3.0 * len(phrase))
                longest = max(longest, len(phrase))
        score += sum(sorted(points, reverse=True)[:3])
        # The product must be what the tool is about, not something its description mentions.
        products = [word for word in wanted if word in _PRODUCT_STEMS]
        about = sum(weights[name][word] >= 1.5 for word in products)
        score = score + 5.0 * about if about or not products else score * (1 if longest > 2 else 0.5)
        if name in _REPORTS and not _RESULT_WORDS & set(everything):
            score *= 0.4
        if name == asked:
            ranked.append((score + 100, tool))
            continue
        if score <= 1.5:
            continue
        in_phrases = {everything[i] for i in explained}
        strong = [word for word in words if weights[name][word] >= 1.5 and wanted[word] not in idle]
        beside = len({wanted[word] for word in strong} - (wish or set()))
        if wish and beside < 2 and (longest < 2 or in_phrases <= wish | idle | _STOP_STEMS):
            continue  # all that speaks for this tool is the wish itself: "auction house" is no config to check
        mine = sum(weight for word, weight in said.items() if word in strong or wanted[word] in in_phrases)
        other = sum(weight for word, weight in said.items() if word not in strong and wanted[word] not in in_phrases and wanted[word] not in idle)
        if longest > 1:
            mine = max(mine, 1.5 * longest)  # "đưa file lên server": every word alone says little, together they say it
        share = mine / (mine + other) if mine else 0.0
        way = "long phrase" if longest > 2 else "phrase" if longest == 2 else "one word" if longest else "words"
        fits = share >= enough[way] and (longest or len(strong) >= 2 or about and trouble)
        (ranked if fits else others).append((score, tool))
    if ranked:  # one fits, so the next best may be shown beside it
        least = min(3.0, 0.2 * max(score for score, _ in ranked))
        others = [(score, tool) for score, tool in others if score >= least]
    ranked.sort(key=lambda item: (-item[0], item[1]["name"]))
    others.sort(key=lambda item: (-item[0], item[1]["name"]))
    return ranked + others if ranked else []
