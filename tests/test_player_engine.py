"""The minds of the test player without any model: a pretended assistant program, a pretended body and a pretended provider, but the real server, wire and engine."""
from __future__ import annotations

import base64
import contextlib
import datetime
import http.server
import json
import os
import queue
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path, PureWindowsPath
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import player_engine as engine  # noqa: E402
import player_mcp as hands_file  # noqa: E402
from mckit_project import Stop  # noqa: E402

JPEG = base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAAQABwBAREA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUF"
                        "BAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/9oACAEBAAA/APn+iiiiiiiiv//Z")

# The pretended `claude`: takes the same options, starts the real MCP server from the same file, and plays a list of moves instead of thinking.
PROGRAM = '''#!%s -BS
import json, os, subprocess, sys, threading, queue, time
argv, state = sys.argv[1:], os.environ["PRETEND_DIR"]
if "--version" in argv: print("9.9.9 (pretended)"); raise SystemExit
def option(name): return argv[argv.index(name) + 1]
with open(state + "/seen.jsonl", "a") as f: f.write(json.dumps({"argv": argv, "cwd": os.getcwd(), "files": os.listdir("."), "env": sorted(os.environ)}) + "\\n")
if "/usage" in argv:
    print(json.dumps({"type": "result", "result": "You are using your subscription\\n\\nCurrent session: %%s%%%% used - resets 5am\\nCurrent week (all models): %%s%%%% used" %% (os.environ.get("PRETEND_USED", "12"), os.environ.get("PRETEND_WEEK", "91"))})); raise SystemExit
def out(**m): print(json.dumps(m), flush=True)
inbox = queue.Queue()
def read():
    for line in sys.stdin: inbox.put(json.loads(line))
    inbox.put(None)
threading.Thread(target=read, daemon=True).start()
def heard(m):
    with open(state + "/heard.jsonl", "a") as f: f.write(json.dumps(m) + "\\n")
    return m
heard(inbox.get(timeout=10))
if "--mcp-config" not in argv:
    out(type="result", subtype="success", is_error=False, result=os.environ.get("PRETEND_ANSWER", "nothing"), total_cost_usd=0.001); raise SystemExit
card = json.load(open(option("--mcp-config")))["mcpServers"]["body"]
server = subprocess.Popen([card["command"], *card["args"]], env={**os.environ, **card["env"]}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
number = 0
def rpc(method, **params):
    global number; number += 1
    server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}) + "\\n"); server.stdin.flush()
    return json.loads(server.stdout.readline())["result"]
rpc("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={})
tools = ["mcp__body__" + t["name"] for t in rpc("tools/list")["tools"]] + json.loads(os.environ.get("PRETEND_EXTRA", "[]"))
out(type="system", subtype="init", tools=tools, mcp_servers=[{"name": "body", "status": "connected"}], skills=[], slash_commands=[], model="pretended", claude_code_version="9.9.9", apiKeySource="none", cwd=os.getcwd())
played = state + "/session"; session = int(open(played).read()) if os.path.exists(played) else 0; open(played, "w").write(str(session + 1))
moves = json.load(open(state + "/moves.json"))[session]
usage, spent = {"input_tokens": 5, "output_tokens": 7, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}, 0.0
def turn_over(text, subtype="success", **more): out(type="result", subtype=subtype, is_error=subtype != "success", result=text, num_turns=1, total_cost_usd=round(spent, 4), usage=usage, **more)
at = 0
while at < len(moves):
    move, at = moves[at], at + 1
    if move[0] == "call":
        spent += 0.01; use = "toolu_%%d" %% number
        out(type="assistant", message={"id": "msg_%%d" %% number, "content": [{"type": "tool_use", "id": use, "name": "mcp__body__" + move[1], "input": move[2]}], "usage": usage})
        answer = rpc("tools/call", name=move[1], arguments=move[2])
        with open(state + "/answers.jsonl", "a") as f: f.write(json.dumps(answer) + "\\n")
        out(type="user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": use, "content": answer["content"]}]})
    elif move[0] == "say":
        out(type="assistant", message={"id": "msg_say_%%d" %% at, "content": [{"type": "text", "text": move[1]}], "usage": usage}); turn_over(move[1])
        if at < len(moves): heard(inbox.get(timeout=15))
    elif move[0] == "think":
        end = time.time() + move[1]
        while time.time() < end:
            try: m = inbox.get(timeout=max(0.01, end - time.time()))
            except queue.Empty: break
            heard(m)
            if m and m.get("type") == "control_request":
                out(type="control_response", response={"subtype": "success", "request_id": m["request_id"]}); turn_over(None, "error_during_execution", terminal_reason="aborted_streaming")
                heard(inbox.get(timeout=5)); break
    elif move[0] == "event": out(**move[1])
    elif move[0] == "die": server.terminate(); sys.stderr.write("something broke in /home/somebody/x\\n"); raise SystemExit(3)
while inbox.get() is not None: pass
server.stdin.close(); server.wait(5)
'''


