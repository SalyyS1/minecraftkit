"""An evening that ends early says why: the server was gone, the player was sent away, or he had only pressed rejoin himself."""
from __future__ import annotations

import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import player  # noqa: E402
import player_report  # noqa: E402
from mckit_project import Stop  # noqa: E402
from player_minecraft import MinecraftGame  # noqa: E402
from player_wordless import Wordless  # noqa: E402
from pretend_mod import rehearsal  # noqa: E402


class Room(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="mckit-player-")
        self.addCleanup(holder.cleanup)
        self.out = Path(holder.name)

    def stage(self, name="cheat", minutes=6, language="vi"):
        body, town = rehearsal(player.character(name, language), self.out / name, (), minutes, language=language)
        self.addCleanup(body.close)
        self.senses, self.outside = body.game.senses, False
        body.game.reachable = lambda: True                               # the pretended town listens on no port
        body.game.senses = lambda: {"there": False, "why": "disconnected"} if self.outside else self.senses()
        return body, town

    def leave_for(self, body, seconds, comes_back=True):
        """Rejoin the way it is on a slow computer: gone at once, back after a while; the reflexes read all the time."""
        def rejoin():
            self.outside = True
            for _ in range(seconds):
                body.clock.sleep(1)
                body._beat()
            self.outside = not comes_back
            return True
        body.game.rejoin = rejoin


class Rejoin(Room):
    def test_his_own_coming_back_does_not_end_the_evening(self):
        """Two of three evenings ended after 1.4 and 4.7 minutes with "thrown out"; the player had pressed rejoin."""
        body, _ = self.stage()
        self.leave_for(body, 40)
        body.perceive()
        r = body.act("key", {"name": "rejoin"})
        self.assertEqual((body.over, r["changed"]), ("", True))
        self.assertNotIn("gone", [e["what"] for e in body.perceive()["happened"]])
        self.assertTrue(body.act("wait", {"seconds": 2})["did"])
        self.assertEqual(body.over, "")

    def test_a_gate_that_opens_late_is_waited_for(self):
        body, _ = self.stage()
        self.leave_for(body, 2, comes_back=False)
        body.perceive()
        sleep, waited = body.clock.sleep, [0.0]

        def slept(seconds):
            waited[0] += seconds
            self.outside = self.outside and waited[0] < 45
            sleep(seconds)
        body.clock.sleep = slept
        body.act("key", {"name": "rejoin"})
        self.assertEqual(body.over, "")

    def test_who_is_not_let_in_again_says_so(self):
        body, _ = self.stage()
        self.leave_for(body, 2, comes_back=False)
        body.perceive()
        body.act("key", {"name": "rejoin"})
        self.assertEqual((body.over, body.broke), ("not let back in", None))

    def test_who_is_sent_away_is_still_thrown_out(self):
        body, _ = self.stage()
        body.perceive()
        self.outside = True
        for _ in range(16):
            body._beat()
            body.clock.sleep(1)
        self.assertEqual((body.over, body.broke), ("thrown out", None))


class ServerGone(Room):
    def test_the_evening_ends_in_one_sentence_and_without_an_error(self):
        """The computer had killed the server; the program ended in KeyError: 'self'."""
        body, _ = self.stage(name="achiever")
        body.game.reachable = lambda: not self.outside
        mind = Wordless(body, 1)
        step, count = mind.step, [0]

        def counted(*args):
            count[0] += 1
            self.outside = count[0] > 5
            return step(*args)
        mind.step = counted
        result = mind.play()
        self.assertEqual((result["why"], body.over), ("server gone", "server gone"))
        self.assertIsNotNone(body.broke, "what he did after that says nothing about the place")
        self.assertLess(result["steps"], 12)

    def test_the_log_says_who_ended_it(self):
        for log, kind, line in (("[12:00:00] [Server thread/INFO]: Hoa joined the game\n", "killed", ""), ("[12:00:00 INFO]: Stopping the server\n", "stopped", ""),
                                ("[12:00:00] [Server thread/ERROR]: Encountered an unexpected exception\njava.lang.IllegalStateException\n[12:00:01 INFO]: Stopping server\n", "crash", "Encountered an unexpected exception")):
            self.assertEqual(player.how_it_ended(log), {"kind": kind, "line": line})

    def test_nobody_listens_any_more(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            port = server.getsockname()[1]
            game = MinecraftGame.__new__(MinecraftGame)
            game.address = f"127.0.0.1:{port}"
            self.assertTrue(game.reachable())
        self.assertFalse(game.reachable())

    def live(self, stumble):
        """player.live() with a pretended game; stumble(body) runs in the middle of the evening."""
        out = self.out / "evening"
        out.mkdir()
        body, _ = self.stage(name="newcomer")
        class Stage:
            name, port, language = "none", 1, "vi"
            project = type("P", (), {"parts": ["dialog", "quests"], "state": lambda s: {"joined": "x"}, "config": {}})()

            def keep_logs(self, folder):
                (folder / "server.log").write_text("[12:00:00 INFO]: Hoa joined the game\n", encoding="utf-8")
                return []

        class Args:
            seed = 1
        body.out, body.start, body.game.close_lines = out, body.perceive, lambda: None
        old = player.Body, player.MinecraftGame, Wordless.play
        player.Body, player.MinecraftGame, Wordless.play = (lambda *a, **k: body), (lambda *a, **k: body.game), (lambda mind: stumble(body))
        try:
            return player.live(Stage(), player.character("newcomer", "vi"), "wordless", 6, out, Args()), out
        finally:
            player.Body, player.MinecraftGame, Wordless.play = old

    def test_whatever_stumbles_over_the_missing_server_becomes_a_reason_on_the_page(self):
        def stumble(body):
            body.act("wait", {"seconds": 1})
            body.game.reachable = lambda: False
            raise KeyError("self")
        told, out = self.live(stumble)
        shutil.copy(self.out / "newcomer" / "timeline.jsonl", out)
        self.assertEqual((told["why"], told["server_end"]["kind"]), ("server gone", "killed"))
        evening = player_report.Evening(out)
        notice = " ".join(player_report.notices([evening], "vi"))
        self.assertIn("thường là do thiếu bộ nhớ", notice)
        self.assertNotIn("bị ngắt ngang", notice)
        self.assertNotIn("Game của", notice)
        self.assertIn("server thử không còn chạy", " ".join(player_report.small_print([evening], [], "vi")))
        self.assertEqual(json.loads((out / "evening.json").read_text(encoding="utf-8"))["why"], "server gone")

    def test_a_mistake_of_the_program_itself_is_not_hidden(self):
        def stumble(body):
            raise ZeroDivisionError("mine")
        with self.assertRaises(ZeroDivisionError):
            self.live(stumble)


if __name__ == "__main__":
    unittest.main()
