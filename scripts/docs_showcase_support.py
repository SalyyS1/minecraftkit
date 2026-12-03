"""Helpers for the docs-page showcases: output trimming, path redaction and HTML rendering.

The showcase data lives in ``data/docs-showcases.json``. ``build_docs_showcases.py run`` fills it by
calling real MCP tools; this module turns that data into static HTML blocks that are injected into
``web/docs.html`` between ``<!-- showcase:ID -->`` and ``<!-- /showcase:ID -->`` markers, so the page
stays readable without JavaScript. Rendering is deterministic, which lets tests detect a stale page.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path
from typing import Any

DATA_RELATIVE = "data/docs-showcases.json"
PAGE_RELATIVE = "web/docs.html"
IMAGE_DIRECTORY = "web/assets/docs"
MAX_OUTPUT_LINES = 40
MAX_STRING = 240
MAX_LIST = 4

# A drive-letter path (C:\ or D:/), a POSIX home directory, or a Windows profile folder.
LOCAL_PATH_PATTERN = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/home/[^/\s]+|/Users/[^/\s]+|\\Users\\", re.IGNORECASE)
MARKER_PATTERN = re.compile(r"<!-- showcase:([a-z0-9-]+) -->.*?<!-- /showcase:\1 -->", re.DOTALL)


class Redactor:
    """Replace machine-specific paths with stable placeholders such as ``<tmp>``."""

    def __init__(self) -> None:
        self._pairs: list[tuple[str, str]] = []

    def add(self, path: Path | str, placeholder: str) -> None:
        raw = str(path)
        variants = {raw, raw.replace("\\", "/"), raw.replace("\\", "\\\\"), str(Path(raw).resolve())}
        resolved = str(Path(raw).resolve())
        variants |= {resolved.replace("\\", "/"), resolved.replace("\\", "\\\\")}
        for variant in variants:
            if variant and variant not in {".", "/"}:
                self._pairs.append((variant, placeholder))
        # Longest first so a nested path is not half-replaced by its parent.
        self._pairs.sort(key=lambda pair: len(pair[0]), reverse=True)

    def __call__(self, text: str) -> str:
        for needle, placeholder in self._pairs:
            text = text.replace(needle, placeholder)
        # Normalise any remaining backslash separators that followed a placeholder.
        text = re.sub(r"(<[a-z0-9-]+>)((?:\\\\|\\)[^\s\"']*)", lambda m: m.group(1) + m.group(2).replace("\\\\", "/").replace("\\", "/"), text)
        return text


def find_local_paths(text: str) -> list[str]:
    """Return local-path fragments that must never be published."""
    return [match.group(0) for match in LOCAL_PATH_PATTERN.finditer(text)]


def trim_value(value: Any, *, max_list: int = MAX_LIST, max_string: int = MAX_STRING) -> Any:
    """Shorten long lists and strings, leaving a visible "…" marker where something was cut."""
    if isinstance(value, dict):
        return {key: trim_value(item, max_list=max_list, max_string=max_string) for key, item in value.items()}
    if isinstance(value, list):
        kept = [trim_value(item, max_list=max_list, max_string=max_string) for item in value[:max_list]]
        if len(value) > max_list:
            kept.append(f"… {len(value) - max_list} more")
        return kept
    if isinstance(value, str) and len(value) > max_string:
        return value[:max_string] + f"… ({len(value) - max_string} more chars)"
    return value


def pick(value: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    """Keep only ``keys`` (in that order) and say how many other fields were omitted."""
    picked = {key: value[key] for key in keys if key in value}
    omitted = len([key for key in value if key not in keys])
    if omitted:
        picked["…"] = f"{omitted} more field{'s' if omitted != 1 else ''} omitted"
    return picked


def format_output(value: Any, *, max_lines: int = MAX_OUTPUT_LINES) -> tuple[str, bool]:
    """Pretty-print ``value`` and cap the line count. Returns (text, trimmed)."""
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)
    lines = text.rstrip("\n").split("\n")
    trimmed = "…" in text
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"… {len(lines) - max_lines} more lines"]
        trimmed = True
    return "\n".join(lines), trimmed


def format_call(tool: str, arguments: dict[str, Any]) -> str:
    return f"{tool}\n{json.dumps(arguments, indent=2, ensure_ascii=False)}"


def load_data(root: Path) -> dict[str, Any]:
    path = root / DATA_RELATIVE
    if not path.is_file():
        return {"schema_version": 1, "generator": "scripts/build_docs_showcases.py", "showcases": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_data(root: Path, data: dict[str, Any]) -> None:
    path = root / DATA_RELATIVE
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def validate_showcase(entry: dict[str, Any]) -> list[str]:
    """Return problems with one showcase record (missing metadata, leaked paths, empty steps)."""
    problems: list[str] = []
    ident = entry.get("id", "?")
    for key in ("id", "kind", "title", "note", "reproduce", "generated", "kit_version", "steps"):
        if not entry.get(key):
            problems.append(f"{ident}: missing {key}")
    if entry.get("kind") not in {"real", "simulation"}:
        problems.append(f"{ident}: kind must be 'real' or 'simulation'")
    for language in ("en", "vi"):
        for key in ("title", "note"):
            if not (entry.get(key) or {}).get(language):
                problems.append(f"{ident}: {key}.{language} is empty")
    if "build_docs_showcases.py" not in str(entry.get("reproduce", "")):
        problems.append(f"{ident}: reproduce must name scripts/build_docs_showcases.py")
    for index, step in enumerate(entry.get("steps") or []):
        if not step.get("call") or not step.get("output"):
            problems.append(f"{ident}: step {index} needs call and output")
    leaked = find_local_paths(json.dumps(entry, ensure_ascii=False))
    if leaked:
        problems.append(f"{ident}: local paths in output: {sorted(set(leaked))[:3]}")
    return problems


def _pair(text: dict[str, str], tag: str = "span", extra: str = "") -> str:
    return f'<{tag} lang="en"{extra}>{escape(text["en"])}</{tag}><{tag} lang="vi"{extra}>{escape(text["vi"])}</{tag}>'


HEADING_PREFIX = {
    "real": {"en": "Real output: ", "vi": "Kết quả thật: "},
    "simulation": {"en": "Simulated output: ", "vi": "Kết quả mô phỏng: "},
}
KIND_LABEL = {
    "real": {"en": "Real run", "vi": "Chạy thật"},
    "simulation": {"en": "Simulation", "vi": "Mô phỏng"},
}


def render_showcase(entry: dict[str, Any]) -> str:
    ident = entry["id"]
    kind = entry["kind"]
    parts = [
        f'<section class="showcase" id="showcase-{ident}" aria-labelledby="showcase-{ident}-title" data-kind="{kind}">',
        '<div class="showcase-head">',
        f'<h3 id="showcase-{ident}-title">{_pair(HEADING_PREFIX[kind])}{_pair(entry["title"])}</h3>',
        f'<p class="showcase-meta"><span class="showcase-badge showcase-badge-{kind}">{_pair(KIND_LABEL[kind])}</span> '
        f'<span>minecraftkit {escape(entry["kit_version"])}</span> · '
        f'<span lang="en">generated</span><span lang="vi">tạo ngày</span> <time datetime="{escape(entry["generated"])}">{escape(entry["generated"])}</time></p>',
        "</div>",
        f'<p class="showcase-note" lang="en">{escape(entry["note"]["en"])}</p>',
        f'<p class="showcase-note" lang="vi">{escape(entry["note"]["vi"])}</p>',
    ]
    for step in entry["steps"]:
        trimmed = step.get("trimmed", False)
        output_label = (
            {"en": "Output (trimmed, “…” marks cuts)", "vi": "Kết quả (đã rút gọn, “…” là chỗ cắt)"}
            if trimmed else {"en": "Output", "vi": "Kết quả"}
        )
        parts += [
            f'<p class="showcase-step">{_pair(step["label"])}</p>',
            f'<div class="docs-code showcase-call"><pre tabindex="0"><code>{escape(step["call"])}</code></pre></div>',
            '<details class="showcase-output" open>',
            f"<summary>{_pair(output_label)}</summary>",
            f'<pre class="showcase-pre" tabindex="0"><code>{escape(step["output"])}</code></pre>',
            "</details>",
        ]
    for image in entry.get("images", []):
        parts += [
            '<figure class="showcase-figure">',
            f'<img src="{escape(image["src"])}" width="{int(image["width"])}" height="{int(image["height"])}" '
            f'alt="{escape(image["alt"]["en"])}" loading="lazy" decoding="async">',
            f"<figcaption>{_pair(image['caption'])}</figcaption>",
            "</figure>",
        ]
    parts.append(
        f'<p class="showcase-repro"><span lang="en">Reproduce:</span><span lang="vi">Chạy lại:</span> <code>{escape(entry["reproduce"])}</code></p>'
    )
    parts.append("</section>")
    return "\n".join(parts)


def render_page(page: str, data: dict[str, Any]) -> str:
    """Replace every showcase marker block in ``page`` with the rendered data."""
    by_id = {entry["id"]: entry for entry in data.get("showcases", [])}
    missing = sorted(set(MARKER_PATTERN.findall(page)) - set(by_id))
    if missing:
        raise ValueError(f"docs.html has showcase markers without data: {missing}")

    def replace(match: re.Match[str]) -> str:
        ident = match.group(1)
        return f"<!-- showcase:{ident} -->\n{render_showcase(by_id[ident])}\n<!-- /showcase:{ident} -->"

    page = MARKER_PATTERN.sub(replace, page)
    return TOC_PATTERN.sub(lambda _match: "<!-- toc -->\n" + render_toc(page) + "\n<!-- /toc -->", page)


TOC_PATTERN = re.compile(r"<!-- toc -->.*?<!-- /toc -->", re.DOTALL)
SECTION_PATTERN = re.compile(r'<section class="doc-section" id="([a-z0-9-]+)".*?</section>', re.DOTALL)
HEADING_PATTERN = re.compile(r'<h([123]) id="([a-z0-9-]+)"[^>]*>(.*?)</h\1>', re.DOTALL)


def render_toc(page: str) -> str:
    """Build the static "On this page" list from the section headings (no JavaScript needed)."""
    items = ['<ul class="toc-list">']
    for section in SECTION_PATTERN.finditer(page):
        headings = HEADING_PATTERN.findall(section.group(0))
        if not headings:
            continue
        _, _, title = headings[0]
        items.append(f'<li data-section="{section.group(1)}"><a href="#{section.group(1)}">{title}</a>')
        children = [(ident, text) for level, ident, text in headings[1:] if level == "3"]
        if children:
            items.append("<ul>")
            items += [f'<li><a href="#{ident}">{text}</a></li>' for ident, text in children]
            items.append("</ul>")
        items.append("</li>")
    items.append("</ul>")
    return "\n".join(items)