class PretendBody:
    """The calls of player_body.Body, with nothing behind them."""

    def __init__(self, out: Path, language: str = "en", over_after: int = 999):
        self.out, self.language, self.over_after = Path(out), language, over_after
        (self.out / "pictures").mkdir(parents=True, exist_ok=True)
        self.news, self.steps, self.over, self.acts, self.happened, self.began = queue.Queue(), 0, "", [], [], time.time()
        self.window = None

    def note(self, kind, **more):
        with (self.out / "timeline.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time() - self.began, 2), "kind": kind, **more}, ensure_ascii=False) + "\n")

    def act(self, verb, args, expect=""):
        self.acts.append((verb, args, expect))
        if verb == "press" and args.get("words") == "trap":
            raise RuntimeError("/home/somebody/secret.py line 7")
        if verb in ("wish", "diary", "leave"):
            self.note(verb, **args)
            self.over = self.over or ("left" if verb == "leave" else "")
            return {"did": "Written.", "changed": False, "stopped_by": "", "seconds": 0.0}
        self.steps += 1
        return {"did": f"You did {verb}.", "changed": True, "stopped_by": "", "seconds": 0.1}

    def perceive(self, eyes=False):
        if self.steps >= self.over_after:
            self.over = "time"
        moment = {"happened": self.happened, "window": self.window, "over": self.over, "late": "over" if self.over else "", "enough": False}
        self.happened = []
        if eyes:
            (self.out / "pictures" / "001.jpg").write_bytes(JPEG)
            moment["picture"] = "001.jpg"
        return moment

    def tell(self, moment, outcome=None):
        return "\n".join([outcome["did"], *(e["words"] for e in moment["happened"])])


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


@unittest.skipIf(os.name == "nt", "the pretended program is a POSIX script")
class WithProgram(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-r", str(self.folder)], check=False))
        (self.folder / "bin").mkdir()
        program = self.folder / "bin" / "claude"
        program.write_text(PROGRAM % sys.executable)
        program.chmod(program.stat().st_mode | stat.S_IEXEC)
        change = mock.patch.dict(os.environ, {"PATH": f"{self.folder / 'bin'}{os.pathsep}{os.environ['PATH']}", "PRETEND_DIR": str(self.folder), "MCKIT_CACHE": str(self.folder / "cache"), "ANTHROPIC_API_KEY": "sk-not-for-the-plan", "CLAUDECODE": "1"})
        change.start()
        self.addCleanup(change.stop)
        engine.agree("claude")

    def play(self, *sessions, body=None, answer=None, plan=False, **more):
        """One evening. The question about leaks and the look at the plan start programs of their own, so only the tests about them get those."""
        (self.folder / "moves.json").write_text(json.dumps(sessions))
        self.body = body or PretendBody(self.folder / "out")
        player = engine.Claude()
        player._version = None if answer or plan else "9.9.9"
        change = [mock.patch.dict(os.environ, {"PRETEND_ANSWER": answer or "nothing"})]
        change += [] if plan else [mock.patch.object(engine.Claude, "plan", return_value={"hours": 12.0, "week": 91.0})]
        change += [] if answer else [mock.patch.object(engine, "leak_check", return_value={"asked": "before", "project": [], "program": []})]
        with contextlib.ExitStack() as all_of_them:
            for one in change:
                all_of_them.enter_context(one)
            return engine.evening(self.body, {"id": "child", "name": "Tim", "age": 11}, self.body.out, tell=lambda *_: None, player=player, **more)

    def test_an_evening_from_the_first_look_to_the_last_words(self):
        r = self.play([["call", "look", {"photo": True}], ["call", "wish", {"words": "a boat", "why": "I like boats"}], ["call", "press", {"words": "Shop", "expect": "a shop"}], ["call", "diary", {"words": "It says null."}],
                       ["call", "leave", {"why": "bed time"}], ["say", "It was a harbour. I would come back."]], plan=True)
        self.assertEqual((r["why"], r["tale"], r["steps"], r["chapters"], r["independent"]), ("left", "It was a harbour. I would come back.", 2, 1, True))
        self.assertEqual([a[0] for a in self.body.acts], ["look", "wish", "press", "diary", "leave"])
        self.assertEqual(self.body.acts[2], ("press", {"words": "Shop"}, "a shop"), "the guess goes to the body apart from the act")
        first, *_, last = lines(self.folder / "answers.jsonl")
        self.assertEqual([c["type"] for c in first["content"]], ["text", "image"])
        self.assertEqual(base64.b64decode(first["content"][1]["data"]), JPEG)
        self.assertIn("A friend asks you", last["content"][0]["text"])
        self.assertIn("It says null.", last["content"][0]["text"], "his own diary comes back for the tale")
        self.assertEqual(json.loads((self.body.out / "evening.json").read_text())["plan"], {"before": 12.0, "after": 12.0, "week": 91.0})
        self.assertAlmostEqual(r["usd"], 0.05)
        self.assertEqual(r["tokens"]["requests"], 6)
        self.assertFalse((self.body.out / "wire.json").exists(), "the token of the evening is gone")

    def test_the_mind_is_alone(self):
        self.play([["call", "leave", {"why": "x"}], ["say", "Fine."]])
        seen = [s for s in lines(self.folder / "seen.jsonl") if "--mcp-config" in s["argv"]][0]
        argv = seen["argv"]
        for name, value in (("--tools", ""), ("--setting-sources", ""), ("--permission-mode", "dontAsk"), ("--allowedTools", "mcp__body")):
            self.assertEqual(argv[argv.index(name) + 1], value, name)
        self.assertTrue({"--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands", "--system-prompt-file", "--max-turns", "--max-budget-usd"} <= set(argv))
        self.assertFalse([a for a in argv if "dangerous" in a or "bypass" in a])
        self.assertEqual(seen["files"], [], "the folder of the mind is empty")
        self.assertRegex(Path(seen["cwd"]).name, r"^evening-\w+$")
        self.assertFalse(Path(seen["cwd"]).exists(), "and it is taken away afterwards")
        self.assertNotIn("ANTHROPIC_API_KEY", seen["env"], "a key would be billed instead of the plan")
        self.assertNotIn("CLAUDECODE", seen["env"])
        self.assertIn("CLAUDE_CODE_DISABLE_ATTACHMENTS", seen["env"])

    def test_a_mind_with_more_than_the_body_does_not_play(self):
        with mock.patch.dict(os.environ, {"PRETEND_EXTRA": '["Bash"]'}), self.assertRaisesRegex(Stop, "more than the body: Bash"):
            self.play([["call", "look", {}], ["say", "x"]])
        self.assertEqual(self.body.acts, [])

    def test_hands_that_come_too_late_do_not_end_the_evening(self):
        with mock.patch.object(engine.Claude, "has_hands", side_effect=[False, True]):
            r = self.play([["call", "look", {}]], [["call", "look", {}], ["call", "leave", {"why": "x"}], ["say", "Fine."]])
        self.assertEqual((r["why"], r["tale"], r["chapters"]), ("left", "Fine.", 2))
        ready = {"mcp_servers": [{"name": "body", "status": "connected"}]}
        self.assertEqual([engine.Claude.has_hands(i) for i in (ready, {"mcp_servers": [{"name": "body", "status": "failed"}]}, {})], [True, False, False])

    def test_a_long_evening_is_cut_into_chapters_with_a_memory(self):
        walk = ["call", "walk", {"where": "forward"}]
        with mock.patch.object(engine, "CHAPTER", 3):
            r = self.play([walk] * 3 + [["call", "press", {"words": "x", "expect": "y"}], ["say", "A town. Shop is north. I want the tower."]], [walk, ["call", "leave", {"why": "tired"}], ["say", "Good."]])
        self.assertEqual((r["chapters"], r["steps"], r["tale"]), (2, 4, "Good."))
        self.assertNotIn("press", [a[0] for a in self.body.acts], "while he thinks his hands rest")
        starts = [m for m in lines(self.folder / "heard.jsonl") if "same evening" in json.dumps(m)]
        self.assertEqual(len(starts), 1)
        self.assertIn("Shop is north", json.dumps(starts[0]))
        self.assertIn("You did walk.", json.dumps(starts[0]), "what happened last goes along")
        self.assertIn("I want the tower", (self.body.out / "memory.md").read_text())

    def test_the_same_player_comes_back_and_remembers(self):
        self.play([["call", "look", {}], ["call", "leave", {"why": "bed"}], ["say", "A harbour. I still want that lantern."]])
        yesterday = self.body.out
        (self.folder / "session").unlink()
        r = self.play([["call", "leave", {"why": "x"}], ["say", "The shop has moved."]], body=PretendBody(self.folder / "tomorrow"), again=yesterday)
        first = [m for m in lines(self.folder / "heard.jsonl") if m.get("type") == "user"][-1]["message"]["content"][-1]["text"]
        self.assertIn("It is the next evening.", first)
        self.assertIn("I still want that lantern.", first)
        self.assertEqual(r["tale"], "The shop has moved.")
        memory = (self.folder / "tomorrow" / "memory.md").read_text()
        self.assertTrue("still want that lantern" in memory and "shop has moved" in memory, "the third evening knows both")

    def test_bad_news_interrupts_a_long_thought_once(self):
        body = PretendBody(self.folder / "out")
        threading.Timer(1.2, lambda: body.news.put({"what": "hurt", "words": "Ouch! A zombie hits you.", "weight": 3})).start()
        with mock.patch.object(engine, "PUSH_AFTER", 0.3):
            r = self.play([["call", "look", {}], ["think", 8], ["call", "leave", {"why": "ow"}], ["say", "A zombie."]], body=body)
        self.assertEqual(r["why"], "left")
        heard = lines(self.folder / "heard.jsonl")
        order = [m.get("request", {}).get("subtype") or m["message"]["content"][-1]["text"] for m in heard[-2:]]
        self.assertEqual(order, ["interrupt", "Ouch! A zombie hits you."])
        self.assertEqual([m["words"] for m in lines(body.out / "timeline.jsonl") if m["kind"] == "push"], ["Ouch! A zombie hits you."])

    def test_news_stands_in_the_next_answer(self):
        body = PretendBody(self.folder / "out")
        body.happened = [{"what": "chat", "words": "Lan says: hello!", "weight": 1}]
        self.play([["call", "wait", {"seconds": 1}], ["call", "leave", {"why": "x"}], ["say", "x."]], body=body)
        self.assertIn("Lan says: hello!", lines(self.folder / "answers.jsonl")[0]["content"][0]["text"])

    def test_the_plan_of_the_user_has_a_limit(self):
        for used, reason in (({"PRETEND_USED": "80"}, "80 % of the five-hour window"), ({"PRETEND_WEEK": "95"}, "95 % of the week")):
            with mock.patch.dict(os.environ, used), self.assertRaisesRegex(Stop, reason):
                self.play([["say", "x"]], plan=True)
        self.assertNotIn("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", lines(self.folder / "seen.jsonl")[-1]["env"], "with it the program shows old numbers")
        warning = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "rateLimitType": "five_hour", "utilization": 0.83}}
        r = self.play([["call", "look", {}], ["event", warning], ["think", 0.6], ["call", "walk", {"where": "back"}], ["call", "leave", {"why": "must go"}], ["say", "Too short."]])
        self.assertEqual((r["why"], r["tale"], r["steps"]), ("plan", "Too short.", 1))
        self.assertNotIn("walk", [a[0] for a in self.body.acts])

    def test_the_plan_is_looked_at_again_between_two_chapters(self):
        walk = ["call", "walk", {"where": "forward"}]
        numbers = [{"hours": 70.0}, {"hours": 81.0}, {"hours": 81.0}]
        with mock.patch.object(engine, "CHAPTER", 2), mock.patch.object(engine.Claude, "plan", side_effect=numbers):
            r = self.play([walk, walk, ["say", "A town."]], [["think", 0.5], walk, ["call", "leave", {"why": "must go"}], ["say", "Too short."]], plan=True, answer="nothing")
        self.assertEqual((r["why"], r["tale"], r["steps"]), ("plan", "Too short.", 2))

    def test_old_numbers_of_the_plan_do_not_count(self):
        now = datetime.datetime(2026, 12, 23, 5, 45)
        text = "Current session: 79% used \u00b7 resets Dec 23, {} (UTC)\nCurrent week (all models): 81% used \u00b7 day 5 of 7 \u00b7 resets Dec 26, 3am (UTC)\nCurrent week (Fable): 0% used"
        self.assertEqual(engine.Claude.read_plan(text.format("5:40am"), now), {"week": 81.0}, "that window is over: how much of the new one is used, nobody knows")
        self.assertEqual(engine.Claude.read_plan(text.format("10:40am"), now), {"hours": 79.0, "week": 81.0})
        self.assertEqual(engine.Claude.read_plan("Current session: 5% used \u00b7 resets Jan 1, 12am (UTC)", datetime.datetime(2026, 12, 31, 23)), {"hours": 5.0})
        self.assertEqual(engine.Claude.read_plan("You are using an API key.", now), {})

    def test_nobody_plays_before_the_user_said_yes_once(self):
        (self.folder / "cache" / "player" / "agreed.json").unlink()
        with self.assertRaisesRegex(Stop, "has not agreed yet") as caught:
            self.play([["say", "x"]], plan=True, answer="x")
        self.assertIn("Ask him once", caught.exception.do)
        self.assertFalse((self.folder / "seen.jsonl").exists(), "not even a question was asked")
        self.assertTrue(engine.agreed("local"), "a model on this computer costs nothing")

    def test_a_mind_that_knows_the_project_is_no_stranger(self):
        with self.assertRaisesRegex(Stop, "knows the project"):
            self.play([["say", "x"]], answer="The rules say this server was built with MCKit.")
        self.assertEqual(self.body.acts, [])

    def test_leaks_are_asked_once_per_version_and_told(self):
        for _ in range(2):
            (self.folder / "session").unlink(missing_ok=True)
            r = self.play([["call", "leave", {"why": "x"}], ["say", "x."]], answer="Folder /var/tmp/evening-1, Linux, mail someone@example.org, date 2026-12-23")
        self.assertEqual(r["leaks"]["project"], [])
        self.assertEqual(r["leaks"]["program"], ["mail address", "folder", "kind of computer", "date"])
        self.assertEqual(len([s for s in lines(self.folder / "seen.jsonl") if "--mcp-config" not in s["argv"] and "/usage" not in s["argv"]]), 1)
        self.assertNotIn("someone@example.org", (self.folder / "cache" / "player" / "leaks.json").read_text())

    def test_logs_hold_nothing_about_the_user(self):
        self.play([["call", "look", {"photo": True}], ["say", f"I am in {Path.home()}/secret and write to someone@example.org"], ["call", "leave", {"why": "x"}], ["say", "Bye someone@example.org."]])
        text = "".join((self.body.out / name).read_text(encoding="utf-8") for name in ("stream.jsonl", "evening.json"))
        self.assertIn("<mail>", text)
        for word in ("someone@example.org", f"{Path.home()}/secret", base64.b64encode(JPEG).decode()[:40]):
            self.assertNotIn(word, text)

    def test_paths_of_windows_leave_the_logs_too(self):
        clean = engine.Cleaner(PureWindowsPath(r"C:\Users\Nguyen Van A"))
        for said, left in ((r"I am in C:\Users\Nguyen Van A\Desktop\server now", "I am in <path> now"), ("C:/Users/Nguyen Van A/x.txt.", "<path>"), (r"see D:\games\mc\world and https://example.org/a", "see <path> and https://example.org/a"),
                           ("Nguyen Van A plays", "<user> plays"), ("at 10:30 to/from the shop", "at 10:30 to/from the shop")):
            self.assertEqual(clean.text(said), left)

    def test_cut_off_from_outside_the_acts_the_words_and_the_price_stay(self):
        """A polite kill in the middle of a thought. The program tells its price only when a turn ends, so the turn is ended first."""
        threading.Timer(2.5, os.kill, (os.getpid(), signal.SIGTERM)).start()
        moves = [["call", "look", {}], ["call", "walk", {"where": "forward"}], ["call", "diary", {"words": "The harbour is pretty."}], ["think", 30]]
        with self.assertRaises(SystemExit):
            self.play(moves)
        out = self.folder / "out"
        half = json.loads((out / "evening.json").read_text(encoding="utf-8"))
        self.assertEqual((half["why"], half["steps"], half["usd"]), ("cut off", 2, 0.03))
        told = engine.completed(half, out)
        self.assertEqual((told["steps"], told["usd"], told["usd_about"], told["last_words"]), (2, 0.03, False, "The harbour is pretty."))
        self.assertEqual([m["tokens"]["requests"] for m in lines(out / "stream.jsonl") if m["kind"] == "used"], [1, 2, 3])

    def test_a_program_that_dies_gets_a_second_chance_and_then_the_evening_ends(self):
        r = self.play([["call", "look", {}], ["call", "diary", {"words": "The bridge has a hole."}], ["die"]], [["call", "walk", {"where": "1"}], ["call", "leave", {"why": "x"}], ["say", "Odd."]])
        self.assertEqual((r["why"], r["tale"], r["chapters"]), ("left", "Odd.", 2))
        again = [m for m in lines(self.folder / "heard.jsonl") if "same evening" in json.dumps(m)]
        self.assertIn("The bridge has a hole.", json.dumps(again[0]), "the new session knows his diary")
        (self.folder / "session").unlink()
        r = self.play([["die"]], [["die"]], [["die"]])
        self.assertEqual((r["why"], r["tale"]), ("failed", ""))
        self.assertIn("<path>", r["problem"])

    def test_the_end_is_soft_and_a_silent_mind_is_asked_for_its_tale(self):
        body = PretendBody(self.folder / "out", over_after=2)
        r = self.play([["call", "look", {}], ["call", "look", {}], ["call", "walk", {"where": "1"}], ["say", "Hm."], ["say", "It was a small town."]], body=body)
        self.assertEqual((r["why"], r["tale"]), ("time", "It was a small town."))
        self.assertEqual([a[0] for a in body.acts], ["look", "look", "leave"])
        self.assertIn("A friend asks you", json.dumps(lines(self.folder / "heard.jsonl")[-1]))

    def test_an_assistant_without_an_evening_ends_by_itself(self):
        """The evening died hard: the server ends the program that started it, or it would go on alone and use up the plan."""
        hands = hands_file.Hands(PretendBody(self.folder / "out"))
        wire = hands_file.Wire(hands)
        child = "import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-B',sys.argv[1]],stdin=subprocess.PIPE,stdout=subprocess.PIPE); print('up',flush=True); time.sleep(30)"
        # the wire lives in a process of its own, so that it can die
        keeper = subprocess.Popen([sys.executable, "-c", "import socket,sys,time\ns=socket.create_server(('127.0.0.1',0)); print(s.getsockname()[1],flush=True); c,_=s.accept(); time.sleep(0.3)"], stdout=subprocess.PIPE, text=True)
        port = keeper.stdout.readline().strip()
        program = subprocess.Popen([sys.executable, "-c", child, str(SCRIPTS / "player_mcp.py")], env={**os.environ, "PLAYER_LINK": f"{port}:x", "PLAYER_ALONE": "1"}, stdout=subprocess.PIPE)
        self.addCleanup(program.kill)
        self.assertLess(program.wait(12), 0)
        for p in (keeper, program):
            p.stdout.close()
            p.wait(5)
        wire.close()


