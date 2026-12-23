"""Starter maps of eleven settings, built and walked."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from project_case import WalkTheMap  # noqa: E402,I001  first: it skips the file where numpy or Pillow is missing


class Places(WalkTheMap):
    def test_places_really_change_the_map(self) -> None:
        self.walk_the_map(("cyberpunk harbour", "harbour", "water", 0), ("winter mountain", "landmark", "snow_block", 95), ("arcane cave", "spawn", "shroomlight", 0), ("atlantis", "spawn", "water", 100))

    def test_maps_of_sweets_toadstools_lanterns_and_boats(self) -> None:
        self.walk_the_map(("candy", "landmark", "pink_wool", 80), ("fairytale", "landmark", "red_mushroom_block", 75), ("hội an", "landmark", "bricks", 0), ("chợ nổi", "harbour", "dark_oak_planks", 0))

    def test_maps_of_the_west_the_north_and_the_holidays(self) -> None:
        self.walk_the_map(("wild west", "landmark", "green_terracotta", 75), ("viking", "harbour", "water", 0), ("noel", "landmark", "spruce_leaves", 90))


if __name__ == "__main__":
    unittest.main()
