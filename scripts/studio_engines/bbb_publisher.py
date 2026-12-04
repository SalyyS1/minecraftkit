#!/usr/bin/env python3
"""BuiltByBit Ultimate API v1 client and clean-room release bundle validator."""

from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import omni_lint  # noqa: E402

DEFAULT_BBB_API_BASE = "https://api.builtbybit.com/v1"
HTTP_USER_AGENT = "OmniFactory-BBBPublisher/1.0 (+https://github.com/OmniSMP)"
PLACEHOLDER_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "example.com", "www.example.com"})


class BuiltByBitApiError(RuntimeError):
    def __init__(self, status_code: int, message: str, body: str = "") -> None:
        error_code = ""
        detail = message
        if body:
            try:
                parsed = json.loads(body)
                if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
                    err_obj = parsed["error"]
                    error_code = str(err_obj.get("code") or "")
                    err_msg = str(err_obj.get("message") or "")
                    if error_code and err_msg:
                        detail = f"{message} [{error_code}: {err_msg}]"
                    elif err_msg:
                        detail = f"{message} [{err_msg}]"
                    elif error_code:
                        detail = f"{message} [{error_code}]"
            except json.JSONDecodeError:
                pass
        super().__init__(f"BuiltByBit API HTTP {status_code}: {detail}")
        self.status_code = status_code
        self.error_code = error_code
        self.body = body


@dataclass(frozen=True)
class BundleIssue:
    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class ArtifactChecksumRecord:
    filename: str
    sha256: str
    verified: bool


@dataclass(frozen=True)
class BundleValidationReport:
    ok: bool
    release_dir: str
    listing_path: str
    wiki_url: Optional[str]
    tags: List[str]
    artifacts: List[ArtifactChecksumRecord]
    lint_violation_count: int
    issues: List[BundleIssue] = field(default_factory=list)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _parse_sha256_manifest(manifest_text: str) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for raw_line in manifest_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            digest = parts[0].strip().lower()
            fname = parts[1].strip().lstrip("*").strip()
            mapping[Path(fname).name] = digest
    return mapping


def _collect_expected_checksums(
    release_root: Path,
    artifacts: Sequence[Path],
    json_meta_blobs: Sequence[Dict[str, Any]],
) -> Dict[str, str]:
    expected: Dict[str, str] = {}

    for meta in json_meta_blobs:
        checksums_field = meta.get("checksums")
        if isinstance(checksums_field, dict):
            for k, v in checksums_field.items():
                if isinstance(v, str) and v.strip():
                    expected[Path(str(k)).name] = v.strip().lower()
        single_sha = meta.get("sha256")
        if isinstance(single_sha, str) and single_sha.strip() and len(artifacts) == 1:
            expected[artifacts[0].name] = single_sha.strip().lower()

    for manifest_name in ("checksums.sha256", "SHA256SUMS", "sha256sums.txt"):
        m_path = release_root / manifest_name
        if m_path.is_file():
            expected.update(_parse_sha256_manifest(m_path.read_text(encoding="utf-8", errors="replace")))

    for art in artifacts:
        sidecar = release_root / f"{art.name}.sha256"
        if sidecar.is_file():
            tokens = sidecar.read_text(encoding="utf-8", errors="replace").strip().split()
            if tokens:
                expected[art.name] = tokens[0].strip().lower()

    return expected


def _is_valid_https_wiki_url(raw_url: str) -> bool:
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        return False
    host = parsed.hostname.lower() if parsed.hostname else ""
    if not host or host in PLACEHOLDER_HOSTS or "." not in host:
        return False
    return True


