"""Small Markdown to HTML converter for the guides: headings, paragraphs, lists, tables, quotes, code."""

from __future__ import annotations

import html
import re

ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
RULE = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")
SLASH, HASH = {"java", "kotlin", "glsl", "groovy", "js", "gradle"}, {"python", "yaml", "yml", "bash", "sh", "toml", "mcfunction", "properties"}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "s"


def inline(text: str, link=lambda target: target) -> str:
    """Bold, emphasis, links and code inside one line of text."""
    parts, out = re.split(r"(`+)(.+?)\1", text), []
    for i in range(0, len(parts), 3):
        t = html.escape(parts[i], quote=False)
        t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(link(m[2]))}">{m[1]}</a>', t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", t)
        t = re.sub(r'(?<!["\'>=/\w])(https?://[^\s<)]+[^\s<).,;:])', r'<a href="\1">\1</a>', t)
        out.append(t)
        if i + 2 < len(parts):
            out.append(f"<code>{html.escape(parts[i + 2].strip(), quote=False)}</code>")
    return "".join(out)


def code(text: str, lang: str = "") -> str:
    comment = r"//[^\n]*" if lang in SLASH else r"(?<!\S)#[^\n]*" if lang in HASH else r"(?!)"
    pattern = re.compile(rf'(?P<c>{comment})|(?P<s>"(?:\\.|[^"\\\n])*")')
    body = pattern.sub(lambda m: f'<i class="{"c" if m["c"] else "s"}">{m[0]}</i>', html.escape(text, quote=False))
    return f'<div class="cmd{" text" if lang == "text" else ""}"><pre tabindex="0"><code>{body}</code></pre></div>'


def cells(line: str) -> list[str]:
    """Split a table row at pipes that are neither escaped nor inside code."""
    out, now, ticks, k = [], "", False, 0
    line = line.strip().removeprefix("|")
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    while k < len(line):
        c = line[k]
        if c == "\\" and line[k + 1:k + 2] == "|":
            now, k = now + "|", k + 2
            continue
        if c == "`":
            ticks = not ticks
        if c == "|" and not ticks:
            out.append(now.strip())
            now = ""
        else:
            now += c
        k += 1
    return [*out, now.strip()]


def markdown(text: str, link=lambda target: target, shift: int = 1) -> str:
    """Convert a document. shift moves every heading down by that many levels."""
    lines, out, i = text.replace("\r", "").split("\n"), [], 0
    if lines and lines[0] == "---" and "---" in lines[1:]:
        i = lines.index("---", 1) + 1
    while i < len(lines):
        line = lines[i]
        bare = line.lstrip()
        if not bare:
            i += 1
        elif bare.startswith("```"):
            pad, lang, body = len(line) - len(bare), bare.strip("` \t"), []
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                body.append(lines[i][pad:] if not lines[i][:pad].strip() else lines[i])
                i += 1
            i += 1
            out.append(code("\n".join(body), lang))
        elif m := HEADING.match(line):
            level = min(6, len(m[1]) + shift)
            out.append(f'<h{level} id="g-{slug(m[2])}">{inline(m[2].rstrip(" #"), link)}</h{level}>')
            i += 1
        elif bare.startswith("|") and i + 1 < len(lines) and RULE.match(lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            head = "".join(f"<th>{inline(c, link)}</th>" for c in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{inline(c, link)}</td>" for c in r) + "</tr>" for r in rows[2:])
            out.append(f'<div class="wide"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        elif ITEM.match(line):
            block = []
            while i < len(lines):
                now, after = lines[i], lines[i + 1] if i + 1 < len(lines) else ""
                if ITEM.match(now) or (now.strip() and now[0] in " \t") or (not now.strip() and (ITEM.match(after) or after.startswith("  "))):
                    block.append(now)
                    i += 1
                elif now.strip() and block and block[-1].strip() and not HEADING.match(now) and not now.startswith(("```", "|", ">")):
                    block.append("  " + now)
                    i += 1
                else:
                    break
            out.append(_list(block, link))
        elif bare.startswith(">"):
            body = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                body.append(lines[i].lstrip()[1:].removeprefix(" "))
                i += 1
            out.append(f"<blockquote>{markdown(chr(10).join(body), link, shift)}</blockquote>")
        elif m := re.fullmatch(r"!\[(.*?)\]\((.*?)\)", bare.strip()):
            out.append(f'<p class="picture"><img src="{link(m[2])}" alt="{html.escape(m[1])}" loading="lazy"></p>')
            i += 1
        elif bare.strip("-") == "" or bare.strip("*") == "":
            i += 1
        else:
            body = []
            while i < len(lines) and lines[i].strip() and not HEADING.match(lines[i]) and not lines[i].lstrip().startswith(("```", ">")) and not (body and (ITEM.match(lines[i]) or lines[i].lstrip().startswith("|"))):
                body.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(body), link)}</p>")
    return "\n".join(out)


def _list(block: list[str], link) -> str:
    first = ITEM.match(block[0])
    base, items = len(first[1]), []
    for line in block:
        m = ITEM.match(line)
        if m and len(m[1]) <= base:
            items.append([m[3]])
        else:
            items[-1].append(line)
    out = []
    for text, *rest in items:
        words = [text]
        while rest and rest[0].strip() and not ITEM.match(rest[0]) and not rest[0].lstrip().startswith(("```", "|")):
            words.append(rest.pop(0).strip())
        pad = min((len(r) - len(r.lstrip()) for r in rest if r.strip()), default=0)
        inner = markdown("\n".join(r[pad:] for r in rest), link) if any(r.strip() for r in rest) else ""
        out.append(f"<li>{inline(' '.join(words), link)}{inner}</li>")
    tag = "ol" if first[2][0].isdigit() else "ul"
    return f"<{tag}>{''.join(out)}</{tag}>"
