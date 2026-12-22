"""No tool may report a result it did not measure, and generated files must run commands that exist."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import bot_ci_workflow_gen  # noqa: E402
import bot_engine  # noqa: E402
import bot_load_test_report  # noqa: E402
import bot_pool_env  # noqa: E402
import bot_session_hub  # noqa: E402
import ci_workflow_generator  # noqa: E402
import cloud_grid_templates  # noqa: E402
import discord_webhook_builder  # noqa: E402
import docker_stack_generator  # noqa: E402
import e2e_qa_orchestrator  # noqa: E402
import fabric_capture_bridge  # noqa: E402
import gif_recorder  # noqa: E402
import live_bot  # noqa: E402
import qa_executive_scorecard  # noqa: E402
import qa_report_html  # noqa: E402
import release_notes_generator  # noqa: E402

NODE = shutil.which("node")
HAS_BOT_FOLDER = (ROOT / "bot" / "worker.mjs").is_file()
REACHABLE = {"reachable": True, "version": {"name": "Paper 1.21.11"}, "players": {"online": 0, "max": 20}}

# A stand-in for mineflayer: it joins at once, echoes chat, opens a window on /shop and sends the time
# at 15 ticks per second, so that a real measurement can be told from a hopeful default.
FAKE_MINEFLAYER = r"""
const { EventEmitter } = require("node:events");
exports.testedVersions = ["1.21.4", "1.21.11"];
exports.createBot = (options) => {
  const bot = new EventEmitter();
  bot._client = new EventEmitter();
  bot._client.write = () => {};
  bot.username = options.username;
  bot.version = options.version || "1.21.11";
  bot.time = { age: 0 };
  bot.health = 17; bot.food = 9;
  bot.scoreboard = { sidebar: { name: "petals", title: "Petals" } }; bot.entities = {};
  bot.inventory = { items: () => [] };
  bot.quit = () => bot.emit("end", "quit");
  bot.clearControlStates = bot.setControlState = () => {};
  bot.closeWindow = () => { bot.currentWindow = null; };
  bot.clickWindow = async () => { bot.emit("kicked", { text: "clicked too much" }); };
  bot.chat = (line) => {
    if (line === "/shop") bot.currentWindow = { title: { type: "string", value: "Petal Shop" }, type: "chest", inventoryStart: 9, slots: [{ name: "paper", displayName: "Petal", count: 2 }] };
    else if (line === "/login hunter22") bot.emit("messagestr", "You are now successfully logged in");
    else bot.emit("messagestr", `<${bot.username}> ${line}`);
  };
  setTimeout(() => {
    bot.entity = { id: 1, position: { x: 1, y: 64, z: 2, clone() { return { ...this }; }, distanceTo: () => 0 } };
    bot.emit("messagestr", "Please login with /login <password>");
    bot._client.emit("scoreboard_score", { itemName: "Mira", scoreName: "petals", value: 3 });
    bot._client.emit("scoreboard_score", { itemName: "Koa", scoreName: "petals", value: 9 });
    bot._client.emit("scoreboard_score", { itemName: "Gone", scoreName: "petals", value: 1 });
    bot._client.emit("reset_score", { entity_name: "Gone", objective_name: "petals" });
    bot._client.emit("action_bar", { text: { type: "string", value: "Mana 20" } });
    bot.emit("spawn");
    const began = Date.now();
    setInterval(() => { bot.time.age = (Date.now() - began) * 15 / 1000; bot.emit("time"); }, 200);
  }, 20);
  return bot;
};
"""


@unittest.skipUnless(NODE and HAS_BOT_FOLDER, "needs Node.js and the bot folder")
class LiveSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(prefix="mckit-fake-bot-")
        self.addCleanup(folder.cleanup)
        bot = Path(folder.name)
        shutil.copy(ROOT / "bot" / "worker.mjs", bot)
        (bot / "package.json").write_text('{"type": "module"}', encoding="utf-8")
        package = bot / "node_modules" / "mineflayer"
        package.mkdir(parents=True)
        (package / "package.json").write_text('{"name": "mineflayer", "main": "index.js", "type": "commonjs"}', encoding="utf-8")
        (package / "index.js").write_text(FAKE_MINEFLAYER, encoding="utf-8")
        for patch in (mock.patch.dict(os.environ, {"MCKIT_BOT_DIR": str(bot)}),
                      mock.patch.object(bot_engine, "ping_minecraft_server", return_value=REACHABLE)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_steps_report_what_the_server_sent(self) -> None:
        result = bot_engine.run_bot_stages(password="hunter22", stages=[
            {"action": "join"}, {"action": "auth"}, {"action": "command", "command": "/shop"},
            {"action": "assert_gui", "pattern": "petal", "min_populated_slots": 1},
            {"action": "assert_gui", "pattern": "weapons"},
            {"action": "assert_tps", "min_tps": 18},
            {"action": "assert_scoreboard", "pattern": "Rowan"}, {"action": "dance"},
        ])
        self.assertEqual([step["status"] for step in result["state"]["stages"]],
                         ["PASS", "PASS", "PASS", "PASS", "FAIL", "FAIL", "FAIL", "FAIL"])
        self.assertEqual(result["verdict"], "FAIL")
        self.assertAlmostEqual(result["state"]["tps"], 15, delta=1.5)
        self.assertEqual((result["state"]["health"], result["state"]["food"]), (17, 9))
        self.assertGreater(result["state"]["ram_mb"], 20)
        self.assertEqual(result["state"]["scoreboard"], {"title": "Petals", "lines": ["Koa 9", "Mira 3"]})
        self.assertEqual(result["state"]["actionbar"], "Mana 20")
        self.assertNotIn("hunter22", json.dumps(result))

    def test_session_is_one_process_that_ends_with_the_session(self) -> None:
        hub = bot_session_hub.BotSessionHub(max_sessions=1, kit_root=ROOT)
        self.addCleanup(hub.close_all)
        started = hub.start_session(password="hunter22", username="Mira")
        sid = started["session_id"]
        process = hub._sessions[sid]["bot"]._process
        self.assertFalse(started["simulated"])
        self.assertTrue(started["login"]["passed"])
        with self.assertRaisesRegex(RuntimeError, "limit"):
            hub.start_session()
        with self.assertRaisesRegex(ValueError, "simulate=true"):
            hub.execute_action(session_id=sid, action="chat", message="hi", mock_reply="hello")
        said = hub.execute_action(session_id=sid, action="chat", message="hello all")
        self.assertIn("<Mira> hello all", said["state"]["chat"])
        self.assertIsNone(process.poll())
        self.assertTrue(hub.stop_session(sid)["stopped"])
        self.assertEqual(process.returncode, 0)

    def test_kicked_bot_is_a_failure_and_later_steps_do_not_pass(self) -> None:
        result = bot_engine.run_bot_stages(stages=[
            {"action": "command", "command": "/shop"}, {"action": "click_slot", "slot": 0}, {"action": "chat", "message": "still here?"}])
        self.assertEqual([step["status"] for step in result["state"]["stages"]], ["PASS", "FAIL", "FAIL"])
        self.assertIn("clicked too much", result["state"]["stages"][1]["detail"])

    def test_unknown_version_is_explained(self) -> None:
        result = bot_engine.run_bot_stages(version="26.3")
        self.assertIn("does not know Minecraft 26.3", result["error"])
        self.assertFalse(result["ok"])

    def test_child_leaves_when_nobody_talks_to_it(self) -> None:
        with live_bot.LiveBot(kit_root=ROOT, host="127.0.0.1", port=1, username="Koa", idle_seconds=0.5) as bot:
            deadline = time.monotonic() + 30
            while bot.alive and time.monotonic() < deadline:
                time.sleep(0.1)
            self.assertFalse(bot.alive)

    def test_lifecycle_json_markdown_and_page_agree(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "report.html"
            result = e2e_qa_orchestrator.run_full_qa_lifecycle(
                server_host="127.0.0.1", html_output_path=str(page), kit_root=ROOT, stages=[{"name": "Join", "action": "join"}])
            text = page.read_text(encoding="utf-8")
        self.assertEqual(result["verdict"], "FAIL")  # the fake server ticks at 15 TPS
        self.assertAlmostEqual(result["measured"]["tps"], 15, delta=1.5)
        self.assertIn("FAIL (2/3)", text)
        self.assertIn("`FAIL` (2/3)", result["markdown_proof"])
        self.assertIn(f"<strong>{result['measured']['tps']:.1f}</strong>", text)


class NothingInventedTests(unittest.TestCase):
    def test_missing_programs_and_servers_are_not_run(self) -> None:
        with mock.patch("live_bot.shutil.which", return_value=None):
            result = bot_engine.run_bot_stages()
            with self.assertRaisesRegex(live_bot.LiveBotError, "Node.js"):
                bot_session_hub.BotSessionHub().start_session()
        self.assertEqual(result["verdict"], "NOT_RUN")
        self.assertEqual({step["status"] for step in result["stages"]}, {"NOT_RUN"})
        self.assertNotIn("state", result)
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"MCKIT_BOT_DIR": folder}):
            with self.assertRaisesRegex(live_bot.LiveBotError, "npm install|Node.js"):
                live_bot.check_requirements(ROOT)

    def test_simulation_must_be_asked_for_and_is_marked_everywhere(self) -> None:
        hub = bot_session_hub.BotSessionHub()
        with self.assertRaisesRegex(ValueError, "simulate=true"):
            hub.start_session(initial_state={"chat": ["hi"]})
        with self.assertRaisesRegex(ValueError, "simulate"):
            bot_engine.run_bot_stages(initial_state={"chat": ["hi"]})
        titles: list[str] = []
        draw = bot_session_hub.visual_capture.render_bot_snapshot_png
        with mock.patch("visual_capture.render_bot_snapshot_png", side_effect=lambda state, **k: (titles.append(k["title"]), draw(state, **k))[1]):
            started = hub.start_session(simulate=True)
            action = hub.execute_action(session_id=started["session_id"], action="command", message="/shop")
            stages = bot_engine.run_bot_stages(mode="simulate", stages=[{"action": "join"}, {"action": "assert_tps"}, {"action": "capture"}])
        self.assertTrue(all("SIMULATED" in title for title in titles) and len(titles) == 3, titles)
        self.assertIn("SIMULATED", action["detail"])
        for result in (started, action, stages, hub.stop_session(started["session_id"])):
            self.assertTrue(result["simulated"])
            self.assertIn("SIMULATED", result["simulation_note"])
        self.assertIsNone(started["state"]["tps"])
        self.assertEqual(stages["verdict"], "SIMULATED")
        self.assertEqual([step["status"] for step in stages["state"]["stages"]], ["SIMULATED", "NOT_RUN", "SIMULATED"])

    def test_report_page_shows_only_supplied_values(self) -> None:
        empty = qa_report_html.generate_qa_html_report()
        self.assertEqual((empty["verdict"], empty["ok"], empty["snapshot_count"]), ("NOT_RUN", False, 0))
        self.assertEqual(empty["html"].count("not measured"), 3)
        self.assertNotRegex(empty["html"], r"\d TPS|AuthMe|Shop")
        mixed = qa_report_html.generate_qa_html_report(stages=[{"name": "a", "status": "pass"}, {"name": "b"}])
        self.assertEqual((mixed["verdict"], mixed["not_run_stages"]), ("INCOMPLETE", 1))

    def test_other_reports_refuse_to_guess(self) -> None:
        with self.assertRaisesRegex(ValueError, "join_latencies_ms"):
            bot_load_test_report.generate_bot_load_test_report()
        self.assertIsNone(bot_load_test_report.generate_bot_load_test_report(join_latencies_ms=[40])["tps"]["min"])
        with self.assertRaisesRegex(ValueError, "stages"):
            gif_recorder.record_stage_storyboard()
        with self.assertRaisesRegex(ValueError, "no grade"):
            qa_executive_scorecard.generate_executive_scorecard(checks=[{"name": "Datapack"}])
        self.assertEqual(discord_webhook_builder.build_discord_qa_webhook()["verdict"], "NOT_RUN")
        with self.assertRaisesRegex(ValueError, "only 1 of 2"):
            discord_webhook_builder.build_discord_qa_webhook(verdict="PASS", passed_stages=1, total_stages=2)
        notes = release_notes_generator.generate_plugin_release_notes(plugin_name="Demo", version="1.0.0")["markdown"]
        self.assertNotRegex(notes, r"Folia|Grade|Verified|\d+/\d+|Fixed")

    def test_jar_without_a_descriptor_fails_and_server_run_needs_consent(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            jar = Path(folder) / "empty.jar"
            jar.write_bytes(b"PK\x05\x06" + b"\0" * 18)
            result = e2e_qa_orchestrator.run_full_qa_lifecycle(plugin_jar=str(jar))
        self.assertEqual([row["status"] for row in result["checks"]], ["FAIL", "NOT_RUN"])
        self.assertIn("accept_eula", result["missing"][0])


@unittest.skipUnless(HAS_BOT_FOLDER, "generated files are checked against the repository")
class GeneratedFileTests(unittest.TestCase):
    def _files(self) -> dict[str, str]:
        made = {f"cloud {target}": cloud_grid_templates.generate_cloud_bot_deploy(
            target=target, server_host="mc.example.net", bot_count=3, image="registry.example.net/bots")["content"]
            for target in cloud_grid_templates.SUPPORTED_TARGETS}
        made["stack"] = docker_stack_generator.generate_full_docker_stack(include_velocity=True)["yaml"]
        made["grid"] = bot_engine.generate_docker_testgrid_compose(protocol_bots=3)
        for name, module in (("ci", ci_workflow_generator.generate_ci_qa_workflow), ("ci scenario", bot_ci_workflow_gen.generate_bot_ci_workflow)):
            result = module(accept_eula=True)
            made[name] = result["files"][result["filename"]]
        return made

    def test_bot_settings_are_names_that_the_runner_reads(self) -> None:
        runner = (ROOT / "bot" / "pool-runner.mjs").read_text(encoding="utf-8")
        read = set(re.findall(r"process\.env\.([A-Z_]+)", runner))
        for name, text in self._files().items():
            used = set(re.findall(r"\b((?:MC|BOT|MCKIT)_[A-Z_]+)\b", text))
            with self.subTest(file=name):
                self.assertLessEqual(used, read)
                if not name.startswith("ci"):
                    self.assertLessEqual({"MC_HOST", "MC_PORT", "MC_VERSION", "BOT_POOL_SIZE", "BOT_MAX_RAM_MB"}, used)
        self.assertIn('MC_HOST: "mc-server"', self._files()["stack"])

    def test_files_named_in_the_output_exist_in_this_repository(self) -> None:
        for name, text in self._files().items():
            paths = set(re.findall(r"minecraftkit/((?:bot|docker|scripts|showcase)/[\w./-]+\.\w+)", text))
            paths |= set(re.findall(r"dockerfile(?:: | = \")([\w./-]+)", text))
            with self.subTest(file=name):
                self.assertTrue(paths)
                for path in paths:
                    self.assertTrue((ROOT / path).is_file(), path)

    def test_no_step_only_prints(self) -> None:
        for name, text in self._files().items():
            for line in re.findall(r"^\s*(?:- )?(?:run: )?(echo .*)$", text, re.MULTILINE):
                self.assertIn("GITHUB_ENV", line, name)

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "needs pyyaml")
    def test_yaml_is_valid(self) -> None:
        import yaml

        for name, text in self._files().items():
            if not re.search("fly_io|systemd|oracle", name):
                with self.subTest(file=name):
                    self.assertIsInstance(yaml.safe_load(text), dict)

    def test_workflow_matches_the_test_runner(self) -> None:
        runner = (ROOT / ci_workflow_generator.QA_SCRIPT).read_text(encoding="utf-8")
        self.assertIn(f'MC = "{bot_pool_env.RUNNER_MC_VERSION}"', runner)
        workflow = self._files()["ci"]
        call = next(line for line in workflow.splitlines() if ci_workflow_generator.QA_SCRIPT in line)
        for flag in re.findall(r"--[a-z-]+", call):
            self.assertIn(f'"{flag}"', runner)
        if NODE:
            with tempfile.TemporaryDirectory() as folder:
                scenario = Path(folder) / "scenario.json"
                scenario.write_text(json.dumps(ci_workflow_generator.build_scenario(4)), encoding="utf-8")
                check = subprocess.run([NODE, str(ROOT / "bot" / "scenario-runner.mjs"), str(scenario), "--check"],
                                       capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(check.returncode, 0, check.stderr)

    def test_unsupported_requests_are_refused(self) -> None:
        for arguments, message in (({}, "EULA"), ({"accept_eula": True, "mc_version": "1.21.4"}, "1.21.11 only"),
                                   ({"accept_eula": True, "platforms": ["folia"]}, "Paper only"),
                                   ({"accept_eula": True, "bot_preset": "rpg_shop_gui"}, "presets")):
            with self.subTest(arguments), self.assertRaisesRegex(ValueError, message):
                ci_workflow_generator.generate_ci_qa_workflow(**arguments)
        with self.assertRaisesRegex(ValueError, "publishes none"):
            cloud_grid_templates.generate_cloud_bot_deploy(target="kubernetes_job", server_host="mc.example.net")
        with self.assertRaisesRegex(ValueError, "server_host"):
            cloud_grid_templates.generate_cloud_bot_deploy(server_host="x\n  evil: 1")


@unittest.skipUnless(shutil.which("Xvfb") and shutil.which("ffmpeg") and shutil.which("setsid"), "needs Xvfb and ffmpeg")
class CaptureScriptTests(unittest.TestCase):
    def _run(self, client: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        made = fabric_capture_bridge.build_fabric_capture_recipe(
            client_command=client, resolution="320x240", record_mp4=False,
            captures=[{"action": "wait", "seconds": 6}, {"action": "screenshot", "output": "a.png"}])
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "capture.sh"
            script.write_text(made["runner_script"], encoding="utf-8")
            done = subprocess.run(["bash", str(script), str(Path(folder) / "out")], capture_output=True, text=True, timeout=150, check=False)
            return done, [path.name for path in (Path(folder) / "out").glob("*.png")]

    @unittest.skipUnless(shutil.which("ffplay"), "needs ffplay as a stand-in client")
    def test_drawing_client_is_captured(self) -> None:
        # The client starts late, as on a slow machine: the first picture would be black.
        done, pictures = self._run("sleep 9; exec ffplay -loglevel error -fs -f lavfi testsrc=size=320x240")
        self.assertEqual((done.returncode, pictures), (0, ["a.png"]), done.stderr)

    def test_dead_or_blank_client_fails(self) -> None:
        self.assertIn("client has stopped", self._run("true")[0].stderr)
        blank = self._run("sleep 90")[0]
        self.assertEqual(blank.returncode, 1)
        self.assertIn("black", blank.stderr)


if __name__ == "__main__":
    unittest.main()
