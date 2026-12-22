"""Four small season gardens, generated as structure templates (.nbt).

Everything is computed from noise and a fixed seed, so the build is repeatable.
Coordinates: x and z run 0..95, y 0 is the lowest layer (world y 54). Water ends at layer 8.
"""
import gzip
import math
import random
import struct

SIZE, HEIGHT, GROUND = 96, 40, 9          # GROUND: layer of the grass that meets the flat world


# --- minimal NBT writer (only the tag types a structure file needs) ---
def _name(text):
    raw = text.encode()
    return struct.pack(">H", len(raw)) + raw


def _payload(value):
    if isinstance(value, int):
        return 3, struct.pack(">i", value)
    if isinstance(value, str):
        return 8, _name(value)
    if isinstance(value, dict):
        body = b"".join(bytes([t]) + _name(k) + p for k, v in value.items() for t, p in [_payload(v)])
        return 10, body + b"\0"
    if isinstance(value, list):
        parts = [_payload(v) for v in value]
        return 9, bytes([parts[0][0] if parts else 0]) + struct.pack(">i", len(parts)) + b"".join(p for _, p in parts)
    raise TypeError(type(value))


def write_structure(path, blocks, size, data_version):
    palette, index, out = [], {}, []
    for (x, y, z), state in sorted(blocks.items(), key=lambda b: (b[0][1], b[0][2], b[0][0])):
        if state not in index:
            index[state] = len(palette)
            name, _, props = state.partition("[")
            entry = {"Name": "minecraft:" + name}
            if props:
                entry["Properties"] = dict(p.split("=") for p in props[:-1].split(","))
            palette.append(entry)
        out.append({"pos": [x, y, z], "state": index[state]})
    root = {"DataVersion": data_version, "size": list(size), "palette": palette, "blocks": out, "entities": []}
    path.write_bytes(gzip.compress(b"\x0a" + _name("") + _payload(root)[1], 9, mtime=0))


# --- noise ---
def _hash(x, z, seed):
    n = (x * 374761393 + z * 668265263 + seed * 974711) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


def noise(x, z, scale, seed):
    x, z = x / scale, z / scale
    i, j = math.floor(x), math.floor(z)
    u, v = x - i, z - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    top = _hash(i, j, seed) * (1 - u) + _hash(i + 1, j, seed) * u
    low = _hash(i, j + 1, seed) * (1 - u) + _hash(i + 1, j + 1, seed) * u
    return top * (1 - v) + low * v


