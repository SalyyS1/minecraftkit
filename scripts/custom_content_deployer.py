"""Diff, back up, deploy and roll back generated Nexo/CraftEngine content to a server.

Targets:
  - ``local``: a server folder on this machine (tests use temp dirs only).
  - ``sftp``: a remote server through :func:`hosting_bridge.open_sftp_session`
    (same paramiko auth rules and path-traversal guard as ``mc_sftp_operations``).

Safety model:
  - ``plan`` never writes. Local plans include per-file status and unified diffs
    for text files; SFTP plans do not open a connection (status ``remote_unchecked``).
  - ``apply`` writes a backup set under ``<root>/.mckit-backups/<backup_id>/`` first
    (outside the plugin folders so Nexo/CraftEngine never load the backups), then writes
    each file atomically (temp file + rename).
  - ``rollback`` restores replaced files and removes created ones, skipping any file
    whose current content no longer matches what this deploy wrote.
  - Post-deploy reload is optional and goes through :mod:`rcon_client`.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import posixpath
import re
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

import custom_content_generator as generator
import hosting_bridge
import rcon_client

BACKUP_DIR = ".mckit-backups"
_BACKUP_ID_RE = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")
_TEXT_SUFFIXES = (".yml", ".yaml", ".json", ".mcmeta", ".txt")
MAX_DIFF_LINES = 200


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _check_rel(rel: str) -> str:
    pure = PurePosixPath(rel)
    if (
        not rel
        or "\\" in rel
        or "\0" in rel
        or pure.is_absolute()
        or pure.as_posix() != rel
        or any(part in ("", ".", "..") or ":" in part for part in pure.parts)
    ):
        raise ValueError(f"Unsafe relative path: {rel!r}")
    return rel


class Target(Protocol):
    def read(self, rel: str) -> bytes | None: ...
    def write(self, rel: str, data: bytes) -> None: ...
    def remove(self, rel: str) -> None: ...
    def describe(self) -> str: ...


class LocalTarget:
    """A server folder on the local filesystem."""

    def __init__(self, root: str | Path) -> None:
        path = Path(root)
        if not path.is_dir():
            raise ValueError(f"Local server_root does not exist or is not a directory: {root}")
        self.root = path.resolve()

    def _path(self, rel: str) -> Path:
        full = (self.root / _check_rel(rel)).resolve()
        if self.root not in full.parents:
            raise ValueError(f"Path escapes server_root: {rel!r}")
        return full

    def read(self, rel: str) -> bytes | None:
        path = self._path(rel)
        return path.read_bytes() if path.is_file() else None

    def write(self, rel: str, data: bytes) -> None:
        path = self._path(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.mckit-{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_bytes(data)
            os.replace(tmp, path)
        finally:
            if tmp.exists():
                tmp.unlink()

    def remove(self, rel: str) -> None:
        path = self._path(rel)
        if path.is_file():
            path.unlink()

    def describe(self) -> str:
        return f"local:{self.root}"


class SftpTarget:
    """A remote server folder reached through an open paramiko SFTPClient."""

    def __init__(self, sftp: Any, root: str, label: str = "sftp") -> None:
        self.sftp = sftp
        self.root = hosting_bridge.safe_remote_path(root or "/")
        self.label = label

    def _path(self, rel: str) -> str:
        return hosting_bridge.safe_remote_path(posixpath.join(self.root, _check_rel(rel)), base_root=self.root)

    def read(self, rel: str) -> bytes | None:
        path = self._path(rel)
        try:
            self.sftp.stat(path)
        except OSError:
            return None
        with self.sftp.open(path, "rb") as handle:
            return handle.read()

    def _mkdirs(self, directory: str) -> None:
        missing: list[str] = []
        current = directory
        while current not in ("", "/", self.root):
            try:
                self.sftp.stat(current)
                break
            except OSError:
                missing.append(current)
                current = posixpath.dirname(current)
        for path in reversed(missing):
            self.sftp.mkdir(path)

    def write(self, rel: str, data: bytes) -> None:
        path = self._path(rel)
        self._mkdirs(posixpath.dirname(path))
        tmp = f"{path}.mckit-{uuid.uuid4().hex[:8]}.tmp"
        try:
            with self.sftp.open(tmp, "wb") as handle:
                handle.write(data)
            try:
                self.sftp.posix_rename(tmp, path)
            except (OSError, AttributeError):
                # Servers without posix-rename@openssh.com: plain SFTP rename refuses an
                # existing target, so remove it first (the apply step already backed it up).
                if self._exists(path):
                    self.sftp.remove(path)
                self.sftp.rename(tmp, path)
        finally:
            # Never leave a temp file behind (it could be zipped into the generated pack).
            if self._exists(tmp):
                try:
                    self.sftp.remove(tmp)
                except OSError:
                    pass

    def _exists(self, path: str) -> bool:
        try:
            self.sftp.stat(path)
            return True
        except OSError:
            return False

    def remove(self, rel: str) -> None:
        try:
            self.sftp.remove(self._path(rel))
        except OSError:
            pass

    def describe(self) -> str:
        return f"{self.label}:{self.root}"


# --------------------------------------------------------------------------- plan


def _diff(rel: str, old: bytes, new: bytes) -> list[str] | None:
    if not rel.endswith(_TEXT_SUFFIXES):
        return None
    try:
        old_text = old.decode("utf-8").splitlines()
        new_text = new.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None
    lines = list(difflib.unified_diff(old_text, new_text, f"a/{rel}", f"b/{rel}", lineterm=""))
    if len(lines) > MAX_DIFF_LINES:
        lines = lines[:MAX_DIFF_LINES] + [f"... diff truncated ({len(lines) - MAX_DIFF_LINES} more lines)"]
    return lines


def build_plan(files: dict[str, bytes], target: Target | None) -> list[dict[str, Any]]:
    """Return one entry per generated file: status new|changed|unchanged|remote_unchecked."""
    plan: list[dict[str, Any]] = []
    for rel in sorted(files):
        _check_rel(rel)
        data = files[rel]
        entry: dict[str, Any] = {"path": rel, "size_bytes": len(data), "sha256": _sha(data)}
        if target is None:
            entry["status"] = "remote_unchecked"
        else:
            current = target.read(rel)
            if current is None:
                entry["status"] = "new"
            elif current == data:
                entry["status"] = "unchanged"
            else:
                entry["status"] = "changed"
                entry["previous_sha256"] = _sha(current)
                diff = _diff(rel, current, data)
                if diff is not None:
                    entry["diff"] = diff
        plan.append(entry)
    return plan


def _counts(plan: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entry in plan:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    return counts


# --------------------------------------------------------------------------- apply / rollback


def new_backup_id() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:8]


def apply_files(files: dict[str, bytes], target: Target, backup_id: str | None = None) -> dict[str, Any]:
    """Back up then write every new/changed file. Returns the plan plus the backup id."""
    plan = build_plan(files, target)
    to_write = [entry for entry in plan if entry["status"] in ("new", "changed")]
    if not to_write:
        return {"applied": 0, "backup_id": None, "counts": _counts(plan), "plan": plan}
    bid = backup_id or new_backup_id()
    if not _BACKUP_ID_RE.match(bid):
        raise ValueError(f"Invalid backup_id {bid!r}.")
    base = f"{BACKUP_DIR}/{bid}"
    manifest: dict[str, Any] = {"backup_id": bid, "target": target.describe(), "created": [], "replaced": []}
    for entry in to_write:
        rel = entry["path"]
        record = {"path": rel, "deployed_sha256": entry["sha256"]}
        # Re-read now so a file that appeared after planning is still backed up before overwrite.
        previous = target.read(rel)
        if previous is not None:
            target.write(f"{base}/files/{rel}", previous)
            record["previous_sha256"] = _sha(previous)
            manifest["replaced"].append(record)
        else:
            manifest["created"].append(record)
    target.write(f"{base}/manifest.json", json.dumps(manifest, indent=2).encode("utf-8"))
    for entry in to_write:
        target.write(entry["path"], files[entry["path"]])
    return {
        "applied": len(to_write),
        "backup_id": bid,
        "backup_manifest": f"{base}/manifest.json",
        "counts": _counts(plan),
        "plan": [{k: v for k, v in e.items() if k != "diff"} for e in plan],
    }


def rollback(target: Target, backup_id: str) -> dict[str, Any]:
    """Undo one apply: restore replaced files, delete created files (only if untouched since)."""
    if not isinstance(backup_id, str) or not _BACKUP_ID_RE.match(backup_id):
        raise ValueError("'backup_id' must look like 20261203T010203Z-1a2b3c4d.")
    base = f"{BACKUP_DIR}/{backup_id}"
    raw = target.read(f"{base}/manifest.json")
    if raw is None:
        raise FileNotFoundError(f"No backup manifest at {base}/manifest.json")
    manifest = json.loads(raw.decode("utf-8"))
    restored: list[str] = []
    removed: list[str] = []
    skipped: list[dict[str, str]] = []
    for record in manifest.get("replaced", []):
        rel = _check_rel(record["path"])
        current = target.read(rel)
        if current is not None and _sha(current) != record["deployed_sha256"]:
            skipped.append({"path": rel, "reason": "modified since deploy"})
            continue
        previous = target.read(f"{base}/files/{rel}")
        if previous is None:
            skipped.append({"path": rel, "reason": "backup copy missing"})
            continue
        target.write(rel, previous)
        restored.append(rel)
    for record in manifest.get("created", []):
        rel = _check_rel(record["path"])
        current = target.read(rel)
        if current is None:
            continue
        if _sha(current) != record["deployed_sha256"]:
            skipped.append({"path": rel, "reason": "modified since deploy"})
            continue
        target.remove(rel)
        removed.append(rel)
    return {"backup_id": backup_id, "restored": restored, "removed": removed, "skipped": skipped, "ok": not skipped}


# --------------------------------------------------------------------------- reload


def reload_plugins(
    platforms: list[str], *, host: str, port: int, password: str, dry_run: bool
) -> list[dict[str, Any]]:
    """Send each platform's documented reload command through Source RCON."""
    results = []
    for platform in dict.fromkeys(platforms):
        command = generator.RELOAD_COMMANDS[platform]
        results.append({"platform": platform, **rcon_client.execute_rcon_command(
            host=host, port=port, password=password, command=command, dry_run=dry_run,
        )})
    return results


