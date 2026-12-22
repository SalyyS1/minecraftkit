"""What the four spawns share: the floating island with levelled places and roads, the plaza, and the map-wide finishing."""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import map_details as d  # noqa: E402
from map_builder import DIRS, OPP, Map, banner_data, book_data, curve, fbm, mix, rand, shelf_data, sign_text, smooth, value_noise  # noqa: E402,F401

SIZE, HEIGHT, GROUND = 144, 112, 52          # every island: 144 x 112 x 144 blocks, plaza floor at y 52
SPAWN = (0, GROUND + 1, 38)                  # players arrive in the south and look north


def island(m, layers, rock, radius=60, wobble=9, hills=(), pads=(), roads=(), canals=(), flat=22, rough=3.4, spikes=7, depth=44, shape=None):
    """Raise the island. hills = [(x, z, radius, height)], pads = [(x, z, rx, rz, y)] level places, roads = [(points, width)],
    canals = [(points, width, y)] level strips. layers = [(block, depth), ...] over `rock`. Returns (inside, edge, top)."""
    r = np.hypot(m.gx, m.gz)
    edge = radius + fbm(m.gx, m.gz, 30, 3, seed=m.seed) * wobble - r
    top = GROUND + fbm(m.gx, m.gz, 30, 3, seed=m.seed + 3) * rough * smooth(flat, flat + 14, r)
    for x, z, rad, height in hills:
        dist = np.hypot(m.gx - x, m.gz - z) + fbm(m.gx, m.gz, 9, 3, seed=m.seed + round(x) + 50) * rad * .24
        top = top + height * smooth(rad, rad * .16, dist)
    top = np.where(edge < 7, top - (7 - np.clip(edge, 0, 7)) ** 1.5 * .2, top)
    if shape:
        edge, top = shape(edge, top)
    for pts, width in roads:
        top = d.grade_road(m, top, pts, width)
    for pts, width, y in canals:
        top = d.grade_road(m, top, pts, width, height=y)
    for x, z, rx, rz, y in pads:
        top = d.level_pad(m, top, x, z, rx, rz, y)
    top = d.level_pad(m, top, 0, 38, 5, 5, GROUND, blend=5)
    top = np.where(r < flat - 1, GROUND, top)
    under = d.hanging_rock(m, edge, GROUND - 5, spikes=spikes, depth=depth, seed=1)
    m.terrain(top, [*layers, (rock, 99)], where=edge > 0, under=under)
    return edge > 0, edge, top


def plaza(m, radius, rings, y=GROUND):
    """Round plaza. rings = [(outer radius, block), ...] from the outside in."""
    m.disc(0, y + 1, 0, radius + 1, "air", height=9)
    m.disc(0, y - 3, 0, radius, "stone", height=3)
    for r, block in rings:
        m.disc(0, y, 0, r, block)


def around(count, radius, start=0.0):
    """Evenly spaced points on a circle: x, z and the direction that looks at the centre."""
    for k in range(count):
        a = start + k * 2 * math.pi / count
        x, z = math.sin(a) * radius, math.cos(a) * radius
        look = ("north" if z > 0 else "south") if abs(z) >= abs(x) else ("west" if x > 0 else "east")
        yield round(x), round(z), look


def rim_point(edge_mask, m, angle, back=2):
    """Point on the island's rim in a direction (radians, 0 = east, pi/2 = south), moved `back` blocks inwards."""
    for r in np.arange(71, 20, -.5):
        x, z = round(math.cos(angle) * r), round(math.sin(angle) * r)
        if m.inside(x, 0, z) and edge_mask[z - m.z0, x - m.x0]:
            return round(math.cos(angle) * (r - back)), round(math.sin(angle) * (r - back))


def rim_east(inside, m, z):
    """x of the last column of the island in row z, seen from the east."""
    return int(np.nonzero(inside[z - m.z0])[0].max()) + m.x0


def road_distance(m, roads):
    """Distance of every column to the nearest road centre."""
    best = np.full((m.d, m.w), 1e9)
    for pts, _ in roads:
        for x, _y, z in curve([(p[0], 0, p[-1]) for p in pts], 1.5):
            np.minimum(best, np.hypot(m.gx - x, m.gz - z), out=best)
    return best


def finish(m):
    """Last pass: hidden leaves out, neighbours joined, arrival point measured."""
    x, y, z = SPAWN                                                           # the arrival tile is a promise to portals and bots
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            m.box(x + dx, y, z + dz, x + dx, y + 3, z + dz, "air")
            if m.get(x + dx, y - 1, z + dz) == "air":
                m.set(x + dx, y - 1, z + dz, m.get(x + dx, y - 2, z + dz))
    d.seal_water(m)
    d.firm_ground(m)
    d.thin_leaves(m)
    m.melt()                                                   # snow and ice beside lamps would melt in the game
    d.sweep(m, SPAWN)
    m.marks["spawn"] = (SPAWN[0], m.ground(SPAWN[0], SPAWN[2], GROUND + 3), SPAWN[2])
    return m.finish()
