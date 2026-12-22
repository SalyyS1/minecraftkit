"""The Docker and cloud templates of the test grid. The client mod MCKit Eyes is tested in test_ai_client."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import cloud_grid_templates  # noqa: E402


class CloudGridTemplates(unittest.TestCase):
    def test_docker_targets_build_the_image_and_refuse_a_client_that_does_not_exist(self) -> None:
        for target in ("oracle_free_arm64", "hetzner_docker_vps"):
            made = cloud_grid_templates.generate_cloud_bot_deploy(target=target, server_host="play.example.net", bot_count=6)
            self.assertIn("dockerfile: docker/Dockerfile.protocol-bot", made["content"])
            self.assertIn("mem_limit:", made["content"])
            self.assertNotIn("ghcr.io", made["content"])
        with self.assertRaisesRegex(ValueError, "no Minecraft client"):
            cloud_grid_templates.generate_cloud_bot_deploy(server_host="play.example.net", include_visual_xvfb=True)


if __name__ == "__main__":
    unittest.main()