class Table(unittest.TestCase):
    """The rules of the table without any program."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.body = PretendBody(Path(self.folder.name))

    def test_every_tool_carries_the_hints_codex_asks_for(self):
        for t in hands_file.TOOLS:
            self.assertEqual((t["annotations"]["destructiveHint"], t["annotations"]["openWorldHint"]), (False, False), t["name"])
            self.assertEqual(t["annotations"]["readOnlyHint"], t["name"] == "look")
        self.assertEqual(len(hands_file.TOOLS), 15)
        for name in ("use", "hit", "press", "say"):
            self.assertIn("expect", next(t for t in hands_file.TOOLS if t["name"] == name)["inputSchema"]["required"])

    def test_a_fault_of_the_program_tells_the_mind_nothing(self):
        text, picture, wrong = hands_file.Hands(self.body).call("press", {"words": "trap", "expect": "?"})
        self.assertEqual((text, picture, wrong), ("For a moment nothing reacts.", None, True))
        self.assertIn("RuntimeError", (self.body.out / "timeline.jsonl").read_text())

    def test_steps_run_out_softly(self):
        hands = hands_file.Hands(self.body, steps=8, chapter=99)
        said = [hands.call("look", {})[0] for _ in range(14)]
        self.assertIn("getting late", said[2])
        self.assertIn("One or two moves more", said[8])
        self.assertIn("you have to go now", said[11])
        self.assertEqual((self.body.steps, hands.why), (12, "steps"))
        self.assertEqual(hands.call("diary", {"words": "bye"})[0], "Written.")
        for acts, why in ((1, "left"), (4, "steps")):
            hands = hands_file.Hands(PretendBody(Path(self.folder.name)), steps=8, chapter=99)
            for _ in range(acts):
                hands.call("look", {})
            hands.call("leave", {"why": "bed time"})
            self.assertEqual(hands.why, why, "who goes because he was told that it is late does not leave by himself")

    def test_nobody_thinks_about_life_in_an_open_window(self):
        hands = hands_file.Hands(self.body, steps=60, chapter=2)
        self.body.window = {"title": "Shop"}
        self.assertNotIn("Put your hands down", "".join(hands.call("look", {})[0] for _ in range(3)))
        self.body.window = None
        self.assertIn("Put your hands down", hands.call("look", {})[0])

    def test_the_wire_answers_nobody_without_the_token(self):
        with hands_file.Wire(hands_file.Hands(self.body)) as wire:
            with socket.create_connection(("127.0.0.1", wire.port), 5) as sock:
                sock.sendall(b'{"token": "guess", "name": "look", "arguments": {}}\n')
                self.assertEqual(sock.recv(100), b"")
            self.assertEqual(self.body.acts, [])
            far = hands_file.Far(wire.link)
            self.addCleanup(far.close)
            text, picture, wrong = far("look", {"photo": True})
            self.assertEqual((text, base64.b64decode(picture), wrong), ("You did look.", JPEG, False))

    def test_the_server_speaks_mcp(self):
        asked = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                 {"jsonrpc": "2.0", "id": 3, "method": "resources/list"}, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "look"}}]
        replies = [hands_file.answer(m, lambda name, a: ("words", "", False)) for m in asked]
        self.assertEqual(replies[0]["result"]["protocolVersion"], hands_file.PROTOCOLS[0])
        self.assertIsNone(replies[1])
        self.assertEqual(replies[3]["error"]["code"], -32601)
        self.assertEqual(replies[4]["result"], {"content": [{"type": "text", "text": "words"}], "isError": False})

    def test_the_character_page_in_both_languages(self):
        c = {"name": {"en": "Tim", "vi": "Tí"}, "age": 11, "who": {"en": "you are impatient", "vi": "bạn nóng vội"}, "knows": {"en": ["a tablet"], "vi": ["máy tính bảng"]}, "device": "phone"}
        english, vietnamese = engine.sheet(c, "en"), engine.sheet(c, "vi")
        self.assertIn("You are Tim, 11 years old.", english)
        self.assertIn("you are impatient. You know: a tablet. You play on your phone", english)
        self.assertIn("Bạn là Tí, 11 tuổi.", vietnamese)
        for text in (english, vietnamese):
            for word in ("test", "report", "bug", "MCKit", "lỗi"):
                self.assertNotIn(word.casefold(), text.casefold().replace("latest", ""), "the mind is never told that this is a test")

    def test_no_line_skips_permissions(self):
        table = engine.Table(None, "1:x", Path(self.folder.name) / "room", Path(self.folder.name), Path(self.folder.name) / "page.txt", None, 0, 1.0)
        table.system.write_text("You are Tim.")
        found = [engine.Claude().line(table.system, Path("x"), 9, 1.0), engine.ClaudeKey().line(table.system, Path("x"), 9, 1.0)] + [m().start(table, "Go.")[0] for m in (engine.Codex, engine.Gemini, engine.Antigravity)]
        for line in found:
            self.assertFalse([w for w in line if any(bad in w for bad in ("dangerous", "yolo", "bypass", "danger-full-access"))], line[0])
        self.assertIn("--bare", found[1])
        self.assertIn("skills.include_instructions=false", found[2], "or Codex tells the mind which skills the user has")

    def test_the_loop_for_a_key(self):
        """The common chat interface: the key only in the header, pictures as a message of their own, money counted from the price."""
        asked: list[dict] = []
        moves = [[("look", {"photo": True})], [("press", {"words": "Shop", "expect": "a shop"}), ("diary", {"words": "ha"})], "I look around.", [("leave", {"why": "x"})], "A harbour."]

        class Provider(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                asked.append({"path": self.path, "key": self.headers["Authorization"], "body": json.loads(self.rfile.read(int(self.headers["Content-Length"])))})
                move = moves[len(asked) - 1]
                message = {"role": "assistant", "content": move} if isinstance(move, str) else {"role": "assistant", "content": None, "tool_calls": [{"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}} for i, (n, a) in enumerate(move)]}
                data = json.dumps({"choices": [{"message": message}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with mock.patch.dict(os.environ, {"MIND_URL": f"http://127.0.0.1:{server.server_port}/v1", "MIND_KEY": "very-secret", "MIND_PRICE": "1,10", "MCKIT_CACHE": self.folder.name}):
            engine.agree("key")
            with mock.patch.object(engine, "leak_check", return_value={"asked": True, "project": [], "program": []}):
                r = engine.evening(self.body, {"name": "Tim"}, self.body.out, engine="key", model="small", tell=lambda *_: None)
        self.assertEqual((r["why"], r["tale"], r["steps"]), ("left", "A harbour.", 2))
        self.assertAlmostEqual(r["usd"], 5 * (0.001 + 0.001))
        self.assertEqual({a["key"] for a in asked}, {"Bearer very-secret"})
        kinds = [m["role"] for m in asked[1]["body"]["messages"]]
        self.assertEqual(kinds, ["system", "user", "assistant", "tool", "user"])
        self.assertEqual(asked[1]["body"]["messages"][-1]["content"][1]["type"], "image_url")
        for f in self.body.out.rglob("*"):
            self.assertNotIn(b"very-secret", f.read_bytes() if f.is_file() else b"", f.name)

    def test_the_assistant_plays_itself_and_the_record_says_so(self):
        """--mind here: the evening waits, the MCP server of the assistant finds it through a private file, and the last words come as a page of the diary."""
        played = []

        def assistant():
            call, until = hands_file.Far(), time.time() + 10
            while not hands_file.link_file().exists() and time.time() < until:
                time.sleep(0.02)
            played.append(oct(hands_file.link_file().stat().st_mode)[-3:])
            for name, arguments in (("look", {"photo": True}), ("press", {"words": "Shop", "expect": "a shop"}), ("leave", {"why": "enough"}), ("diary", {"words": "It was a harbour."})):
                played.append(call(name, arguments))
            call.close()
        with mock.patch.dict(os.environ, {"MCKIT_CACHE": self.folder.name, "PLAYER_LINK": ""}), mock.patch.object(engine, "say", lambda *_: None):
            thread = threading.Thread(target=assistant, daemon=True)
            thread.start()
            r = engine.evening(self.body, {"name": "Tim"}, self.body.out, engine="here", tell=lambda *_: None)
            thread.join(5)
            self.assertFalse(hands_file.link_file().exists(), "the door is closed again")
        self.assertEqual((r["why"], r["tale"], r["steps"], r["independent"], r["usd"]), ("left", "It was a harbour.", 2, False, None))
        self.assertEqual(played[0], "600" if os.name != "nt" else played[0])
        self.assertEqual(base64.b64decode(played[1][1]), JPEG)
        self.assertIn("A friend asks you", played[3][0])

    def test_a_key_never_leaves_without_https(self):
        with mock.patch.dict(os.environ, {"MIND_URL": "http://example.org/v1", "MIND_KEY": "k", "MIND_MODEL": "m"}):
            self.assertIn("never sent without https", engine.Key().ready())


if __name__ == "__main__":
    unittest.main()
