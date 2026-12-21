# Salyyy Minecraft Kit (v10.5.0 GRAND FLAGSHIP — 108 MCP Tools · Aseprite → Resource Pack · Deploy Nexo/CraftEngine · Mod Fabric/NeoForge · Catalog API 20 Plugin · 7 Biểu Đồ PNG · 10-Engine Lab · 15 Bot Presets · BossBar/ActionBar/GUI QA!)

[English (README.md)](README.md) · [**Hướng Dẫn Cài**](https://salyys1.github.io/minecraftkit/) · [**Showcase Model 3D**](https://salyys1.github.io/minecraftkit/showcase.html) · [Tài Liệu](https://salyys1.github.io/minecraftkit/docs.html) · [Hướng Dẫn Hosting 2FA & SFTP](docs/HOSTING_2FA_SFTP_GUIDE.md) · [Benchmark Tối Ưu RAM Bot](docs/BOT_OPTIMIZATION_BENCHMARKS.md) · [Chiến Lược Cộng Đồng](docs/GROWTH_STRATEGY.md)

[![CI](https://github.com/SalyyS1/minecraftkit/actions/workflows/ci.yml/badge.svg)](https://github.com/SalyyS1/minecraftkit/actions/workflows/ci.yml)
[![Version: v10.5.0](https://img.shields.io/badge/version-v10.5.0-blue)](https://github.com/SalyyS1/minecraftkit/releases/tag/v10.5.0)
[![Protocol: MCP JSON-RPC 2.0](https://img.shields.io/badge/MCP-108%20Tools-1f6feb)](https://modelcontextprotocol.io)

Bộ công cụ **AI Engineering, Autonomous Bot QA & Server Ops** toàn diện cho hệ sinh thái Minecraft (`Paper`, `Folia`, `Purpur`, `Velocity`, `Geyser/Bedrock`, `Fabric`, `MythicMobs`, `MMOItems`, `ModelEngine`, `Skript`, `WorldGuard`) với **108 công cụ MCP chuẩn JSON-RPC 2.0**, **14 lệnh/kỹ năng `/mc:*`**, **Bot Kiểm Thử Tự Động siêu nhẹ (~18–42 MB RAM/bot, không cần mở app Minecraft, không chiếm màn hình)**, **7 biểu đồ PNG tự động đính kèm vào chat (TPS, Entity Lag, Chunk Density, JVM Heap, GC Pause, Bot Load-Test, Executive Release Scorecard)**, **Bảng Điểm Quyết Định Ra Mắt GO/NO-GO**, **6 mẫu Cloud/Docker chống nổ RAM (gồm cả Oracle Cloud Always-Free 24 GB ARM64 miễn phí $0/tháng)**, **Kết nối Hosting/VPS có 2FA TOTP & SFTP ngầm (có rollback `.mckit.bak` tự động)**, **Plugin/Mod Companion Java 21**, và **tích hợp trọn bộ 10 repo Minecraft của SalyVn / Salyyy**.

```mermaid
flowchart LR
  AI["Trợ lý AI (Claude Code / Cursor / Codex)"] -->|JSON-RPC 2.0 Stdio| MCP["MinecraftKit MCP Server (108 Tools)"]
  MCP --> BOT["Tier-1 Bot Protocol (18-42 MB RAM, 0 GUI)"]
  MCP --> VIS["Tier-2 Docker/Xvfb + Fabric Visual Mod (/pack-status)"]
  MCP --> OPS["Hosting 2FA TOTP + SFTP + RCON + Systemd/DR"]
  MCP --> BRIDGE["mckit-bridge-plugin (127.0.0.1 TPS/Entities/Chunks/Memory)"]
  BOT -->|Tự Auth + Ảnh PNG / GIF / Visual Diff| AI
  BRIDGE -->|7 Biểu Đồ PNG + Bộ Đệm Lỗi SEVERE| AI
```

## Vì Sao Không Cần Mở 10 Tab Minecraft?

| Chế độ kiểm thử | RAM cho 10 Bot | Chiếm màn hình? | Phù hợp cho |
| :--- | :--- | :--- | :--- |
| **10 Tab Minecraft Desktop** | ~26.0 GB (nổ máy!) | Có (cướp focus liên tục) | Không nên dùng |
| **Tier-1 Headless Protocol (`bot/` + `mc_proto_client.py`)** | **~180–420 MB** | **Không (0 GUI)** | AuthMe/nLogin, lệnh, Shop/GUI, Inventory, Scoreboard, Stress Test |
| **Tier-2 Hybrid (1 Docker/Xvfb Visual + 9 Protocol)** | **~1.3 GB** | **Không (chạy ngầm)** | Kiểm tra Shader GLSL, Resource Pack 3D, quay GIF/MP4 |

## Các Nhóm Tính Năng Cốt Lõi (v10.5.0 GRAND FLAGSHIP)

1. **Bot Kiểm Thử Tự Động Không Chiếm Màn Hình (`bot/`, `mc_bot_*`)**:
   - Tự join server Java (`1.20.4`–`26.3`, kiểm tra ma trận ViaVersion/ViaBackwards/Geyser qua `mc_bot_probe_protocol_matrix`) & Bedrock/Geyser UDP (`mc_bot_ping_bedrock`).
   - Tự nhận diện thông báo **Tiếng Việt & Tiếng Anh** của AuthMe / nLogin / OpeNLogin / LimboAuth, tự gõ `/register` `/login` và **luôn che mật khẩu thành `[REDACTED_PASSWORD]`**.
   - Hỗ trợ đầy đủ hành động theo **Stages** hoặc **Tự do nhiều lượt (`mc_bot_session_*`)**: gửi lệnh, di chuyển (`move`), bấm slot GUI (`click_slot`), kiểm tra Chat / GUI / Inventory / Scoreboard, tự chụp **PNG giao diện**, **so sánh pixel Visual Diff (`mc_bot_visual_diff`)**, **ghép Storyboard PNG + Animated GIF (`mc_bot_record_stage_gif`)**, và **quay video MP4 (`mc_bot_capture_timelapse`)** trả thẳng vào khung chat AI!
   - Bộ chạy Pool đa bot (`bot/pool-runner.mjs`) có giới hạn chống tràn RAM (`max 25`), độ trễ giãn nhịp join và thống kê `p50/p95` + tổng RSS MB.
2. **Kết Nối Hosting / VPS (Có 2FA TOTP), RCON & SFTP Ngầm (`mc_hosting_*`, `mc_sftp_operations`, `mc_ops_*`)**:
   - Kết nối không chiếm màn hình tới **Pterodactyl, Pelican, Crafty Controller, PufferPanel, Multicraft** bằng domain, tài khoản/API key và mã **2FA TOTP chuẩn RFC 6238**.
   - **Kho Profile mã hoá quyền `chmod 0600` (`mc_ops_profile_vault`)**: lưu cấu hình một lần, hỗ trợ `env:TEN_BIEN`, tự ẩn mọi mật khẩu/token/secret.
   - **SFTP an toàn**: đọc `logs/latest.log` lọc lỗi, vá config có backup `.mckit.bak`, đẩy file `.jar` theo cơ chế atomic + SHA-256.
   - **VPS Anti-OOM & Docker Stack**: tính toán cờ JVM G1GC / Generational ZGC chống OOM, quy tắc tường lửa `ufw` (`mc_ops_vps_ssh_preflight`), và sinh trọn bộ `docker-compose` (`mc_ops_generate_docker_stack`).
3. **Companion Plugin & Fabric Client Mod (`bridge-plugin/`, `client-mod/`)**:
   - **`mckit-bridge-plugin`** (Paper/Folia Java 21, chỉ mở cục bộ `127.0.0.1:25590` xác thực `X-MCKit-Token`): đọc TPS/MSPT, **lịch sử TPS 60 giây tự vẽ biểu đồ PNG sparkline gửi vào chat**, **top 10 thực thể gây lag theo từng thế giới (`/api/v1/entities`)**, GUI đang mở của người chơi, và bộ đệm lỗi `SEVERE`.
   - **`mckit-client-mod`** (Fabric + Docker Xvfb): chụp ảnh khung hình 3D ngầm và thu thập lỗi tải Resource Pack / Shader (`/api/v1/errors`).
4. **Bộ Kiểm Toán Toàn Diện Không Cần Khởi Động Server (`mc_audit_*`, `mc_world_audit_integrity`)**:
   - Kiểm tra file thế giới Anvil `.mca` & `level.dat`, lỗ hổng dupe/exploit, bảo mật Velocity/Paper/Geyser forwarding, quyền LuckPerms RBAC, HikariCP/SQL pool, hồ sơ lag Spark/Timings, Datapack 1.21+, và Shader GLSL 1.21+.
5. **Tích Hợp Trọn Bộ 10 Repo Minecraft Của SalyVn (`mc_suite_full_ecosystem_doctor`, `mc_qa_run_full_lifecycle`)**:
   - `mcstage`, `shadersmith`, `packmigrate`, `packmerge`, `glyphsmith`, `pluginscope`, `serverdoctor`, `foliascan`, `rp-engine`, `texlab` + **41.887 API plugin RPG offline** (`ModelEngine`, `MMOItems`, `MMOCore`, `MythicCrucible`, `MythicDungeons`...).
6. **Nội Dung Tùy Biến, Mod & Catalog API Mới (v10.5.0)**:
   - **Aseprite → Resource Pack (`mc_aseprite_*`, `mc_pack_validate_textures`)**: vẽ/sửa pixel art bằng Aseprite chạy ngầm, xuất texture item, animation `.mcmeta`, GUI sprite, glyph font, equipment layer, trim pattern và kiểm tra texture của pack.
   - **Deploy Nexo / CraftEngine / ItemsAdder (`mc_pack_deploy_custom_content`)**: từ pack vanilla + spec item sinh config gốc của plugin, có `plan` (diff), `apply` (sao lưu trước khi ghi), `rollback`, đích local hoặc SFTP và reload qua RCON tùy chọn.
   - **Phát triển mod Fabric & NeoForge (`mc_mod_*`)**: lấy phiên bản toolchain trực tiếp từ nguồn chính thức, tạo khung dự án theo template chính thức và kiểm tra tĩnh file jar mod (metadata, mixin, an toàn client/server, mức Java).
   - **Catalog API 20 plugin server phổ biến** (LuckPerms, Vault, PlaceholderAPI, WorldGuard, WorldEdit, Citizens, ProtocolLib, Geyser, MythicMobs, CraftEngine, Skript...) trích từ artifact Maven công khai được ghim SHA-256, tra cứu qua `mc_search_api`.

## Cài Đặt Nhanh (1 Dòng)

> Bản trên npm và GitHub Releases là v10.5.0. Muốn có cẩm nang và công cụ làm model mới nhất, hãy cài từ bản clone theo [hướng dẫn cài](https://salyys1.github.io/minecraftkit/).

```bash
npx minecraftkit install --target both
npx minecraftkit mcp --print-config
```

Cấu hình MCP cho **Claude Code / Cursor / Windsurf / Antigravity / Codex**:

```json
{
  "mcpServers": {
    "minecraftkit": {
      "command": "npx",
      "args": ["-y", "minecraftkit", "mcp"]
    }
  }
}
```
