#!/usr/bin/env python3
"""Does the right guide start? An assistant sees only names and descriptions of the skills, and cuts them when the list is long.

The tests here read the file of prompts and the descriptions, offline. Whether an assistant really chooses well is measured by a judge, any
command that reads a question and answers with JSON:

    python tests/test_routing.py --judge "claude -p --model haiku"                 all prompts, descriptions as they are
    python tests/test_routing.py --judge "..." --cut 110                            as a long list shows them: the first 110 characters
    python tests/test_routing.py --judge "..." --skills FOLDER                      descriptions of another copy, to compare before and after

tests/routing.json: "should" (this skill has to start), "near-miss" (its words, but the work of a neighbour), "combo" (two skills),
"none" (nothing of ours, also other games).
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KINDS = ("should", "near-miss", "combo", "none")
VIETNAMESE = re.compile(r"[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]", re.I)
SEEN = 110                                                                   # so much of a description is left when an assistant has many skills


def descriptions(root: Path = ROOT) -> dict[str, str]:
    """Skill name -> description, the core skill first."""
    out = {}
    for file in (root / "SKILL.md", *sorted((root / "skill-wrappers").glob("*/SKILL.md"))):
        head = file.read_text(encoding="utf-8").split("\n---", 1)[0]
        out[re.search(r"^name: *(\S+)", head, re.M)[1]] = re.search(r"^description: *(.+)$", head, re.M)[1].strip().strip('"')
    return out


def prompts() -> list[dict]:
    return json.loads((ROOT / "tests" / "routing.json").read_text(encoding="utf-8"))


class Prompts(unittest.TestCase):
    def test_every_skill_is_asked_for_and_nearly_missed(self) -> None:
        rows, skills = prompts(), descriptions()
        self.assertEqual(len({r["id"] for r in rows}), len(rows), "an id stands there twice")
        for row in rows:
            with self.subTest(row["id"]):
                self.assertIn(row["kind"], KINDS)
                self.assertLessEqual(set(row["expected"]), set(skills))
                self.assertEqual(len(row["expected"]), {"none": 0, "combo": 2}.get(row["kind"], 1))
                if row["kind"] in ("should", "near-miss"):
                    self.assertEqual(row["id"].rsplit(".", 1)[0] in row["expected"], row["kind"] == "should")
        for skill in skills:
            mine = [r for r in rows if r["id"].startswith(skill + ".")]
            with self.subTest(skill):
                self.assertGreaterEqual(sum(r["kind"] == "should" for r in mine), 3)
                self.assertGreaterEqual(sum(r["kind"] == "near-miss" for r in mine), 1)
        spoken = [r for r in rows if r["kind"] == "should"]
        self.assertGreaterEqual(sum(bool(VIETNAMESE.search(r["prompt"])) for r in spoken), len(spoken) // 3)


class Descriptions(unittest.TestCase):
    """Assistants give the list of all skills little room and cut from the end, so what people say has to stand first."""

    def test_the_whole_list_is_short(self) -> None:
        texts = descriptions()
        self.assertLessEqual(sum(map(len, texts.values())), 5500)
        for name, text in texts.items():
            with self.subTest(name):
                self.assertLessEqual(len(text), 420)

    def test_the_part_that_is_always_seen_says_what_people_say(self) -> None:
        technical = {"mc-suite"}                                             # names of tools, the same in every language
        for name, text in descriptions().items():
            with self.subTest(name):
                self.assertIn("minecraft", text[:SEEN].lower())
                if name not in technical:
                    self.assertGreaterEqual(len(VIETNAMESE.findall(text[:SEEN])), 3, text[:SEEN])

    def test_a_neighbour_that_is_named_exists(self) -> None:
        texts = descriptions()
        for name, text in texts.items():
            for other in re.findall(r"\bmc-[a-z]+\b(?!\*)", text):
                with self.subTest(name, other=other):
                    self.assertIn(other, texts)


# ---------------------------------------------------------------- the judge
QUESTION = """An assistant has these skills. It sees only their names and descriptions:

{skills}

For each numbered message of a user below: which skill does the assistant load first? Answer with the one name that fits best, two names only when the message clearly asks for two different pieces of work, and [] when none of these skills is meant.
Answer with one JSON object and nothing else: {{"1": ["name"], "2": [], ...}}

{messages}
"""


def ask(command: str, skills: dict[str, str], rows: list[dict], size: int = 45) -> dict[str, list[str]]:
    out = {}
    listed = "\n".join(f"- {name}: {text}" for name, text in skills.items())
    for start in range(0, len(rows), size):
        part = rows[start:start + size]
        text = QUESTION.format(skills=listed, messages="\n".join(f"{n}. {r['prompt']}" for n, r in enumerate(part, 1)))
        for _ in range(3):
            answer = subprocess.run(shlex.split(command), input=text, capture_output=True, text=True, encoding="utf-8").stdout
            try:
                said = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])
                break
            except ValueError:
                said = {}
        out.update({r["id"]: [s for s in said.get(str(n), ["(no answer)"]) if isinstance(s, str)] for n, r in enumerate(part, 1)})
    return out


def score(rows: list[dict], said: dict[str, list[str]]) -> list[str]:
    """Lines: how often all expected skills and no other were named, per kind of prompt, then every miss."""
    lines, all_right = [], 0
    for kind in KINDS:
        mine = [r for r in rows if r["kind"] == kind]
        right = [r for r in mine if set(said[r["id"]]) == set(r["expected"]) or kind == "combo" and set(said[r["id"]]) and set(said[r["id"]]) <= {*r["expected"], "minecraftkit"}]
        all_right += len(right)
        lines.append(f"  {kind:10} {len(right)}/{len(mine)}")
    lines.insert(0, f"right {all_right}/{len(rows)} = {100 * all_right / len(rows):.1f} %")
    return lines + [f"  miss {r['id']:18} wanted {','.join(r['expected']) or '-'}, said {','.join(said[r['id']]) or '-'}: {r['prompt']}" for r in rows if set(said[r["id"]]) != set(r["expected"]) and r["kind"] != "combo"]


def judge(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--judge", required=True, metavar="COMMAND")
    p.add_argument("--cut", type=int, help="show only so many characters of every description")
    p.add_argument("--skills", type=Path, default=ROOT, metavar="FOLDER")
    a = p.parse_args(argv)
    skills = {name: text[:a.cut] for name, text in descriptions(a.skills).items()}
    print(f"{len(skills)} skills, {sum(map(len, skills.values()))} characters")
    print("\n".join(score(prompts(), ask(a.judge, skills, prompts()))))
    return 0


if __name__ == "__main__":
    if "--judge" in sys.argv:
        raise SystemExit(judge(sys.argv[1:]))
    unittest.main()