# --------------------------------------------------------------------------- orchestration

ACTIONS = ("generate", "plan", "apply", "rollback")
TARGETS = ("local", "sftp")


def _sftp_credentials(sftp: dict[str, Any]) -> dict[str, Any]:
    """Resolve SFTP credentials from explicit fields or a profile_vault profile name."""
    import profile_vault

    creds = {
        "host": str(sftp.get("host", "")),
        "port": int(sftp.get("port", 22)),
        "username": str(sftp.get("username", "")),
        "password": str(sftp.get("password", "")),
        "private_key_path": str(sftp.get("private_key_path", "")),
    }
    profile_name = sftp.get("profile")
    if profile_name:
        profile = profile_vault.get_profile(str(profile_name), masked=False)
        if profile is None:
            raise ValueError(f"Unknown profile_vault profile {profile_name!r}.")
        creds["host"] = creds["host"] or str(profile.get("sftp_host", ""))
        creds["port"] = int(profile.get("sftp_port", creds["port"]) or 22)
        creds["username"] = creds["username"] or str(profile.get("sftp_username", ""))
        creds["password"] = creds["password"] or profile_vault.resolve_secret_value(profile.get("sftp_password", ""))
        creds["private_key_path"] = creds["private_key_path"] or str(profile.get("sftp_key_path", ""))
    if not creds["host"] or not creds["username"]:
        raise ValueError("SFTP target needs host and username (directly or via 'profile').")
    return creds


