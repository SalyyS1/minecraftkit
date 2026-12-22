#!/usr/bin/env python3
"""Bilingual (EN/VI) Modrinth / Hangar / SpigotMC / Discord Plugin Release Notes & QA Proof Generator."""

from __future__ import annotations

from typing import Any


def generate_plugin_release_notes(
    *,
    plugin_name: str,
    version: str,
    mc_versions: list[str] | None = None,
    platforms: list[str] | None = None,
    highlights: list[str] | None = None,
    fixes: list[str] | None = None,
    qa_passed_stages: int = 0,
    qa_total_stages: int = 0,
    folia_ready: bool | None = None,
    exploit_audit_grade: str = "",
    language: str = "bilingual",
) -> dict[str, Any]:
    name = (plugin_name or "MyPlugin").strip() or "MyPlugin"
    ver = (version or "1.0.0").strip() or "1.0.0"
    lang = (language or "bilingual").strip().lower()
    # Only what the caller supplied is printed; nothing is claimed on their behalf.
    facts = {
        "en": [("Supported platforms", ", ".join(platforms or [])), ("Minecraft", ", ".join(mc_versions or []))],
        "vi": [("Nền tảng hỗ trợ", ", ".join(platforms or [])), ("Minecraft", ", ".join(mc_versions or []))],
    }
    claims: list[str] = []
    if qa_total_stages > 0:
        claims.append(f"Bot test steps passed: `{qa_passed_stages}/{qa_total_stages}`")
    if folia_ready is not None:
        claims.append(f"Folia: `{'READY' if folia_ready else 'PAPER-ONLY'}`")
    if exploit_audit_grade:
        claims.append(f"Exploit audit grade: `{exploit_audit_grade}`")
    qa_badge = " · ".join(claims)

    def section(code: str, suffix: str, quality: str, new: str, fixed: str) -> str:
        lines = [f"## {name} v{ver}{suffix}"]
        known = [f"**{label}:** {value}" for label, value in facts[code] if value]
        if known:
            lines.append(" | ".join(known))
        if qa_badge:
            lines.append(f"> **{quality}:** {qa_badge}")
        for heading, items in ((new, highlights), (fixed, fixes)):
            if items:
                lines += ["", f"### {heading}", *[f"- {item}" for item in items]]
        return "\n".join(lines) + "\n"

    english = section("en", "", "Tests", "Highlights", "Bug fixes")
    vietnamese = section("vi", " (Tiếng Việt)", "Kiểm thử", "Điểm nổi bật", "Sửa lỗi")
    md = {"en": english, "vi": vietnamese}.get(lang, f"{english}\n---\n\n{vietnamese}")
    where = " · ".join(value for _label, value in facts["en"] if value)
    discord_announcement = "\n".join([
        f"**{name} v{ver} is live!**" + (f" ({where})" if where else ""),
        *([qa_badge] if qa_badge else []),
        *[f"• {item}" for item in (highlights or [])[:5]],
    ])

    return {
        "ok": True,
        "plugin_name": name,
        "version": ver,
        "language": lang,
        "qa_proof_line": qa_badge,
        "markdown": md,
        "discord_announcement": discord_announcement,
    }
