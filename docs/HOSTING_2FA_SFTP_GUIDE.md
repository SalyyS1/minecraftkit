# Hosting panels with 2FA and SFTP

Connect MCKit to Pterodactyl, Pelican, Crafty Controller, PufferPanel, Multicraft or a Linux VPS without opening a browser. The tools show the plan first; they send something only with `dry_run=false`.

> **Tiếng Việt:** Hướng dẫn kết nối MCKit tự động tới Hosting Panel (hỗ trợ cả **TOTP 2FA**) và **VPS SFTP** hoàn toàn chạy ngầm, không chiếm màn hình, tự động ẩn mật khẩu/token và tạo bản sao lưu `.mckit.bak` trước khi sửa file.

---

## 1. How your data is protected

| Safeguard | How MCKit Enforces It |
|---|---|
| **Local Vault (`chmod 0600`)** | `mc_ops_profile_vault` stores profiles only on your machine with strict owner-only permissions and **always returns masked values** (`****`) to AI chat. |
| **RFC 6238 TOTP 2FA** | Pure-Python HMAC-SHA1 6-digit OTP generator (`mc_hosting_connect_plan`) computes live 2FA codes locally from `env:MCKIT_TOTP_SECRET` without opening a browser or phone app. |
| **Atomic JAR Swaps** | `mc_sftp_operations` uploads to `.tmp`, verifies SHA-256 checksum, then atomically renames into `plugins/` so a mid-upload crash never corrupts your server. |
| **Automatic `.mckit.bak` Rollback** | Config edits automatically save a timestamped `.mckit.bak` backup before patching. |
| **Loopback-Only Companion Bridges** | `mckit-bridge-plugin` (`127.0.0.1:25590`, including live `/api/v1/threads` deadlock telemetry) and `mckit-visual-client-mod` (`/api/v1/captures`, `/api/v1/render-metrics`, `/api/v1/pack-status`) bind strictly to localhost with constant-time `X-MCKit-Token` verification. |

---

## 2. Quick Setup — Pterodactyl / Pelican / Crafty Panel (+ 2FA)

1. Export credentials in your local shell (never paste raw secrets into public repos):
   ```bash
   export MCKIT_PANEL_URL="https://panel.yourdomain.net"
   export MCKIT_PANEL_KEY="ptlc_your_client_api_key"
   export MCKIT_TOTP_SECRET="JBSWY3DPEHPK3PXP"   # optional if panel enforces TOTP 2FA
   ```
2. Save a named profile once via MCP:
   ```json
   {
     "tool": "mc_ops_profile_vault",
     "arguments": {
       "action": "save",
       "profile_name": "prod-survival",
       "panel_type": "pterodactyl",
       "panel_domain": "panel.yourdomain.net",
       "sftp_host": "node1.yourdomain.net",
       "sftp_port": 2022,
       "sftp_username": "srv_abcd1234"
     }
   }
   ```
3. Run headless server power/console actions or backup freshness checks:
   - `mc_hosting_server_action` (`status`, `start`, `restart`, `stop`, `command`)
   - `mc_hosting_backup_verify` (flags stale or truncated archives before deployment)

---

## 3. Atomic SFTP Deployment & Safe Log Tailing

Use `mc_sftp_operations` with IP/domain, port (`22` for VPS, `2022` for Pterodactyl Wings), username, and password/key from env:

- **List server tree**: `operation="list"`, `remote_path="/plugins"` (or via hosting panel API: `mc_hosting_server_action` with `action="list_files"`, `directory="/plugins"`)
- **Tail `latest.log` with SEVERE highlights**: `operation="tail_log"`, `remote_path="/logs/latest.log"`, `tail_lines=80`
- **Safe config patch (auto `.mckit.bak`)**: `operation="patch_config"`, `remote_path="/plugins/MyRPG/config.yml"`
- **Atomic plugin JAR deploy & SHA-256 verification**: `operation="deploy_jar"`, `local_path="build/libs/MyRPG.jar"`, `remote_path="/plugins/MyRPG.jar"` followed by `operation="verify_jar"` (asserts `PK\x03\x04` ZIP/JAR header + remote SHA-256 match)
- **Remote Anvil World Integrity Stat (`stat_world`)**: `operation="stat_world"`, `remote_path="/world"` (checks remote `level.dat` GZIP header, `session.lock` state, and `region/*.mca` 4096-byte sector alignment headlessly)

Your assistant finds and runs these tools by itself; there is nothing to switch on. Without the MCP server, `python scripts/mckit.py tool change <name> --json '{...}'` runs those that act on the server, and `tool run` the others.