def validate_bundle(release_dir: Path | str) -> BundleValidationReport:
    release_root = Path(release_dir).resolve()
    listing_path = release_root / "listing.md"
    tags_path = release_root / "tags.json"
    issues: List[BundleIssue] = []
    lint_violations: List[omni_lint.LintViolation] = []

    if not release_root.is_dir():
        issues.append(BundleIssue("BBB-000", "error", f"Release directory does not exist: {release_root}"))
        return BundleValidationReport(
            ok=False,
            release_dir=str(release_root),
            listing_path=str(listing_path),
            wiki_url=None,
            tags=[],
            artifacts=[],
            lint_violation_count=0,
            issues=issues,
        )

    if not listing_path.is_file():
        issues.append(BundleIssue("BBB-001", "error", "Missing required listing.md in release bundle."))
    else:
        listing_text = listing_path.read_text(encoding="utf-8", errors="replace")
        if not listing_text.strip():
            issues.append(BundleIssue("BBB-001", "error", "listing.md is empty."))
        lint_violations.extend(omni_lint.lint_file(listing_path))

    bbcode_path = release_root / "listing.bbcode"
    if bbcode_path.is_file():
        bbcode_text = bbcode_path.read_text(encoding="utf-8", errors="replace")
        if not bbcode_text.strip():
            issues.append(BundleIssue("BBB-001", "error", "listing.bbcode is empty."))
        lint_violations.extend(omni_lint.lint_file(bbcode_path))

    tags: List[str] = []
    wiki_url: Optional[str] = None
    json_meta_blobs: List[Dict[str, Any]] = []

    if not tags_path.is_file():
        issues.append(BundleIssue("BBB-002", "error", "Missing required tags.json in release bundle."))
    else:
        lint_violations.extend(omni_lint.lint_file(tags_path))
        try:
            raw_tags_json = json.loads(tags_path.read_text(encoding="utf-8"))
            if isinstance(raw_tags_json, list):
                tags = [str(t).strip() for t in raw_tags_json if str(t).strip()]
            elif isinstance(raw_tags_json, dict):
                json_meta_blobs.append(raw_tags_json)
                t_list = raw_tags_json.get("tags", [])
                if isinstance(t_list, list):
                    tags = [str(t).strip() for t in t_list if str(t).strip()]
                if isinstance(raw_tags_json.get("wiki_url"), str):
                    wiki_url = raw_tags_json["wiki_url"].strip()
            else:
                issues.append(BundleIssue("BBB-002", "error", "tags.json must be a JSON object or array."))
        except json.JSONDecodeError as exc:
            issues.append(BundleIssue("BBB-002", "error", f"Invalid JSON in tags.json: {exc}"))

    for extra_json_name in ("metadata.json", "release.json", "bundle.json"):
        extra_path = release_root / extra_json_name
        if extra_path.is_file():
            lint_violations.extend(omni_lint.lint_file(extra_path))
            try:
                loaded_meta = json.loads(extra_path.read_text(encoding="utf-8"))
                if isinstance(loaded_meta, dict):
                    json_meta_blobs.append(loaded_meta)
                    if not wiki_url and isinstance(loaded_meta.get("wiki_url"), str):
                        wiki_url = loaded_meta["wiki_url"].strip()
            except json.JSONDecodeError as exc:
                issues.append(BundleIssue("BBB-002", "error", f"Invalid JSON in {extra_json_name}: {exc}"))

    wiki_txt = release_root / "wiki_url.txt"
    if not wiki_url and wiki_txt.is_file():
        wiki_url = wiki_txt.read_text(encoding="utf-8", errors="replace").strip()

    for meta_blob in json_meta_blobs:
        meta_title = meta_blob.get("title")
        if isinstance(meta_title, str) and not (3 <= len(meta_title) <= 40):
            issues.append(
                BundleIssue(
                    "BBB-006",
                    "error",
                    f"Listing title length {len(meta_title)} outside BuiltByBit 3..40 char range.",
                )
            )
        meta_tagline = meta_blob.get("tag_line")
        if isinstance(meta_tagline, str) and not (10 <= len(meta_tagline) <= 100):
            issues.append(
                BundleIssue(
                    "BBB-006",
                    "error",
                    f"Listing tag_line length {len(meta_tagline)} outside BuiltByBit 10..100 char range.",
                )
            )

    if not tags:
        issues.append(BundleIssue("BBB-002", "error", "Release bundle must define at least one marketplace tag."))

    if not wiki_url:
        issues.append(
            BundleIssue(
                "BBB-003",
                "error",
                "Missing wiki_url (provide 'wiki_url' in tags.json/metadata.json or wiki_url.txt).",
            )
        )
    elif not _is_valid_https_wiki_url(wiki_url):
        issues.append(
            BundleIssue(
                "BBB-003",
                "error",
                f"Invalid wiki_url '{wiki_url}'; must be a live public https:// URL.",
            )
        )

    artifact_paths = sorted(
        p for p in release_root.iterdir() if p.is_file() and p.suffix.lower() in {".jar", ".zip"}
    )
    artifact_records: List[ArtifactChecksumRecord] = []

    if not artifact_paths:
        issues.append(
            BundleIssue("BBB-004", "error", "Release bundle contains no .jar or .zip artifact files.")
        )
    else:
        expected_checksums = _collect_expected_checksums(release_root, artifact_paths, json_meta_blobs)
        for art_path in artifact_paths:
            actual_sha = _sha256_file(art_path).lower()
            if art_path.stat().st_size == 0 or not zipfile.is_zipfile(art_path):
                issues.append(
                    BundleIssue(
                        "BBB-004",
                        "error",
                        f"Artifact '{art_path.name}' is empty or not a valid ZIP/JAR archive.",
                    )
                )
                artifact_records.append(ArtifactChecksumRecord(art_path.name, actual_sha, False))
                continue

            expected_sha = expected_checksums.get(art_path.name)
            if not expected_sha:
                issues.append(
                    BundleIssue(
                        "BBB-005",
                        "error",
                        f"Missing recorded SHA-256 checksum for artifact '{art_path.name}'.",
                    )
                )
                artifact_records.append(ArtifactChecksumRecord(art_path.name, actual_sha, False))
            elif expected_sha != actual_sha:
                issues.append(
                    BundleIssue(
                        "BBB-005",
                        "error",
                        f"SHA-256 checksum mismatch for '{art_path.name}': expected {expected_sha}, got {actual_sha}.",
                    )
                )
                artifact_records.append(ArtifactChecksumRecord(art_path.name, actual_sha, False))
            else:
                artifact_records.append(ArtifactChecksumRecord(art_path.name, actual_sha, True))

    for viol in lint_violations:
        issues.append(
            BundleIssue(
                code=viol.rule_id,
                severity="error",
                message=f"{viol.file_path}:{viol.line}:{viol.column}: {viol.message}",
            )
        )

    ok = all(i.severity != "error" for i in issues)
    return BundleValidationReport(
        ok=ok,
        release_dir=str(release_root),
        listing_path=str(listing_path),
        wiki_url=wiki_url,
        tags=tags,
        artifacts=artifact_records,
        lint_violation_count=len(lint_violations),
        issues=issues,
    )