def deploy_custom_content(
    *,
    action: str = "plan",
    spec: Any = None,
    pack_dir: str = "",
    platforms: list[str] | None = None,
    target: str = "local",
    server_root: str = "",
    sftp: dict[str, Any] | None = None,
    backup_id: str = "",
    reload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Single entry point used by the MCP tool and tests."""
    if action not in ACTIONS:
        raise ValueError(f"'action' must be one of {ACTIONS}.")
    if target not in TARGETS:
        raise ValueError(f"'target' must be one of {TARGETS}.")
    platforms = list(platforms or ["nexo", "craftengine"])
    result: dict[str, Any] = {"action": action, "target": target}

    files: dict[str, bytes] = {}
    if action != "rollback":
        generated = generator.generate(spec, pack_dir, platforms)
        files = generated["files"]
        result["summary"] = generated["summary"]
        result["warnings"] = generated["warnings"]
        if action == "generate":
            result["files"] = [{"path": p, "size_bytes": len(d), "sha256": _sha(d)} for p, d in sorted(files.items())]
            result["configs"] = {p: d.decode("utf-8") for p, d in sorted(files.items()) if p.endswith(".yml")}
            return result

    secrets: tuple[str, ...] = ()
    client = None
    try:
        if target == "local":
            if not server_root:
                raise ValueError("'server_root' is required for the local target.")
            tgt: Target | None = LocalTarget(server_root)
        elif action == "plan":
            tgt = None  # dry-run never opens a remote connection
        else:
            creds = _sftp_credentials(sftp or {})
            secrets = tuple(s for s in (creds["password"],) if s)
            client, session = hosting_bridge.open_sftp_session(**creds)
            tgt = SftpTarget(session, str((sftp or {}).get("remote_root", "/")), label=f"sftp://{creds['host']}")

        if action == "plan":
            plan = build_plan(files, tgt)
            result.update({"dry_run": True, "counts": _counts(plan), "plan": plan})
            if tgt is None:
                result["note"] = "SFTP plan lists uploads without connecting; run action=apply to diff and write remotely."
        elif action == "apply":
            assert tgt is not None
            result.update(apply_files(files, tgt))
        else:
            assert tgt is not None
            result.update(rollback(tgt, backup_id))
    except Exception as err:  # noqa: BLE001 - surface a redacted error instead of leaking secrets
        raise RuntimeError(hosting_bridge.redact_secrets(f"{type(err).__name__}: {err}", secrets)) from None
    finally:
        if client is not None:
            client.close()

    if reload and action in ("apply", "rollback") and reload.get("enabled"):
        result["reload"] = reload_plugins(
            platforms,
            host=str(reload.get("rcon_host", "127.0.0.1")),
            port=int(reload.get("rcon_port", 25575)),
            password=str(reload.get("rcon_password", "")),
            dry_run=bool(reload.get("dry_run", True)),
        )
    return result


def main(argv: list[str] | None = None) -> int:
    """CLI: local folder or vault-profile SFTP only (passwords are never taken from argv)."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Generate and deploy Nexo/CraftEngine/ItemsAdder custom content.")
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--spec", type=Path, help="Item spec JSON file (not needed for rollback).")
    parser.add_argument("--pack-dir", default="", help="Vanilla resource pack folder containing assets/.")
    parser.add_argument("--platform", action="append", choices=generator.SUPPORTED_PLATFORMS, dest="platforms")
    parser.add_argument("--server-root", default="", help="Local server folder (local target).")
    parser.add_argument("--sftp-profile", default="", help="mc_ops_profile_vault profile name (SFTP target).")
    parser.add_argument("--remote-root", default="/", help="Remote server folder for the SFTP target.")
    parser.add_argument("--backup-id", default="")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8")) if args.spec else None
        target = "sftp" if args.sftp_profile else "local"
        result = deploy_custom_content(
            action=args.action,
            spec=spec,
            pack_dir=args.pack_dir,
            platforms=args.platforms,
            target=target,
            server_root=args.server_root,
            sftp={"profile": args.sftp_profile, "remote_root": args.remote_root} if args.sftp_profile else None,
            backup_id=args.backup_id,
        )
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        print(f"custom content deploy failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
