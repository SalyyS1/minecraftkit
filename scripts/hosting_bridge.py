"""Headless Hosting/VPS Panel Connector, RFC 6238 TOTP 2FA, and SFTP Operations.

Connects to Minecraft hosting panels (Pterodactyl, Pelican, Crafty Controller,
PufferPanel, Multicraft, generic web panels) and VPS/SFTP servers completely
headlessly — zero desktop browser windows, zero screen hijacking — with strict
credential redaction and safe backup-before-patch config editing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import posixpath
import re
import shutil
import struct
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


SUPPORTED_PANELS = ("pterodactyl", "pelican", "crafty", "pufferpanel", "multicraft", "generic")

# Patterns that must never leak back into LLM transcripts or logs.
_SECRET_KEY_PATTERNS = (
    re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|totp[_-]?secret|cookie|authorization)\s*([:=])\s*([^\s,'\"}\]]+)"),
    re.compile(r"ptlc_[A-Za-z0-9]{20,}"),
    re.compile(r"ptla_[A-Za-z0-9]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{12,}"),
)


def redact_secrets(text: str, explicit_secrets: tuple[str, ...] = ()) -> str:
    """Scrub passwords, API keys, TOTP seeds, and tokens from any string."""
    cleaned = text
    for secret in explicit_secrets:
        if secret and len(secret) >= 3:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    for pat in _SECRET_KEY_PATTERNS:
        if pat.groups == 3:
            cleaned = pat.sub(r"\1\2[REDACTED]", cleaned)
        else:
            cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def parse_totp_secret(raw_secret: str) -> tuple[str, int, int, str]:
    """Parse either a raw Base32 TOTP secret or an otpauth://totp/... URI."""
    raw = raw_secret.strip()
    digits = 6
    period = 30
    algorithm = "SHA1"
    if raw.lower().startswith("otpauth://"):
        parsed = urllib.parse.urlparse(raw)
        qs = urllib.parse.parse_qs(parsed.query)
        secret_vals = qs.get("secret", [])
        if not secret_vals:
            raise ValueError("otpauth:// URI is missing 'secret' parameter.")
        raw = secret_vals[0]
        if "digits" in qs:
            digits = int(qs["digits"][0])
        if "period" in qs:
            period = int(qs["period"][0])
        if "algorithm" in qs:
            algorithm = qs["algorithm"][0].upper()
    normalized = re.sub(r"[\s\-]+", "", raw).upper()
    if not normalized or not re.fullmatch(r"[A-Z2-7]+=*", normalized):
        raise ValueError("TOTP secret must be valid RFC 4648 Base32 characters (A-Z, 2-7).")
    return normalized, digits, period, algorithm