def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Garden:
    def __init__(self, season, seed):
        self.season, self.seed, self.rng = season, seed, random.Random(seed)
        self.b, self.top, self.wet = {}, {}, set()

    def put(self, x, y, z, state, soft=False):
        x, y, z = round(x), round(y), round(z)
        if 0 <= x < SIZE and 0 <= y < HEIGHT and 0 <= z < SIZE and not (soft and (x, y, z) in self.b):
            self.b[x, y, z] = state

    # A pond in the middle, a shallow shore, hills on the north side.
    def height(self, x, z):
        cx, cz = x - 48, z - 46
        edge = smooth(0, 12, min(x, z, 95 - x, 95 - z))
        bend = 5 * (noise(x, z, 13, self.seed) - .5) * 2
        pond = math.hypot(cx / 1.4, cz) - 15 + bend
        ridge = smooth(24, 50, math.hypot(cx * .75, cz - 6)) * smooth(14, -34, cz)
        h = GROUND + edge * (ridge * (3 + 8 * noise(x, z, 21, self.seed + 1)) + 1.4 * noise(x, z, 9, self.seed + 2) * smooth(2, 9, pond))
        if pond < 1.5:
            h = min(h, GROUND - .2 + pond * .45)
        return max(3, round(h)), pond

    def terrain(self):
        s = self.season
        for x in range(SIZE):
            for z in range(SIZE):
                h, pond = self.height(x, z)
                beach = pond < (6.5 if s == "summer" else 2.2) and h <= GROUND
                wet = h < GROUND
                for y in range(h):
                    self.put(x, y, z, "stone" if y < h - 3 else "dirt")
                if wet or beach:
                    cap = "sand" if s in ("summer", "spring") else "gravel" if noise(x, z, 5, 5) > .5 else "coarse_dirt" if s == "autumn" else "sand"
                else:
                    cap = "grass_block[snowy=true]" if s == "winter" else "grass_block[snowy=false]"
                    if s == "autumn" and noise(x, z, 6, 91) > .74:
                        cap = "podzol[snowy=false]"
                self.put(x, h, z, cap)
                if wet:
                    self.wet.add((x, z))
                    self.put(x, GROUND, z, "air")            # removes the flat world's grass above the water
                    for y in range(h + 1, GROUND):
                        self.put(x, y, z, "water[level=0]")
                    if s == "winter" and pond > -5.5 + 5 * noise(x, z, 7, 55):
                        self.put(x, GROUND - 1, z, "ice")
                self.top[x, z] = max(h, GROUND - 1)

    def free(self, x, z):
        return (x, z) in self.top and (x, z) not in self.wet and self.b.get((x, self.top[x, z] + 1, z)) is None \
            and self.b[x, self.top[x, z], z].startswith(("grass", "podzol"))

    # --- trees ---
    def leaf_blob(self, x, y, z, rx, ry, leaf, holes=.12):
        for dx in range(-math.ceil(rx), math.ceil(rx) + 1):
            for dz in range(-math.ceil(rx), math.ceil(rx) + 1):
                for dy in range(-math.ceil(ry), math.ceil(ry) + 1):
                    d = (dx * dx + dz * dz) / rx ** 2 + dy * dy / ry ** 2
                    if d < 1 and not (d > .72 and self.rng.random() < holes * 3):
                        self.put(x + dx, y + dy, z + dz, f"{leaf}[distance=1,persistent=true,waterlogged=false]", True)

    def round_tree(self, x, z, wood, tall, r):
        y = self.top[x, z]
        for i in range(1, tall + 1):
            self.put(x, y + i, z, f"{wood}_log[axis=y]")
        self.leaf_blob(x, y + tall, z, r, r * .78, f"{wood}_leaves")
        for _ in range(3):
            a = self.rng.random() * math.tau
            self.leaf_blob(x + math.cos(a) * r * .6, y + tall - 1 + self.rng.random() * 2, z + math.sin(a) * r * .6, r * .66, r * .5, f"{wood}_leaves")

    def cherry(self, x, z, tall):
        y = self.top[x, z]
        for i in range(1, tall + 1):
            self.put(x, y + i, z, "cherry_log[axis=y]")
        for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if self.rng.random() < .3:
                continue
            reach = self.rng.randint(2, 4)
            for i in range(1, reach + 1):
                self.put(x + sx * i, y + tall - 2 + i // 2, z + sz * i, f"cherry_log[axis={'x' if sx else 'z'}]")
            self.leaf_blob(x + sx * reach, y + tall + reach // 2, z + sz * reach, 3.6, 2.1, "cherry_leaves")
            for _ in range(4):
                lx, lz = x + sx * reach + self.rng.randint(-2, 2), z + sz * reach + self.rng.randint(-2, 2)
                for dy in range(0, self.rng.randint(2, 4)):
                    self.put(lx, y + tall - 1 + reach // 2 - dy, lz, "cherry_leaves[distance=1,persistent=true,waterlogged=false]", True)
        self.leaf_blob(x, y + tall + 2, z, 4.2, 2.4, "cherry_leaves")

    def spruce(self, x, z, tall):
        y = self.top[x, z]
        for i in range(1, tall + 1):
            self.put(x, y + i, z, "spruce_log[axis=y]")
        for i in range(2, tall + 3):
            r = (tall + 2 - i) / tall * 3.3 * (1 if i % 2 else .62) + .4
            for dx in range(-4, 5):
                for dz in range(-4, 5):
                    if dx * dx + dz * dz <= r * r:
                        self.put(x + dx, y + i, z + dz, "spruce_leaves[distance=1,persistent=true,waterlogged=false]", True)
                        if self.season == "winter" and self.rng.random() < .8:
                            self.put(x + dx, y + i + 1, z + dz, "snow[layers=1]", True)

    def palm(self, x, z, tall, lean):
        y, px, pz = self.top[x, z], x, z
        for i in range(1, tall + 1):
            nx, nz = round(x + lean[0] * (i / tall) ** 2 * 1.7), round(z + lean[1] * (i / tall) ** 2 * 1.7)
            for step in {(px, pz), (nx, pz), (nx, nz)}:         # fill the corner so the trunk stays joined
                self.put(step[0], y + i, step[1], "jungle_wood[axis=y]")
            px, pz = nx, nz
        y += tall + 1
        leaf = "jungle_leaves[distance=1,persistent=true,waterlogged=false]"
        self.put(px, y, pz, leaf)
        for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            n = 3 if sx and sz else 5
            for i in range(1, n + 1):
                self.put(px + sx * i, y - (0 if i < 3 else 1 if i < 5 else 2) - (1 if sx and sz and i == 3 else 0), pz + sz * i, leaf, True)

    def trees(self, count):
        spots, tries = [], 0
        while len(spots) < count and tries < 6000:
            tries += 1
            x, z = self.rng.randint(7, 88), self.rng.randint(7, 88)
            if not self.free(x, z) or any(math.hypot(x - a, z - b) < 8.5 for a, b in spots):
                continue
            # keep the view from the south open, and the summer beach free for palms
            if abs(x - 48) < 17 and z > 52 or self.season == "summer" and z > 30 and abs(x - 48) < 30:
                continue
            spots.append((x, z))
            kind = self.rng.random()
            if self.season == "spring":
                self.cherry(x, z, self.rng.randint(5, 7)) if kind < .72 else self.round_tree(x, z, "birch", self.rng.randint(6, 8), 2.7)
            elif self.season == "summer":
                self.round_tree(x, z, "oak" if kind < .7 else "birch", self.rng.randint(5, 8), 3.4 + kind)
            elif self.season == "autumn":
                self.round_tree(x, z, "birch" if kind < .3 else "oak" if kind < .75 else "dark_oak", self.rng.randint(6, 9), 3.2 + kind * 1.3)
            else:
                self.spruce(x, z, self.rng.randint(8, 14))

    # --- ground cover ---
    def cover(self):
        s = self.season
        flowers = {"spring": ["pink_tulip", "white_tulip", "oxeye_daisy", "allium", "azure_bluet"],
                   "summer": ["poppy", "dandelion", "cornflower", "oxeye_daisy", "orange_tulip"],
                   "autumn": ["orange_tulip", "red_tulip", "dandelion"], "winter": ["fern"]}[s]
        tall = {"spring": ["peony", "lilac", "tall_grass"], "summer": ["sunflower", "tall_grass", "tall_grass", "rose_bush"],
                "autumn": ["tall_grass", "large_fern", "rose_bush"], "winter": ["large_fern"]}[s]
        for (x, z), y in self.top.items():
            if not self.free(x, z):
                continue
            r, patch = self.rng.random(), noise(x, z, 7, self.seed + 9)
            if s == "winter":
                if r < .05:
                    self.put(x, y, z, "grass_block[snowy=false]"); self.put(x, y + 1, z, "fern" if r < .03 else "short_grass")
                else:
                    self.put(x, y + 1, z, f"snow[layers={1 + int(2.4 * noise(x, z, 6, 77))}]")
                continue
            if r < .34:
                self.put(x, y + 1, z, "short_grass")
            elif r < .34 + .36 * smooth(.38, .7, patch):
                self.put(x, y + 1, z, flowers[int(noise(x, z, 9, 31) * 4.99 * len(flowers) / 5)])
            elif r > .96:
                kind = self.rng.choice(tall)
                self.put(x, y + 1, z, f"{kind}[half=lower]"); self.put(x, y + 2, z, f"{kind}[half=upper]")
            elif s == "autumn" and r > .72:
                self.put(x, y + 1, z, f"leaf_litter[facing=north,segment_amount={self.rng.randint(1, 4)}]")
            elif s == "spring" and r > .76 and patch > .4:
                self.put(x, y + 1, z, f"pink_petals[facing=east,flower_amount={self.rng.randint(1, 4)}]")
        if s != "winter":
            for x, z in sorted(self.wet):
                if self.b.get((x, GROUND - 2, z), "").startswith("sand") or self.b.get((x, GROUND - 3, z), "").startswith(("sand", "gravel")):
                    if self.rng.random() < .10:
                        self.put(x, GROUND, z, "lily_pad")

    def pier(self):
        wood = {"spring": "cherry", "summer": "jungle", "autumn": "dark_oak", "winter": "spruce"}[self.season]
        x0 = 57
        for z in range(47, 62):
            for x in (x0, x0 + 1):
                for y in range(GROUND + 1, GROUND + 4):
                    self.b.pop((x, y, z), None)
                self.put(x, GROUND, z, f"{wood}_slab[type=bottom,waterlogged=false]")
        for x, z in ((x0 - 1, 47), (x0 + 2, 47), (x0 - 1, 53), (x0 + 2, 53)):
            for y in range(4, GROUND + 1):
                self.put(x, y, z, f"{wood}_log[axis=y]")
            self.put(x, GROUND + 1, z, f"{wood}_fence")
        for x, z in ((x0 - 1, 47), (x0 + 2, 53)):
            self.put(x, GROUND + 2, z, "lantern[hanging=false,waterlogged=false]")

    def build(self):
        self.terrain()
        if self.season == "summer":
            for x, z, t, lean in ((30, 50, 8, (1, -.4)), (33, 58, 6, (1, .3)), (68, 36, 9, (-1, .3)), (70, 52, 7, (-.8, -.6)), (41, 30, 7, (.3, 1))):
                self.palm(x, z, t, lean)
        self.trees({"spring": 26, "summer": 22, "autumn": 34, "winter": 36}[self.season])
        self.pier()
        self.cover()
        return self.b


def gardens():
    for season, seed in (("spring", 11), ("summer", 23), ("autumn", 37), ("winter", 58)):
        yield season, Garden(season, seed).build()