def _encode_multipart_formdata(
    fields: Dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
) -> Tuple[bytes, str]:
    boundary = f"OmniFactoryBoundary{uuid.uuid4().hex}"
    chunks: List[bytes] = []

    for name, val in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(val.encode("utf-8"))
        chunks.append(b"\r\n")

    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode("utf-8")
    )
    chunks.append(b"Content-Type: application/octet-stream\r\n\r\n")
    chunks.append(file_bytes)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))

    body = b"".join(chunks)
    content_type = f"multipart/form-data; boundary={boundary}"
    return body, content_type


class BuiltByBitClient:
    def __init__(
        self,
        token: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout_sec: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        resolved_token = (token if token is not None else os.environ.get("BBB_API_TOKEN", "")).strip()
        if not resolved_token:
            raise ValueError("Missing BBB_API_TOKEN environment variable for BuiltByBit API execution.")
        if resolved_token.startswith(("Private ", "Bearer ")):
            self._auth_header = resolved_token
        else:
            token_scheme = os.environ.get("BBB_TOKEN_TYPE", "Private").strip() or "Private"
            self._auth_header = f"{token_scheme} {resolved_token}"

        base = (api_base or os.environ.get("BBB_API_BASE") or DEFAULT_BBB_API_BASE).strip()
        self.api_base = base.rstrip("/")
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[bytes] = None,
        content_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        url = f"{self.api_base}/{path.lstrip('/')}"
        headers: Dict[str, str] = {
            "Authorization": self._auth_header,
            "Accept": "application/json",
            "User-Agent": HTTP_USER_AGENT,
        }
        if content_type:
            headers["Content-Type"] = content_type

        attempt = 0
        while True:
            req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    raw_text = resp.read().decode("utf-8", errors="replace").strip()
                    if not raw_text:
                        return {"result": "success"}
                    parsed = json.loads(raw_text)
                    return parsed if isinstance(parsed, dict) else {"data": parsed}
            except urllib.error.HTTPError as err:
                err_body = err.read().decode("utf-8", errors="replace")
                if err.code == 429 and attempt < self.max_retries:
                    retry_raw = float(err.headers.get("Retry-After", "1.0"))
                    retry_sec = (retry_raw / 1000.0) if retry_raw > 50.0 else retry_raw
                    time.sleep(min(max(retry_sec, 0.5), 15.0))
                    attempt += 1
                    continue
                raise BuiltByBitApiError(err.code, err.reason or "Request failed", err_body) from err

    def get_resource(self, resource_id: str | int) -> Dict[str, Any]:
        return self._request("GET", f"resources/{resource_id}")

    def get_batch(self, batch_id: str | int) -> Dict[str, Any]:
        return self._request("GET", f"resources/batch/{batch_id}")

    def verify_token(self) -> Dict[str, Any]:
        try:
            return self._request("GET", "members/self")
        except BuiltByBitApiError as err:
            if err.status_code in (403, 404):
                return self._request("GET", "alerts")
            raise

    def list_author_resources(self, member_id: Optional[str | int] = None) -> Dict[str, Any]:
        if member_id is None:
            return self._request("GET", "resources/owned")
        return self._request("GET", f"resources/authors/{member_id}")

    def _v2_request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        base_root = self.api_base[:-3] if self.api_base.endswith("/v1") else self.api_base
        query = urllib.parse.urlencode(params) if params else ""
        url = f"{base_root}/v2/{path.lstrip('/')}" + (f"?{query}" if query else "")
        headers: Dict[str, str] = {
            "Authorization": self._auth_header,
            "Accept": "application/json",
            "User-Agent": HTTP_USER_AGENT,
        }
        body: Optional[bytes] = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        attempt = 0
        while True:
            req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    raw_text = resp.read().decode("utf-8", errors="replace").strip()
                    if not raw_text:
                        return {"result": "success"}
                    parsed = json.loads(raw_text)
                    return parsed if isinstance(parsed, dict) else {"data": parsed}
            except urllib.error.HTTPError as err:
                err_body = err.read().decode("utf-8", errors="replace")
                if err.code == 429 and attempt < self.max_retries:
                    retry_raw = float(err.headers.get("Retry-After", "1.0"))
                    retry_sec = (retry_raw / 1000.0) if retry_raw > 50.0 else retry_raw
                    time.sleep(min(max(retry_sec, 0.5), 15.0))
                    attempt += 1
                    continue
                raise BuiltByBitApiError(err.code, err.reason or "Request failed", err_body) from err

    def list_creator_resources_v2(
        self,
        resource_ids: Optional[Sequence[int | str]] = None,
        with_hints: str = "Dependencies,FilterValues,LatestVersion",
    ) -> Dict[str, Any]:
        params: Dict[str, str] = {}
        if with_hints:
            params["with"] = with_hints
        if resource_ids:
            params["resource_ids"] = ",".join(str(rid) for rid in resource_ids)
        return self._v2_request("GET", "resources/creator/resources", params=params)

    def batch_edit_v2(
        self,
        resource_ids: Sequence[int | str],
        changes: Sequence[Dict[str, Any]],
    ) -> Dict[str, Any]:
        payload = {
            "resources": [int(rid) for rid in resource_ids],
            "changes": list(changes),
        }
        return self._v2_request("POST", "resources/creator/batch", payload=payload)

    def list_batches_v2(self, batch_ids: Optional[Sequence[int | str]] = None) -> Dict[str, Any]:
        params: Dict[str, str] = {}
        if batch_ids:
            params["batch_ids"] = ",".join(str(bid) for bid in batch_ids)
        return self._v2_request("GET", "resources/creator/batch", params=params)

    def list_coupons_v2(self, coupon_ids: Optional[Sequence[int | str]] = None) -> Dict[str, Any]:
        params: Dict[str, str] = {}
        if coupon_ids:
            params["coupon_ids"] = ",".join(str(cid) for cid in coupon_ids)
        return self._v2_request("GET", "resources/creator/coupons", params=params)

    def create_coupon_v2(
        self,
        label: str,
        discount: int,
        coupon_type: str = "percent",
        expiry_date: Optional[str] = None,
        max_uses: Optional[int] = None,
        max_per_user_uses: Optional[int] = None,
        resource_ids: Optional[Sequence[int | str]] = None,
        all_content_types: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "type": coupon_type,
            "discount": int(discount),
            "label": label.strip(),
            "do_expiry": bool(expiry_date),
            "limited_uses": max_uses is not None,
            "limited_user_uses": max_per_user_uses is not None,
        }
        if expiry_date:
            payload["expiry_date"] = expiry_date
        if max_uses is not None:
            payload["max_uses"] = int(max_uses)
        if max_per_user_uses is not None:
            payload["max_per_user_uses"] = int(max_per_user_uses)
        if resource_ids:
            payload["resources"] = ",".join(str(int(r)) for r in resource_ids)
        if all_content_types:
            payload["all_content_types"] = list(all_content_types)
        return self._v2_request("POST", "resources/creator/coupons", payload=payload)

    def publish_update_v2(
        self,
        resource_id: int | str,
        version_name: str,
        artifact_path: Path | str,
        post_update: bool = False,
        update_title: Optional[str] = None,
        update_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        art_file = Path(artifact_path).resolve()
        if not art_file.is_file():
            raise FileNotFoundError(f"Release artifact not found: {art_file}")
        if not zipfile.is_zipfile(art_file):
            raise ValueError(f"Release artifact is not a valid ZIP/JAR archive: {art_file}")
        if update_message:
            violations = omni_lint.lint_text(update_message, "changelog.md")
            if violations:
                first = violations[0]
                raise ValueError(f"Update message failed omni_lint: [{first.rule_id}] {first.message}")

        payload: Dict[str, Any] = {
            "resource_id": int(resource_id),
            "version_name": version_name.lstrip("v"),
            "file": {
                "name": art_file.name,
                "data": base64.b64encode(art_file.read_bytes()).decode("ascii"),
            },
            "update": {"post": bool(post_update)},
        }
        if post_update:
            if update_title:
                payload["update"]["title"] = update_title
            if update_message:
                payload["update"]["message"] = update_message
        return self._v2_request("POST", "resources/creator/update", payload=payload)

    def sync_bundle(
        self,
        release_dir: Path | str,
        resource_id: Optional[str | int] = None,
        sync_price: bool = False,
    ) -> Dict[str, Any]:
        report = validate_bundle(release_dir)
        if not report.ok:
            summary = "; ".join(f"[{i.code}] {i.message}" for i in report.issues[:5])
            raise ValueError(f"Release bundle validation failed: {summary}")
        release_root = Path(release_dir).resolve()
        meta_path = release_root / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        resolved_id = resource_id if resource_id is not None else meta.get("bbb_resource_id")
        if resolved_id is None or str(resolved_id).strip() == "":
            raise ValueError(
                f"Missing BuiltByBit resource_id for {release_root}; pass --resource-id or set bbb_resource_id in metadata.json."
            )
        bbcode_path = release_root / "listing.bbcode"
        desc_path = bbcode_path if bbcode_path.is_file() else (release_root / "listing.md")
        desc_text = desc_path.read_text(encoding="utf-8")
        upd_resp = self.update_resource(
            resource_id=resolved_id,
            title=meta.get("title"),
            tag_line=meta.get("tag_line"),
            description=desc_text,
        )
        result: Dict[str, Any] = {"resource_id": resolved_id, "update": upd_resp}
        if sync_price and meta.get("price") is not None:
            result["price_batch"] = self.update_price(resolved_id, float(meta["price"]))
        return result

    def update_resource(
        self,
        resource_id: str | int,
        title: Optional[str] = None,
        tag_line: Optional[str] = None,
        description: Optional[str] = None,
        extra_fields: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if description is not None:
            violations = omni_lint.lint_text(description, "listing.md")
            if violations:
                first = violations[0]
                raise ValueError(
                    f"Listing description failed omni_lint ({len(violations)} violation(s)): "
                    f"[{first.rule_id}] {first.message}"
                )

        payload: Dict[str, Any] = {}
        if title is not None:
            payload["title"] = title
        if tag_line is not None:
            payload["tag_line"] = tag_line
        if description is not None:
            payload["description"] = description
        if extra_fields:
            payload.update(extra_fields)

        if not payload:
            raise ValueError("No resource fields provided to update.")

        encoded = json.dumps(payload).encode("utf-8")
        return self._request("PATCH", f"resources/{resource_id}", body=encoded, content_type="application/json")

    def update_price(self, resource_id: str | int, price: float) -> Dict[str, Any]:
        payload = {
            "resources": [int(resource_id)],
            "changes": [
                {
                    "field": "price",
                    "type": "absolute",
                    "value": f"{float(price):.2f}",
                }
            ],
        }
        encoded = json.dumps(payload).encode("utf-8")
        return self._request("POST", "resources/batch/", body=encoded, content_type="application/json")

    def upload_version(
        self,
        resource_id: str | int,
        version: str,
        title: str,
        changelog: str,
        artifact_path: Path | str,
    ) -> Dict[str, Any]:
        violations = omni_lint.lint_text(changelog, "changelog.md")
        if violations:
            first = violations[0]
            raise ValueError(
                f"Version changelog failed omni_lint ({len(violations)} violation(s)): "
                f"[{first.rule_id}] {first.message}"
            )

        art_file = Path(artifact_path).resolve()
        if not art_file.is_file():
            raise FileNotFoundError(f"Release artifact not found: {art_file}")
        if not zipfile.is_zipfile(art_file):
            raise ValueError(f"Release artifact is not a valid ZIP/JAR archive: {art_file}")

        file_bytes = art_file.read_bytes()
        metadata = {
            "name": version,
            "version": version,
            "title": title,
            "description": changelog,
            "sha256": hashlib.sha256(file_bytes).hexdigest(),
        }
        fields = {
            "version": version,
            "title": title,
            "description": changelog,
            "metadata": json.dumps(metadata),
        }
        body, content_type = _encode_multipart_formdata(
            fields=fields,
            file_field="file",
            filename=art_file.name,
            file_bytes=file_bytes,
        )
        return self._request("POST", f"resources/{resource_id}/versions", body=body, content_type=content_type)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bbb_publisher",
        description="Validate BuiltByBit release bundles and execute BuiltByBit Ultimate API v1 operations.",
    )
    parser.add_argument(
        "--validate-bundle",
        dest="validate_bundle_dir",
        metavar="RELEASE_DIR",
        help="Validate listing.md, tags.json, wiki_url, omni_lint compliance, and JAR/ZIP SHA-256 checksums.",
    )
    parser.add_argument("--api-base", help=f"BuiltByBit API base URL (default: {DEFAULT_BBB_API_BASE}).")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")

    subparsers = parser.add_subparsers(dest="subcommand", required=False)

    p_val = subparsers.add_parser("validate-bundle", help="Validate a local BuiltByBit release directory.")
    p_val.add_argument("release_dir", help="Release directory path.")
    p_val.add_argument("--json", action="store_true", dest="sub_json", help="Emit JSON output.")

    subparsers.add_parser("verify-token", help="Verify BBB_API_TOKEN authentication against BuiltByBit API.")

    p_list = subparsers.add_parser("list-resources", help="List authored resources via BuiltByBit API.")
    p_list.add_argument("--member-id", help="Optional BuiltByBit numeric member ID.")

    p_st2 = subparsers.add_parser("status-v2", help="Inspect live Dependencies, FilterValues, and LatestVersion via BuiltByBit API v2.")
    p_st2.add_argument("--resource-ids", help="Optional comma-separated resource IDs.")

    p_sync = subparsers.add_parser("sync-bundle", help="Validate and sync bundle metadata and description to BuiltByBit.")
    p_sync.add_argument("--resource-id", required=False, help="BuiltByBit numeric resource ID (optional if metadata.json defines bbb_resource_id).")
    p_sync.add_argument("--bundle", required=True, help="Path to local release bundle directory.")
    p_sync.add_argument("--sync-price", action="store_true", help="Also sync price via POST resources/batch/.")

    p_sync_all = subparsers.add_parser("sync-all", help="Sync all *-bundle directories that define bbb_resource_id.")
    p_sync_all.add_argument("--releases-dir", default="/root/omnisamp/releases", help="Root releases directory containing *-bundle folders.")
    p_sync_all.add_argument("--sync-price", action="store_true", help="Also sync price via POST resources/batch/.")
    p_sync_all.add_argument("--allow-moderation-defer", action="store_true", help="Exit 0 when resources are locked by BuiltByBit moderation queue (HTTP 403).")

    p_get = subparsers.add_parser("get-resource", help="Fetch resource metadata via BuiltByBit API.")
    p_get.add_argument("--resource-id", required=True, help="BuiltByBit numeric resource ID.")

    p_batch = subparsers.add_parser("get-batch", help="Fetch BuiltByBit batch edit job status.")
    p_batch.add_argument("--batch-id", required=True, help="BuiltByBit numeric batch job ID.")

    p_upd = subparsers.add_parser("update-resource", help="Update resource title, tagline, or description.")
    p_upd.add_argument("--resource-id", required=True, help="BuiltByBit numeric resource ID.")
    p_upd.add_argument("--title", help="Updated listing title.")
    p_upd.add_argument("--tag-line", help="Updated short tagline.")
    p_upd.add_argument("--description-file", help="Path to Markdown listing description file.")
    p_upd.add_argument("--price", type=float, help="Updated resource price.")

    p_upl = subparsers.add_parser("upload-version", help="Upload a new JAR/ZIP version to BuiltByBit.")
    p_upl.add_argument("--resource-id", required=True, help="BuiltByBit numeric resource ID.")
    p_upl.add_argument("--version", required=True, help="Semantic version string (e.g. 1.0.0).")
    p_upl.add_argument("--title", required=True, help="Release update title.")
    p_upl.add_argument("--changelog-file", required=True, help="Path to Markdown changelog file.")
    p_upl.add_argument("--file", required=True, dest="artifact_file", help="Path to .jar or .zip artifact.")

    subparsers.add_parser("list-coupons", help="List creator coupons via BuiltByBit API v2.")

    p_cc = subparsers.add_parser("create-coupon", help="Create a percentage coupon via BuiltByBit API v2.")
    p_cc.add_argument("--label", required=True, help="Coupon trailing label (1-15 chars, e.g. LAUNCH30).")
    p_cc.add_argument("--discount", type=int, required=True, help="Percentage discount (1-50).")
    p_cc.add_argument("--expiry-date", help="Optional expiry date string (YYYY-MM-DD).")
    p_cc.add_argument("--max-uses", type=int, help="Optional global usage cap.")
    p_cc.add_argument("--max-per-user", type=int, help="Optional per-user usage cap.")
    p_cc.add_argument("--resource-ids", help="Comma-separated resource IDs.")

    p_be = subparsers.add_parser("batch-edit", help="Submit a v2 batch edit (price, visibility, title, tag-line, description).")
    p_be.add_argument("--resource-ids", required=True, help="Comma-separated numeric resource IDs.")
    p_be.add_argument("--field", required=True, help="Field name (price, visibility, title, tag-line, description).")
    p_be.add_argument("--type", dest="change_type", default="absolute", help="Change type (absolute, fixed, percent, replace, etc.).")
    p_be.add_argument("--value", required=True, help="Target value for the field.")

    return parser


def _print_bundle_report(report: BundleValidationReport, as_json: bool) -> int:
    if as_json:
        print(json.dumps(asdict(report), indent=2))
    else:
        status = "PASS" if report.ok else "FAIL"
        print(
            f"[bbb_publisher:validate] {status}: dir={report.release_dir} "
            f"tags={len(report.tags)} artifacts={len(report.artifacts)} issues={len(report.issues)}"
        )
        if report.wiki_url:
            print(f"  wiki_url: {report.wiki_url}")
        for issue in report.issues:
            print(f"  - [{issue.code}] ({issue.severity}) {issue.message}")
    return 0 if report.ok else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    target_bundle = args.validate_bundle_dir or getattr(args, "release_dir", None)
    use_json = bool(args.json or getattr(args, "sub_json", False))

    if target_bundle and args.subcommand in (None, "validate-bundle"):
        report = validate_bundle(target_bundle)
        return _print_bundle_report(report, as_json=use_json)

    if not args.subcommand:
        parser.error("Specify --validate-bundle <release_dir> or a REST API subcommand.")

    try:
        client = BuiltByBitClient(api_base=args.api_base)

        if args.subcommand == "verify-token":
            resp = client.verify_token()
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "list-resources":
            resp = client.list_author_resources(member_id=args.member_id)
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "status-v2":
            rid_list = [x.strip() for x in args.resource_ids.split(",") if x.strip()] if args.resource_ids else None
            resp = client.list_creator_resources_v2(resource_ids=rid_list)
            resources = resp.get("data", {}).get("resources", []) if isinstance(resp.get("data"), dict) else []
            summary = []
            for item in resources:
                dep_bb = (item.get("Dependencies") or {}).get("bbcode", "")
                fv = item.get("FilterValues") or {}
                lv = item.get("LatestVersion") or {}
                summary.append(
                    {
                        "resource_id": item.get("resource_id"),
                        "title": item.get("title"),
                        "list_price": (item.get("ListPrice") or {}).get("formatted"),
                        "final_price": (item.get("FinalPrice") or {}).get("formatted"),
                        "visibility": item.get("visibility") or item.get("resource_state"),
                        "dependencies_set": bool(dep_bb.strip()),
                        "dependencies_len": len(dep_bb),
                        "latest_version": lv.get("version_string"),
                        "languages": fv.get("languages", []),
                        "compatible_mc_versions": fv.get("compatible_mc_versions", []),
                    }
                )
            print(json.dumps({"count": len(summary), "resources": summary}, indent=2))
            return 0

        if args.subcommand == "sync-bundle":
            resp = client.sync_bundle(
                release_dir=args.bundle,
                resource_id=args.resource_id,
                sync_price=args.sync_price,
            )
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "sync-all":
            releases_root = Path(args.releases_dir).resolve()
            results: List[Dict[str, Any]] = []
            synced_count = 0
            moderation_locked_count = 0
            error_count = 0
            for bundle_dir in sorted(
                p for p in releases_root.iterdir() if p.is_dir() and p.name.endswith("-bundle")
            ):
                meta_file = bundle_dir / "metadata.json"
                if not meta_file.is_file():
                    continue
                meta_obj = json.loads(meta_file.read_text(encoding="utf-8"))
                res_id = meta_obj.get("bbb_resource_id")
                if res_id is None or str(res_id).strip() == "":
                    continue
                try:
                    sync_resp = client.sync_bundle(
                        release_dir=bundle_dir,
                        resource_id=res_id,
                        sync_price=args.sync_price,
                    )
                    results.append(
                        {
                            "bundle": bundle_dir.name,
                            "resource_id": res_id,
                            "status": "synced",
                            "response": sync_resp,
                        }
                    )
                    synced_count += 1
                except BuiltByBitApiError as err:
                    if err.status_code == 403:
                        results.append(
                            {
                                "bundle": bundle_dir.name,
                                "resource_id": res_id,
                                "status": "moderation_locked",
                                "http_status": err.status_code,
                                "error_code": err.error_code,
                                "message": str(err),
                            }
                        )
                        moderation_locked_count += 1
                    else:
                        results.append(
                            {
                                "bundle": bundle_dir.name,
                                "resource_id": res_id,
                                "status": "error",
                                "http_status": err.status_code,
                                "error_code": err.error_code,
                                "message": str(err),
                            }
                        )
                        error_count += 1
            summary = {
                "releases_dir": str(releases_root),
                "synced_count": synced_count,
                "moderation_locked_count": moderation_locked_count,
                "error_count": error_count,
                "results": results,
            }
            print(json.dumps(summary, indent=2))
            if error_count > 0:
                return 1
            if moderation_locked_count > 0 and not args.allow_moderation_defer:
                return 1
            return 0

        if args.subcommand == "get-resource":
            resp = client.get_resource(args.resource_id)
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "get-batch":
            resp = client.get_batch(args.batch_id)
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "update-resource":
            desc_text: Optional[str] = None
            if args.description_file:
                desc_text = Path(args.description_file).read_text(encoding="utf-8")
            has_text_update = any(v is not None for v in (args.title, args.tag_line, desc_text))
            has_price_update = args.price is not None
            if not has_text_update and not has_price_update:
                raise ValueError("No resource fields provided to update.")
            out: Dict[str, Any] = {}
            if has_text_update:
                out["update"] = client.update_resource(
                    resource_id=args.resource_id,
                    title=args.title,
                    tag_line=args.tag_line,
                    description=desc_text,
                )
            if has_price_update:
                out["price_batch"] = client.update_price(args.resource_id, args.price)
            if len(out) == 1:
                resp = next(iter(out.values()))
            else:
                resp = out
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "upload-version":
            changelog_text = Path(args.changelog_file).read_text(encoding="utf-8")
            resp = client.upload_version(
                resource_id=args.resource_id,
                version=args.version,
                title=args.title,
                changelog=changelog_text,
                artifact_path=args.artifact_file,
            )
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "list-coupons":
            resp = client.list_coupons_v2()
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "create-coupon":
            rids = [int(x.strip()) for x in args.resource_ids.split(",") if x.strip()] if args.resource_ids else None
            resp = client.create_coupon_v2(
                label=args.label,
                discount=args.discount,
                expiry_date=args.expiry_date,
                max_uses=args.max_uses,
                max_per_user_uses=args.max_per_user,
                resource_ids=rids,
            )
            print(json.dumps(resp, indent=2))
            return 0

        if args.subcommand == "batch-edit":
            rids = [int(x.strip()) for x in args.resource_ids.split(",") if x.strip()]
            val: Any = args.value
            if args.field == "price":
                val = f"{float(args.value):.2f}"
            resp = client.batch_edit_v2(
                resource_ids=rids,
                changes=[{"field": args.field, "type": args.change_type, "value": val}],
            )
            print(json.dumps(resp, indent=2))
            return 0
    except (ValueError, FileNotFoundError, BuiltByBitApiError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
