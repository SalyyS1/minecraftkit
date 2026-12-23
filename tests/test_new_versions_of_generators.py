"""What the small generators and auditors make of Minecraft 26: Java 25, light players, the settings files of Paper 26.4."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import anticheat_auditor  # noqa: E402
import cloud_grid_templates  # noqa: E402
import docker_stack_generator  # noqa: E402
import paper_config_auditor  # noqa: E402
import spigot_bukkit_auditor as moved  # noqa: E402
import systemd_generator  # noqa: E402

NAMES = json.loads((ROOT / "tests" / "fixtures" / "paper_settings_26_4.json").read_text(encoding="utf-8"))


class Containers(unittest.TestCase):
    def test_java_fits_the_minecraft(self):
        for version, java in (("1.21.11", 21), ("26.1", 25), ("26.3", 25), ("26.4.1", 25)):
            made = docker_stack_generator.generate_full_docker_stack(mc_version=version, include_velocity=True)
            self.assertIn(f"itzg/minecraft-server:java{java}\n", made["yaml"], version)
            self.assertIn(f"itzg/mc-proxy:java{java}\n", made["yaml"], version)

    def test_light_players_where_the_bots_cannot_join(self):
        old, new = (docker_stack_generator.generate_full_docker_stack(mc_version=v)["yaml"] for v in ("26.1", "26.3"))
        self.assertIn("mckit-protocol-bots:", old)
        self.assertNotIn("mckit-protocol-bots", new)
        self.assertIn('"/kit/scripts/test_player.py", "stay", "Bot", "--server", "mc-server:25565"', new)
        words = json.loads("[" + new.split("command: [", 1)[1].split("]", 1)[0] + "]")
        done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "test_player.py"), words[3], "--help"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        for option in ("--server", "--count", "--for"):
            self.assertIn(option, done.stdout)
        with self.assertRaisesRegex(ValueError, "test_player.py"):
            cloud_grid_templates.generate_cloud_bot_deploy(server_host="play.example.com", mc_version="26.3")


class Service(unittest.TestCase):
    def test_options_that_this_java_knows(self):
        new = systemd_generator.generate_systemd_unit()
        self.assertEqual(new["java"], 25)
        self.assertNotIn("ZGenerational", new["unit_content"])
        self.assertIn("Minecraft 26.3 needs Java 25", new["unit_content"])
        old = systemd_generator.generate_systemd_unit(jar_name="paper-1.21.11-133.jar")
        self.assertEqual(old["java"], 21)
        self.assertIn("-XX:+ZGenerational", old["unit_content"])
        self.assertIn("UseCompactObjectHeaders", systemd_generator.generate_systemd_unit(mc_version="26.4.1", gc_engine="g1gc")["unit_content"])
        with self.assertRaises(ValueError):
            systemd_generator.generate_systemd_unit(mc_version="new; rm")


class Settings(unittest.TestCase):
    def test_every_new_place_exists_in_paper_26_4(self):
        for (file, name), (to, place) in moved.MOVED.items():
            self.assertIn(place, NAMES[to], f"{file} {name}")
        for old in ("entity-activation-range/tick-inactive-villagers", "hunger/regen-exhaustion", "growth/netherwart-modifier", "growth/cactus-modifier"):
            to, place = moved.moved("spigot.yml", "world-settings/default/" + old, "26.4.1")
            self.assertIn(place, NAMES[to], old)

    def test_older_versions_keep_their_places(self):
        self.assertEqual(moved.moved("spigot.yml", "settings/bungeecord", "26.3"), ("spigot.yml", "settings/bungeecord"))
        self.assertEqual(moved.moved("spigot.yml", "settings/bungeecord", "26.4"), ("config/paper-global.yml", "proxies/bungee-cord/enabled"))
        self.assertEqual(moved.moved("server.properties", "view-distance", "26.4.1"), ("server.properties", "view-distance"))

    NEW = """_version: 33
entities:
  activation-range:
    animals: 32
    # a remark
    monsters: 32
  behavior:
    merge-radius:
      experience: -1.0
      item: 0.5
  spawning:
    mob-spawn-range: 8
    spawn-limits:
      ambient: 15
      monster: 70
tick-rates:
  hopper-check: 1
"""

    def test_faults_are_found_under_the_new_names(self):
        found = paper_config_auditor.audit_paper_server_config(self.NEW)
        self.assertEqual({f["rule_id"] for f in found["findings"]}, {"CFG-003", "SPG-002", "SPG-003", "SPG-004"})
        said = json.dumps(found)
        self.assertNotIn("bukkit.yml", said)
        self.assertNotIn("spigot.yml", said)
        self.assertIn("paper-world-defaults.yml -> entities.spawning.spawn-limits.monster: 45", found["recommended_patches"])
        good = self.NEW.replace("monster: 70", "monster: 45").replace("monsters: 32", "monsters: 24").replace("item: 0.5", "item: 3.5").replace("range: 8", "range: 5").replace("check: 1", "check: 3")
        self.assertEqual(paper_config_auditor.audit_paper_server_config(good)["findings"], [])

    def test_open_door_of_a_bungee_server(self):
        text = "_version: 32\nproxies:\n  bungee-cord:\n    # Whether\n    enabled: true\n    online-mode: true\n"
        found = moved.audit_bukkit_spigot_yml(text)["findings"]
        self.assertEqual([f["rule_id"] for f in found], ["SPG-005"])
        self.assertIn("proxies.bungee-cord.enabled: false", found[0]["remediation"])
        self.assertEqual(moved.audit_bukkit_spigot_yml(text.replace("enabled: true", "enabled: false"))["findings"], [])


class AntiCheat(unittest.TestCase):
    def test_the_normal_grim_needs_nothing_beside_it(self):
        found = anticheat_auditor.audit_anticheat_compat(["GrimAC", "LuckPerms"], bot_bypass_configured=True)
        self.assertTrue(found["ok"])
        self.assertIn("carries it inside", found["findings"][0]["title"])


if __name__ == "__main__":
    unittest.main()
