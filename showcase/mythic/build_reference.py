#!/usr/bin/env python3
"""Rebuild data/mythic-reference.json from saved pages of the official MythicCraft wiki.

    python3 -B build_reference.py PAGES_DIR OUT.json [NAMES.json]

PAGES_DIR holds the six reference pages (agg-mechanics.html ...) and pages/<path with _ for />.html of every entry.
Only names, aliases, parameter names and links are kept: no descriptions, no examples, no code of a plugin.
mmoitems.json beside them holds the stat, trigger and skill names of MMOItems and MythicLib.
NAMES.json (optional) lists names that a running plugin knows and the wiki forgot: {"mechanics": {"name": ["alias"]}}.
"""
import html
import json
import re
import sys
from pathlib import Path

KINDS = {"mechanics": "mechanics", "conditions": "conditions", "targeters": "targeters", "triggers": "triggers",
         "ai-goals": "goals", "ai-targets": "targets"}
PLUGINS = {"mythicmobs": "MythicMobs", "modelengine": "ModelEngine", "mythiccrucible": "MythicCrucible", "mythicrpg": "MythicRPG",
           "mythicenchants": "MythicEnchants", "mythicdungeons": "MythicDungeons", "mythichud": "MythicHUD"}
# used all over the wiki's own examples, but missing in its tables
EXTRA = {"targeters": {"entitiesinradius": {"radius": ["r"]}, "livinginradius": {"radius": ["r"]}}, "mechanics": {"particle": {"size": []}, "shootskull": {"velocity": ["v"]}},
         "triggers": {"onpress": {}, "onrelease": {}}}
WIKI = "https://wiki.mythiccraft.io/"


def file_name(path):
    return (re.sub(r"[^A-Za-z0-9_.-]", "_", path)[:150] + ".html").lower()


def plain(cell):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()


def words(cell):
    """'ia, i' -> ['ia', 'i']; anything that is not a word is dropped."""
    out = []
    for word in re.split(r"[,\s]+", plain(cell)):
        word = word.strip("`'\"@~.").lower()
        if re.fullmatch(r"[a-z_$][a-z0-9_:$-]*", word) and word not in out:
            out.append(word)
    return out


def article(text):
    found = re.search(r"<article.*?</article>|<main.*?</main>", text, re.S)
    return found[0] if found else text


def parameters(text):
    """First column and alias column of every table whose head says Attribute."""
    out = {}
    for table in re.findall(r"<table.*?</table>", article(text), re.S):
        rows = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S) for row in re.findall(r"<tr.*?</tr>", table, re.S)]
        if not rows or not rows[0]:
            continue
        head = [plain(c).lower() for c in rows[0]]
        if not head[0].startswith(("attribute", "parameter", "option", "setting")):
            continue
        where = next((i for i, c in enumerate(head) if c.startswith("alias") or c == "shorthand"), None)
        for row in rows[1:]:
            names = words(row[0]) if row else []
            if not names or len(plain(row[0]).split()) > 4:
                continue
            extra = names[1:] + (words(row[where]) if where is not None and where < len(row) else [])
            out.setdefault(names[0], [])
            out[names[0]] += [w for w in extra if w not in out[names[0]] and w != names[0]]
    return out


def inherits(text):
    """'inherits every attribute of the <a>Particle</a> mechanic' -> ['particle']"""
    out = []
    body = re.sub(r'<a [^>]*href="[^"]*/([A-Za-z-]+)(?:#[^"]*)?"[^>]*>', r" [[\1]] ", article(text))
    for sentence in re.findall(r"[Ii]nherits?\b[^.]{0,220}", body):
        for link in re.findall(r"\[\[([A-Za-z-]+)\]\]", sentence):
            if link.lower() not in out and link.lower() not in ("mechanics", "targeters", "conditions", "options"):
                out.append(link.lower())
    return out