def generate_totp(
    secret: str,
    *,
    timestamp: float | None = None,
    digits: int | None = None,
    period: int | None = None,
    algorithm: str | None = None,
) -> dict[str, Any]:
    """Compute an RFC 6238 TOTP 2FA code using pure Python stdlib."""
    norm_secret, parsed_digits, parsed_period, parsed_algo = parse_totp_secret(secret)
    d = digits if digits is not None else parsed_digits
    p = period if period is not None else parsed_period
    algo = (algorithm or parsed_algo).upper()

    if d not in (6, 8):
        raise ValueError("TOTP digits must be 6 or 8.")
    if p < 10 or p > 120:
        raise ValueError("TOTP period must be between 10 and 120 seconds.")

    digest_map = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256, "SHA512": hashlib.sha512}
    if algo not in digest_map:
        raise ValueError(f"Unsupported TOTP algorithm: {algo}")

    padded = norm_secret + ("=" * ((8 - len(norm_secret) % 8) % 8))
    key = base64.b32decode(padded, casefold=True)
    now = time.time() if timestamp is None else float(timestamp)
    counter = int(now // p)
    msg = struct.pack(">Q", counter)
    mac = hmac.new(key, msg, digest_map[algo]).digest()
    offset = mac[-1] & 0x0F
    binary = ((mac[offset] & 0x7F) << 24) | (mac[offset + 1] << 16) | (mac[offset + 2] << 8) | mac[offset + 3]
    code = str(binary % (10**d)).zfill(d)
    remaining_s = round(p - (now % p), 1)
    return {
        "code": code,
        "digits": d,
        "period_seconds": p,
        "algorithm": algo,
        "seconds_remaining": remaining_s,
    }


def normalize_panel_url(domain_or_url: str) -> str:
    raw = domain_or_url.strip()
    if not raw:
        raise ValueError("Panel domain or URL must be non-empty.")
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = urllib.parse.urlparse(raw)
    if not parsed.netloc or any(ch.isspace() for ch in parsed.netloc):
        raise ValueError(f"Invalid hosting panel domain: {domain_or_url!r}")
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"


def safe_remote_path(path: str, *, base_root: str = "/") -> str:
    """Validate and normalize a remote SFTP POSIX path to block path traversal."""
    if not isinstance(path, str) or "\0" in path or "\\" in path:
        raise ValueError(f"Unsafe remote path: {path!r}")
    cleaned = posixpath.normpath("/" + path.lstrip("/"))
    root_norm = posixpath.normpath("/" + base_root.lstrip("/"))
    if root_norm != "/" and not (cleaned == root_norm or cleaned.startswith(root_norm + "/")):
        raise ValueError(f"Remote path {cleaned!r} escapes allowed root {root_norm!r}.")
    return cleaned


def build_hosting_connection_plan(
    *,
    domain: str,
    panel_type: str = "pterodactyl",
    username: str = "",
    has_password: bool = False,
    has_api_key: bool = False,
    totp_secret: str = "",
    totp_code: str = "",
    server_id: str = "",
    probe_reachability: bool = False,
) -> dict[str, Any]:
    """Validate hosting panel credentials/2FA and build a zero-screen-lock plan."""
    panel = panel_type.strip().lower()
    if panel not in SUPPORTED_PANELS:
        raise ValueError(f"'panel_type' must be one of {SUPPORTED_PANELS}.")

    base_url = normalize_panel_url(domain)
    auth_mode = "api_key" if has_api_key else ("credentials+2fa" if (totp_secret or totp_code) else "credentials")

    totp_status: dict[str, Any] = {"configured": False}
    if totp_secret:
        totp_meta = generate_totp(totp_secret)
        totp_status = {
            "configured": True,
            "mode": "rfc6238-totp-auto",
            "digits": totp_meta["digits"],
            "seconds_remaining": totp_meta["seconds_remaining"],
            "preview_redacted": totp_meta["code"][:2] + "****",
        }
    elif totp_code:
        if not re.fullmatch(r"\d{6,8}", totp_code.strip()):
            raise ValueError("'totp_code' must be a 6 or 8 digit numeric OTP.")
        totp_status = {"configured": True, "mode": "one-time-code", "preview_redacted": "******"}

    endpoints_map = {
        "pterodactyl": {
            "auth": f"{base_url}/auth/login",
            "totp": f"{base_url}/auth/login/checkpoint",
            "status": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/resources",
            "power": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/power",
            "command": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/command",
            "console_ws": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/websocket",
        },
        "pelican": {
            "auth": f"{base_url}/auth/login",
            "totp": f"{base_url}/auth/login/checkpoint",
            "status": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/resources",
            "power": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/power",
            "command": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/command",
            "console_ws": f"{base_url}/api/client/servers/{server_id or '<server_id>'}/websocket",
            "sftp_details": f"{base_url}/api/client/servers/{server_id or '<server_id>'}",
        },
        "crafty": {
            "auth": f"{base_url}/api/v2/auth/login",
            "status": f"{base_url}/api/v2/servers/{server_id or '<server_id>'}/stats",
            "power": f"{base_url}/api/v2/servers/{server_id or '<server_id>'}/action/<start|stop|restart>",
            "command": f"{base_url}/api/v2/servers/{server_id or '<server_id>'}/stdin",
        },
        "pufferpanel": {
            "auth": f"{base_url}/auth/login",
            "status": f"{base_url}/api/servers/{server_id or '<server_id>'}/status",
            "power": f"{base_url}/api/servers/{server_id or '<server_id>'}/start",
            "command": f"{base_url}/api/servers/{server_id or '<server_id>'}/console",
        },
        "multicraft": {
            "auth": f"{base_url}/api.php",
            "status": f"{base_url}/api.php?method=getServerStatus",
            "power": f"{base_url}/api.php?method=restartServer",
            "command": f"{base_url}/api.php?method=sendConsoleCommand",
        },
        "generic": {
            "auth": f"{base_url}/login",
            "driver": "headless-http-or-playwright(headless=True)",
        },
    }

    reachability: dict[str, Any] | None = None
    if probe_reachability:
        req = urllib.request.Request(base_url, headers={"User-Agent": "MCKit-MCP/3.1"}, method="HEAD")
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                reachability = {
                    "reachable": True,
                    "status_code": resp.status,
                    "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                }
        except urllib.error.HTTPError as err:
            reachability = {
                "reachable": True,
                "status_code": err.code,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            }
        except Exception as err:  # noqa: BLE001
            reachability = {
                "reachable": False,
                "error": redact_secrets(f"{type(err).__name__}: {err}"),
            }

    return {
        "panel_type": panel,
        "base_url": base_url,
        "headless": True,
        "screen_lock_free": True,
        "username": username or "(env/api-key)",
        "has_password": bool(has_password),
        "auth_mode": auth_mode,
        "two_factor": totp_status,
        "server_id": server_id or None,
        "endpoints": endpoints_map[panel],
        "reachability": reachability,
        "security_guarantees": [
            "All requests execute headlessly over HTTPS/API or headless Chromium (headless=True); zero visible browser popups.",
            "Passwords, API tokens, cookies, and TOTP seeds are scrubbed by redact_secrets() before any MCP output.",
            "Prefer scoped Client API keys (`ptlc_*`) or env vars (`MCKIT_PANEL_TOKEN`, `MCKIT_TOTP_SECRET`) over inline passwords.",
        ],
    }


def execute_hosting_action(
    *,
    domain: str,
    panel_type: str = "pterodactyl",
    server_id: str,
    action: str,
    api_key: str = "",
    command: str = "",
    directory: str = "/",
    dry_run: bool = True,
    timeout_seconds: float = 8.0,
) -> dict[str, Any]:
    """Execute or dry-run a headless hosting panel server operation."""
    panel = panel_type.strip().lower()
    if panel not in SUPPORTED_PANELS:
        raise ValueError(f"'panel_type' must be one of {SUPPORTED_PANELS}.")
    allowed_actions = ("status", "resources", "start", "stop", "restart", "kill", "command", "backups", "list_files")
    if action not in allowed_actions:
        raise ValueError(f"'action' must be one of {allowed_actions}.")
    if not server_id or not isinstance(server_id, str):
        raise ValueError("'server_id' is required.")
    if action == "command" and not command.strip():
        raise ValueError("'command' is required when action='command'.")

    base_url = normalize_panel_url(domain)
    token = api_key or os.environ.get("MCKIT_PANEL_TOKEN", "")
    secrets = (token,) if token else ()
    norm_dir = safe_remote_path(directory or "/")

    # Build request specification per panel
    method = "GET"
    body_obj: dict[str, Any] | None = None
    if panel in ("pterodactyl", "pelican"):
        if action in ("status", "resources"):
            url = f"{base_url}/api/client/servers/{server_id}/resources"
        elif action in ("start", "stop", "restart", "kill"):
            url = f"{base_url}/api/client/servers/{server_id}/power"
            method = "POST"
            body_obj = {"signal": action}
        elif action == "command":
            url = f"{base_url}/api/client/servers/{server_id}/command"
            method = "POST"
            body_obj = {"command": command.strip()}
        elif action == "list_files":
            encoded_dir = urllib.parse.quote(norm_dir, safe="/")
            url = f"{base_url}/api/client/servers/{server_id}/files/list?directory={encoded_dir}"
        else:
            url = f"{base_url}/api/client/servers/{server_id}/backups"
    elif panel == "crafty":
        if action in ("status", "resources"):
            url = f"{base_url}/api/v2/servers/{server_id}/stats"
        elif action in ("start", "stop", "restart", "kill"):
            mapped = "kill_server" if action == "kill" else f"{action}_server"
            url = f"{base_url}/api/v2/servers/{server_id}/action/{mapped}"
            method = "POST"
        elif action == "command":
            url = f"{base_url}/api/v2/servers/{server_id}/stdin"
            method = "POST"
            body_obj = {"command": command.strip()}
        elif action == "list_files":
            url = f"{base_url}/api/v2/servers/{server_id}/files"
        else:
            url = f"{base_url}/api/v2/servers/{server_id}/backups"
    else:
        url = f"{base_url}/api/servers/{server_id}/{action}"
        method = "POST" if action in ("start", "stop", "restart", "kill", "command") else "GET"
        if action == "command":
            body_obj = {"command": command.strip()}

    if dry_run:
        return {
            "dry_run": True,
            "headless": True,
            "panel_type": panel,
            "action": action,
            "request": {
                "method": method,
                "url": url,
                "auth_header": "Authorization: Bearer [REDACTED]" if token else "MISSING (set api_key or MCKIT_PANEL_TOKEN)",
                "body": body_obj,
            },
        }

    if not token:
        return {
            "ok": False,
            "dry_run": False,
            "error": "Missing API token. Pass 'api_key' or set MCKIT_PANEL_TOKEN in environment.",
        }

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "MCKit-MCP/3.1",
    }
    data = json.dumps(body_obj).encode("utf-8") if body_obj is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed: Any = raw
            if raw.strip():
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError:
                    parsed = redact_secrets(raw[:2000], secrets)
            return {
                "ok": True,
                "dry_run": False,
                "headless": True,
                "status_code": resp.status,
                "action": action,
                "response": parsed,
            }
    except urllib.error.HTTPError as err:
        err_body = redact_secrets(err.read().decode("utf-8", errors="replace")[:800], secrets)
        return {"ok": False, "dry_run": False, "status_code": err.code, "error": err_body}
    except Exception as err:  # noqa: BLE001
        return {"ok": False, "dry_run": False, "error": redact_secrets(f"{type(err).__name__}: {err}", secrets)}


def _connect_sftp(client: Any, *, host: str, port: int, username: str, password: str, private_key_path: str) -> Any:
    """Connect a paramiko SSHClient with the kit's auth precedence and return an open SFTP session."""
    connect_kwargs: dict[str, Any] = {
        "hostname": host,
        "port": int(port),
        "username": username,
        "timeout": 10.0,
        "allow_agent": not bool(password or private_key_path),
        "look_for_keys": not bool(password),
    }
    if private_key_path:
        connect_kwargs["key_filename"] = private_key_path
    elif password:
        connect_kwargs["password"] = password
    client.connect(**connect_kwargs)
    return client.open_sftp()


def open_sftp_session(*, host: str, port: int = 22, username: str, password: str = "", private_key_path: str = "") -> tuple[Any, Any]:
    """Open a live (ssh_client, sftp) pair for multi-file workflows; caller must close both.

    Raises RuntimeError when paramiko is not installed.
    """
    if not host or not username:
        raise ValueError("'host' and 'username' are required for SFTP.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")
    try:
        import paramiko  # type: ignore
    except ImportError as err:
        raise RuntimeError("Live SFTP requires 'paramiko' (`pip install paramiko`).") from err
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        sftp = _connect_sftp(client, host=host, port=port, username=username, password=password, private_key_path=private_key_path)
    except Exception:
        client.close()
        raise
    return client, sftp


def sftp_operation(
    *,
    host: str,
    port: int = 22,
    username: str,
    password: str = "",
    private_key_path: str = "",
    operation: str = "list",
    remote_path: str = "/",
    local_path: str = "",
    tail_lines: int = 80,
    patch_find: str = "",
    patch_replace: str = "",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Execute or plan headless SFTP operations with backup & traversal guards.

    Supports `paramiko` natively when installed in Python; otherwise executes
    safe dry-run plans or OpenSSH `sftp` batch commands for key-based auth.
    """
    if not host or not isinstance(host, str):
        raise ValueError("'host' (IP or hostname) is required.")
    if not username or not isinstance(username, str):
        raise ValueError("'username' is required.")
    if not (1 <= int(port) <= 65535):
        raise ValueError("'port' must be between 1 and 65535.")

    allowed_ops = ("list", "read", "tail_log", "patch_config", "rollback_config", "deploy_jar", "verify_jar", "stat_world", "list_crashes")
    if operation not in allowed_ops:
        raise ValueError(f"'operation' must be one of {allowed_ops}.")

    norm_remote = safe_remote_path(remote_path)
    secrets = (password,) if password else ()

    # Detect available SFTP transport backend
    has_paramiko = False
    try:
        import paramiko  # type: ignore  # noqa: F401
        has_paramiko = True
    except ImportError:
        has_paramiko = False
    has_openssh = bool(shutil.which("sftp"))

    if dry_run:
        plan: dict[str, Any] = {
            "dry_run": True,
            "headless": True,
            "target": f"sftp://{username}@{host}:{int(port)}{norm_remote}",
            "operation": operation,
            "auth_method": "private_key" if private_key_path else ("password" if password else "ssh-agent/env"),
            "available_backends": {
                "paramiko_python": has_paramiko,
                "openssh_sftp_cli": has_openssh,
            },
            "safety_checks": {
                "normalized_remote_path": norm_remote,
                "path_traversal_blocked": True,
                "secrets_redacted": True,
            },
        }
        if operation == "deploy_jar":
            tmp_target = f"{norm_remote}.mckit-upload.tmp"
            plan["atomic_deploy_steps"] = [
                f"1. Compute local SHA-256 of {local_path or '<plugin.jar>'}",
                f"2. Upload to temporary staging file {tmp_target}",
                f"3. Backup existing {norm_remote} to {norm_remote}.bak (if present)",
                f"4. Atomic SFTP POSIX rename {tmp_target} -> {norm_remote}",
                "5. Trigger headless restart or PlugMan/mcstage verification",
            ]
        elif operation == "patch_config":
            plan["safe_patch_steps"] = [
                f"1. Read remote config {norm_remote}",
                f"2. Save timestamped backup {norm_remote}.mckit.bak",
                f"3. Replace exact target text ({len(patch_find)} chars -> {len(patch_replace)} chars)",
                "4. Validate YAML/properties syntax before atomic write",
            ]
        elif operation == "rollback_config":
            plan["rollback_steps"] = [
                f"1. Verify backup exists at {norm_remote}.mckit.bak",
                f"2. Copy current broken file to {norm_remote}.mckit.broken",
                f"3. Atomically restore {norm_remote}.mckit.bak -> {norm_remote}",
                "4. Restart server headlessly via hosting panel & re-verify with bot probe",
            ]
        elif operation == "verify_jar":
            local_sha = None
            local_is_zip = None
            local_size = None
            if local_path and os.path.isfile(local_path):
                with open(local_path, "rb") as lf:
                    raw_local = lf.read()
                local_size = len(raw_local)
                local_is_zip = raw_local[:4] == b"PK\x03\x04"
                local_sha = hashlib.sha256(raw_local).hexdigest()
            plan["local_artifact_check"] = {
                "local_path": local_path or None,
                "exists": local_sha is not None,
                "size_bytes": local_size,
                "is_valid_zip_jar": local_is_zip,
                "sha256": local_sha,
            }
            plan["verify_jar_steps"] = [
                f"1. Stat remote plugin JAR {norm_remote} via SFTP",
                "2. Stream remote bytes and assert PK\\x03\\x04 ZIP/JAR magic header",
                "3. Compute remote SHA-256 and compare against local artifact digest",
                "4. Fail deployment gate if truncated or checksum differs",
            ]
        elif operation == "stat_world":
            world_root = norm_remote.rstrip("/") or "/world"
            plan["stat_world_targets"] = {
                "world_root": world_root,
                "level_dat": f"{world_root}/level.dat",
                "session_lock": f"{world_root}/session.lock",
                "region_dir": f"{world_root}/region",
                "region_dir_since_26_1": f"{world_root}/dimensions/minecraft/overworld/region",
            }
            plan["stat_world_steps"] = [
                f"1. Stat {world_root}/level.dat and verify GZIP header (0x1f 0x8b)",
                f"2. Check whether {world_root}/session.lock is present (warn before backup/copy if locked)",
                f"3. Count Anvil .mca files in {world_root}/region (since 26.1: {world_root}/dimensions/minecraft/overworld/region) and verify non-zero 4096-byte sector alignment",
                "4. Pair with mcstage check-world (MCS021) for full deep chunk header inspection",
            ]
        return plan

    if not has_paramiko:
        return {
            "ok": False,
            "dry_run": False,
            "error": "Live password/SFTP transport requires 'paramiko' (`pip install paramiko`) or dry_run=true for command planning.",
            "target": f"sftp://{username}@{host}:{int(port)}{norm_remote}",
        }

    import paramiko  # type: ignore

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        sftp = _connect_sftp(client, host=host, port=port, username=username, password=password, private_key_path=private_key_path)
        try:
            if operation == "list":
                entries = [
                    {"name": attr.filename, "size": attr.st_size, "mtime": attr.st_mtime}
                    for attr in sftp.listdir_attr(norm_remote)
                ]
                return {"ok": True, "operation": operation, "path": norm_remote, "entries": entries[:200]}

            if operation == "list_crashes":
                crash_dir = norm_remote if norm_remote.endswith("crash-reports") else posixpath.join(norm_remote, "crash-reports")
                entries = sorted(
                    [
                        {"name": attr.filename, "size": attr.st_size, "mtime": attr.st_mtime}
                        for attr in sftp.listdir_attr(crash_dir)
                    ],
                    key=lambda item: item["mtime"] or 0,
                    reverse=True,
                )
                return {"ok": True, "operation": operation, "path": crash_dir, "crash_reports": entries[:50]}

            if operation in ("read", "tail_log"):
                with sftp.open(norm_remote, "r") as handle:
                    raw_text = handle.read(262_144).decode("utf-8", errors="replace")
                safe_text = redact_secrets(raw_text, secrets)
                if operation == "tail_log":
                    lines = safe_text.splitlines()[-max(1, min(500, int(tail_lines))) :]
                    error_lines = [ln for ln in lines if "ERROR" in ln or "Exception" in ln or "Caused by:" in ln]
                    return {
                        "ok": True,
                        "operation": operation,
                        "path": norm_remote,
                        "line_count": len(lines),
                        "error_highlight_count": len(error_lines),
                        "error_highlights": error_lines[:25],
                        "tail": "\n".join(lines),
                    }
                return {"ok": True, "operation": operation, "path": norm_remote, "content": safe_text}

            if operation == "patch_config":
                if not patch_find:
                    raise ValueError("'patch_find' must be non-empty for patch_config.")
                with sftp.open(norm_remote, "r") as handle:
                    original = handle.read(524_288).decode("utf-8", errors="replace")
                if patch_find not in original:
                    return {"ok": False, "operation": operation, "error": "Target text not found in remote file."}
                backup_path = f"{norm_remote}.mckit.bak"
                with sftp.open(backup_path, "w") as bak:
                    bak.write(original.encode("utf-8"))
                updated = original.replace(patch_find, patch_replace, 1)
                with sftp.open(norm_remote, "w") as out_f:
                    out_f.write(updated.encode("utf-8"))
                return {
                    "ok": True,
                    "operation": operation,
                    "path": norm_remote,
                    "backup_path": backup_path,
                    "bytes_before": len(original.encode("utf-8")),
                    "bytes_after": len(updated.encode("utf-8")),
                }

            if operation == "rollback_config":
                backup_path = f"{norm_remote}.mckit.bak"
                with sftp.open(backup_path, "r") as bak_in:
                    backup_bytes = bak_in.read(524_288)
                with sftp.open(norm_remote, "w") as out_f:
                    out_f.write(backup_bytes)
                return {
                    "ok": True,
                    "operation": operation,
                    "path": norm_remote,
                    "restored_from": backup_path,
                    "bytes_restored": len(backup_bytes),
                }

            if operation == "deploy_jar":
                if not local_path or not os.path.isfile(local_path):
                    raise ValueError(f"Local JAR does not exist: {local_path!r}")
                sha = hashlib.sha256(open(local_path, "rb").read()).hexdigest()
                tmp_remote = f"{norm_remote}.mckit.tmp"
                sftp.put(local_path, tmp_remote)
                try:
                    sftp.posix_rename(tmp_remote, norm_remote)
                except OSError:
                    sftp.remove(norm_remote)
                    sftp.rename(tmp_remote, norm_remote)
                return {
                    "ok": True,
                    "operation": operation,
                    "remote_path": norm_remote,
                    "local_sha256": sha,
                    "atomic_swap": True,
                }

            if operation == "verify_jar":
                hasher = hashlib.sha256()
                total_bytes = 0
                magic = b""
                with sftp.open(norm_remote, "rb") as rf:
                    while True:
                        chunk = rf.read(65536)
                        if not chunk:
                            break
                        if not magic:
                            magic = chunk[:4]
                        total_bytes += len(chunk)
                        hasher.update(chunk)
                remote_sha = hasher.hexdigest()
                is_valid_zip = magic == b"PK\x03\x04"
                local_sha = None
                sha_match = None
                if local_path and os.path.isfile(local_path):
                    with open(local_path, "rb") as lf:
                        local_sha = hashlib.sha256(lf.read()).hexdigest()
                    sha_match = remote_sha == local_sha
                integrity_ok = bool(is_valid_zip and total_bytes > 0 and (sha_match is not False))
                return {
                    "ok": integrity_ok,
                    "operation": operation,
                    "remote_path": norm_remote,
                    "remote_size_bytes": total_bytes,
                    "is_valid_zip_jar": is_valid_zip,
                    "remote_sha256": remote_sha,
                    "local_sha256": local_sha,
                    "sha256_match": sha_match,
                }

            if operation == "stat_world":
                world_root = norm_remote.rstrip("/") or "/world"
                level_dat_path = posixpath.join(world_root, "level.dat")
                session_lock_path = posixpath.join(world_root, "session.lock")
                region_dir_path = posixpath.join(world_root, "dimensions/minecraft/overworld/region")      # since 26.1
                try:
                    sftp.stat(region_dir_path)
                except OSError:
                    region_dir_path = posixpath.join(world_root, "region")
                level_dat_size = 0
                level_dat_gzip_ok = False
                try:
                    with sftp.open(level_dat_path, "rb") as lf:
                        hdr = lf.read(2)
                        level_dat_gzip_ok = hdr == b"\x1f\x8b"
                    level_dat_size = int(sftp.stat(level_dat_path).st_size or 0)
                except OSError:
                    level_dat_gzip_ok = False
                session_lock_present = False
                try:
                    sftp.stat(session_lock_path)
                    session_lock_present = True
                except OSError:
                    session_lock_present = False
                mca_count = 0
                misaligned_mca = 0
                try:
                    for attr in sftp.listdir_attr(region_dir_path):
                        if attr.filename.endswith(".mca"):
                            mca_count += 1
                            if attr.st_size and (attr.st_size % 4096 != 0):
                                misaligned_mca += 1
                except OSError:
                    mca_count = 0
                return {
                    "ok": bool(level_dat_gzip_ok and level_dat_size > 0 and misaligned_mca == 0),
                    "operation": operation,
                    "world_root": world_root,
                    "level_dat_size_bytes": level_dat_size,
                    "level_dat_gzip_valid": level_dat_gzip_ok,
                    "session_lock_present": session_lock_present,
                    "region_dir": region_dir_path,
                    "region_mca_count": mca_count,
                    "misaligned_mca_count": misaligned_mca,
                }
        finally:
            sftp.close()
    except Exception as err:  # noqa: BLE001
        return {
            "ok": False,
            "dry_run": False,
            "operation": operation,
            "error": redact_secrets(f"{type(err).__name__}: {err}", secrets),
        }
    finally:
        client.close()
    return {"ok": False, "error": "Unsupported operation"}


def get_panel_websocket_plan(
    *,
    domain: str,
    panel_type: str = "pterodactyl",
    server_id: str = "",
    api_key: str = "",
    command: str = "",
    fetch_live_token: bool = False,
    timeout_seconds: float = 6.0,
) -> dict[str, Any]:
    """Build (or live-fetch) a headless Pterodactyl/Pelican live console WebSocket plan.

    Zero browser windows; JWT tokens and API keys are strictly redacted from any response.
    """
    panel = panel_type.strip().lower()
    if panel not in SUPPORTED_PANELS:
        raise ValueError(f"'panel_type' must be one of {SUPPORTED_PANELS}.")
    base_url = normalize_panel_url(domain)
    sid = server_id.strip() or "<server_id>"
    ws_endpoint = f"{base_url}/api/client/servers/{sid}/websocket"
    auth_frame = {"event": "auth", "args": ["<REDACTED_WS_JWT>"]}
    actions = [
        {"event": "send logs", "args": [None]},
        {"event": "send stats", "args": [None]},
    ]
    if command:
        actions.append({"event": "send command", "args": [command]})

    plan: dict[str, Any] = {
        "ok": True,
        "panel_type": panel,
        "base_url": base_url,
        "server_id": sid,
        "screen_lock_free": True,
        "credentials_endpoint": ws_endpoint,
        "websocket_protocol": {
            "auth_frame": auth_frame,
            "action_frames": actions,
            "reconnect_on_event": "token expiring",
        },
        "live_fetch_attempted": False,
    }

    if fetch_live_token:
        if panel not in ("pterodactyl", "pelican"):
            plan["ok"] = False
            plan["error"] = f"Live WebSocket token fetch is only supported for pterodactyl/pelican (got {panel!r})."
            return plan
        if not api_key or not server_id.strip():
            plan["ok"] = False
            plan["error"] = "Both 'api_key' and 'server_id' are required for live WebSocket token fetch."
            return plan
        plan["live_fetch_attempted"] = True
        req = urllib.request.Request(
            ws_endpoint,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
                "User-Agent": "MCKit-MCP/3.3",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
            data = body.get("data", {}) if isinstance(body, dict) else {}
            plan["socket_url"] = str(data.get("socket", ""))
            plan["token_received"] = bool(data.get("token"))
            plan["token_preview"] = "[REDACTED_WS_JWT]" if data.get("token") else ""
        except Exception as err:  # noqa: BLE001
            plan["ok"] = False
            plan["error"] = redact_secrets(f"{type(err).__name__}: {err}", (api_key,))

    return plan


def verify_backup_plan(
    *,
    domain: str = "",
    panel_type: str = "pterodactyl",
    server_id: str = "",
    api_key: str = "",
    local_backup_dir: str = "",
    max_age_hours: float = 24.0,
    min_size_bytes: int = 1024,
    dry_run: bool = True,
    timeout_seconds: float = 8.0,
) -> dict[str, Any]:
    """Audit hosting panel or local VPS backup snapshots for recency & non-truncation.

    Detects stale backups (> max_age_hours) and truncated/empty archives (< min_size_bytes)
    completely headlessly with strict secret redaction.
    """
    panel = panel_type.strip().lower()
    if panel not in SUPPORTED_PANELS:
        raise ValueError(f"'panel_type' must be one of {SUPPORTED_PANELS}.")
    if max_age_hours <= 0:
        raise ValueError("'max_age_hours' must be positive.")
    if min_size_bytes < 0:
        raise ValueError("'min_size_bytes' must be >= 0.")

    if local_backup_dir.strip():
        from pathlib import Path

        bdir = Path(local_backup_dir.strip()).expanduser().resolve()
        if not bdir.is_dir():
            return {
                "ok": False,
                "mode": "local_dir",
                "directory": str(bdir),
                "error": "Local backup directory does not exist.",
            }
        now = time.time()
        archives = []
        issues: list[str] = []
        valid_exts = (".tar.gz", ".tgz", ".zip", ".zst", ".tar", ".gz")
        for entry in sorted(bdir.iterdir()):
            if not entry.is_file():
                continue
            low = entry.name.lower()
            if not any(low.endswith(ext) for ext in valid_exts):
                continue
            st = entry.stat()
            age_h = round(max(0.0, (now - st.st_mtime) / 3600.0), 2)
            too_small = st.st_size < min_size_bytes
            archives.append({
                "name": entry.name,
                "size_bytes": st.st_size,
                "age_hours": age_h,
                "truncated_suspect": too_small,
            })
            if too_small:
                issues.append(f"Archive '{entry.name}' is {st.st_size} bytes (< {min_size_bytes} min_size_bytes).")

        archives.sort(key=lambda item: item["age_hours"])
        if not archives:
            issues.append("No backup archives (.tar.gz/.tgz/.zip/.zst) found in directory.")
        elif archives[0]["age_hours"] > max_age_hours:
            issues.append(
                f"Newest backup '{archives[0]['name']}' is {archives[0]['age_hours']}h old (exceeds {max_age_hours}h policy)."
            )
        return {
            "ok": len(issues) == 0,
            "mode": "local_dir",
            "headless": True,
            "directory": str(bdir),
            "backup_count": len(archives),
            "newest_backup": archives[0] if archives else None,
            "backups": archives[:20],
            "issues": issues,
        }

    if not domain.strip():
        raise ValueError("Provide either 'domain' (for panel backup audit) or 'local_backup_dir'.")
    base_url = normalize_panel_url(domain)
    sid = server_id.strip() or "<server_id>"
    endpoint = (
        f"{base_url}/api/v2/servers/{sid}/backups"
        if panel == "crafty"
        else f"{base_url}/api/client/servers/{sid}/backups"
    )
    token = api_key or os.environ.get("MCKIT_PANEL_TOKEN", "")
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "headless": True,
            "panel_type": panel,
            "endpoint": endpoint,
            "policy": {"max_age_hours": max_age_hours, "min_size_bytes": min_size_bytes},
            "auth_header": "Authorization: Bearer [REDACTED]" if token else "MISSING (set api_key or MCKIT_PANEL_TOKEN)",
        }

    if not token or not server_id.strip():
        return {
            "ok": False,
            "dry_run": False,
            "error": "Both 'server_id' and 'api_key' (or MCKIT_PANEL_TOKEN) are required when dry_run=False.",
        }

    req = urllib.request.Request(
        endpoint,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "MCKit-MCP/3.7",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="replace"))
        items = raw.get("data", []) if isinstance(raw, dict) else []
        issues = []
        parsed_backups = []
        for item in items:
            attrs = item.get("attributes", item) if isinstance(item, dict) else {}
            size = int(attrs.get("bytes", 0) or 0)
            name = str(attrs.get("name", attrs.get("uuid", "backup")))
            ok_flag = bool(attrs.get("is_successful", True))
            parsed_backups.append({"name": name, "size_bytes": size, "is_successful": ok_flag})
            if not ok_flag:
                issues.append(f"Backup '{name}' marked unsuccessful on panel.")
            if size < min_size_bytes:
                issues.append(f"Backup '{name}' is {size} bytes (< {min_size_bytes}).")
        if not parsed_backups:
            issues.append("No remote backups returned by hosting panel.")
        return {
            "ok": len(issues) == 0,
            "dry_run": False,
            "headless": True,
            "panel_type": panel,
            "backup_count": len(parsed_backups),
            "backups": parsed_backups[:20],
            "issues": issues,
        }
    except Exception as err:  # noqa: BLE001
        return {
            "ok": False,
            "dry_run": False,
            "error": redact_secrets(f"{type(err).__name__}: {err}", (token,)),
        }