def headings(path, level):
    """Option names written as headings, such as #### PreventSunburn."""
    if not path.is_file():
        return []
    out = []
    for found in re.findall(rf"<h{level}[^>]*>(.*?)</h{level}>", article(path.read_text(errors="replace")), re.S):
        name = plain(found).replace(" #", "").strip("# ")
        if re.fullmatch(r"[A-Z][A-Za-z]+", name) and name not in out:
            out.append(name)
    return out


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    pages = {p.name.lower(): p for p in (source / "pages").glob("*.html")}
    out = {}
    for page, kind in KINDS.items():
        text = (source / f"agg-{page}.html").read_text(errors="replace")
        entries = json.loads(re.search(r'id="reference-browser-payload">(.*?)</script>', text, re.S)[1])["entries"]
        table = out.setdefault(kind, {})
        for e in entries:
            if e["wiki_slug"] not in PLUGINS:
                continue
            name = re.sub(r"[^a-z0-9_:]", "", e["name"].split("{")[0].lower())
            path = e["url"].split("#")[0].replace(WIKI, "")
            if name in (kind, page, "home"):      # the overview page itself
                continue
            entry = {}
            alias = [a for a in words(",".join(e["aliases"])) if a != name]
            if kind == "triggers":
                alias = [a for a in alias if a.startswith("on")]
            if e["wiki_slug"] != "mythicmobs":
                entry["by"] = PLUGINS[e["wiki_slug"]]
            found = pages.get(file_name(path))
            if found and "/" in path:
                body = found.read_text(errors="replace")
                if kind != "triggers":
                    entry["p"] = parameters(body)
                    up = [w for w in inherits(body) if w != name]
                    if up:
                        entry["up"] = up
                if "is Deprecated" in body:
                    entry["old"] = True
            if alias:
                entry["a"] = alias
            entry["u"] = path
            if name in table:               # two plugins use one name, e.g. jump: keep both sets of parameters
                table[name].setdefault("p", {}).update(entry.get("p", {}))
                table[name]["a"] = sorted(set(table[name].get("a", [])) | set(entry.get("a", [])))
                if "by" not in entry:
                    table[name].pop("by", None)
                continue
            table[name] = entry
    out["components"] = {}
    for file, found in pages.items():
        part = re.match(r"mythicmobs_skills_mechanics_auracomponents_([a-z]+)\.html", file)
        if part and "is Deprecated" not in found.read_text(errors="replace"):
            out["components"][part[1]] = {"p": parameters(found.read_text(errors="replace")), "u": "mythicmobs/Skills/Mechanics/AuraComponents/" + part[1]}
    for name in out["components"]:       # the old mechanic form is the component and the aura in one line
        if name in out["mechanics"]:
            out["mechanics"][name]["up"] = ["component:" + name, "aura"]
    for kind, names in EXTRA.items():
        for name, params in names.items():
            home = name if name in out[kind] else next((n for n, e in out[kind].items() if name in e.get("a", [])), name)
            out[kind].setdefault(home, {"seen": True}).setdefault("p", {}).update(params)
    common = {}
    for kind, path in (("mechanics", "mythicmobs/Skills/Mechanics"), ("targeters", "mythicmobs/Skills/Targeters")):
        common[kind] = parameters(pages[file_name(path)].read_text(errors="replace"))
    out["common"] = common
    out["mob_keys"] = headings(pages[file_name("mythicmobs/Mobs/Mobs")], 4)
    out["mob_options"] = headings(pages[file_name("mythicmobs/Mobs/Options")], 4)
    out["item_keys"] = headings(pages[file_name("mythicmobs/Items/Items")], 4)
    out["item_options"] = headings(pages[file_name("mythicmobs/Items/Options")], 4)
    if (source / "mmoitems.json").is_file():        # {"stats": [...], "triggers": [...], "skills": [...]} from docs.phoenixdevt.fr
        out["mmoitems"] = json.loads((source / "mmoitems.json").read_text())
    if len(sys.argv) > 3:
        for kind, names in json.loads(Path(sys.argv[3]).read_text()).items():
            for name, extra in names.items():
                if extra.get("target"):          # the plugin keeps goals and target selectors in one list
                    out["targets"].setdefault(name, {"a": extra.get("a", []), "seen": True})
                    continue
                known = {n for n, e in out[kind].items() for n in [n, *e.get("a", [])]}
                fresh = [a for a in extra.get("a", []) if a not in known]
                if name in known:
                    home = name if name in out[kind] else next(n for n, e in out[kind].items() if name in e.get("a", []))
                    if fresh:
                        out[kind][home]["a"] = out[kind][home].get("a", []) + fresh
                    have = out[kind][home].get("p", {})
                    taken = {n for m, a in have.items() for n in [m, *a]}
                    for word, more in extra.get("p", {}).items():
                        if not taken & {word, *more}:
                            out[kind][home].setdefault("p", {})[word] = more
                else:
                    out[kind][name] = {**({"by": extra["by"]} if extra.get("by") else {}), **({"a": fresh} if fresh else {}), "seen": True}
    print({k: len(v) for k, v in out.items()})
    target.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
