"""The optional demo scene: four small floating islands, written as fill/setblock commands.

Every position is relative to the marker `seasons.anchor`, so the scene can stand anywhere.
"""
import math
import random

RADIUS = 19
SPOTS = {"spring": (0, 0, 0), "summer": (64, 0, 0), "autumn": (0, 0, 64), "winter": (64, 0, 64)}
LANDING = (0, 12, 180, 2)  # where a traveller lands on every island: local x, z, yaw, pitch
BIOME = {"spring": "cherry_grove", "summer": "warm_ocean", "autumn": "wooded_badlands", "winter": "snowy_plains"}
TOP = {"spring": "grass_block", "summer": "sand", "autumn": "grass_block", "winter": "snow_block"}
UNDER = {"spring": "dirt", "summer": "sandstone", "autumn": "coarse_dirt", "winter": "packed_ice"}
LEAF = "[persistent=true]"


class Scene:
    def __init__(self, name):
        self.name, self.solid, self.late, self.top = name, {}, {}, {}
        self.rng = random.Random(name)

    def put(self, x, y, z, block, keep=False):
        if not (keep and (x, y, z) in self.solid):
            self.solid[(x, y, z)] = block

    def plant(self, x, z, block, dy=1):
        """Something small standing on the ground, placed after all solid blocks."""
        if (x, z) in self.top:
            pos = (x, self.top[(x, z)] + dy, z)
            if pos not in self.solid:
                self.late[pos] = block

    @staticmethod
    def wave(x, z, scale, seed):
        return (math.sin(x / scale + seed) + math.sin(z / scale * 1.3 + seed * 2.1)
                + math.sin((x + z) / scale * .7 + seed * .7)) / 3

    def ground(self, hill, water=None):
        s = len(self.name) + ord(self.name[0])
        hx, hz, hh, hr = hill
        for x in range(-RADIUS - 2, RADIUS + 3):
            for z in range(-RADIUS - 2, RADIUS + 3):
                d = math.hypot(x, z) + self.wave(x, z, 4, s) * 2.6
                if d > RADIUS:
                    continue
                h = round(hh * max(0, 1 - (math.hypot(x - hx, z - hz) / hr) ** 2) + max(0, self.wave(x, z, 6, s + 1)) * (.7 if self.name == "winter" else 1.3))
                if abs(x) < 3 and z > 0:
                    h = 0
                wet = water and math.hypot((x - water[0]) / water[2], (z - water[1]) / water[3]) < 1 + self.wave(x, z, 3, s) * .15
                if wet:
                    h = 0
                depth = int((1 - max(d, 0) / RADIUS) ** .6 * 13 + 2 + self.wave(x, z, 2.2, s) * 2)
                for y in range(-depth, h + 1):
                    near = h - y
                    rock = self.rng.choice(["stone", "stone", "andesite", "tuff"])
                    self.put(x, y, z, TOP[self.name] if near == 0 else UNDER[self.name] if near < 4 else rock)
                if wet:
                    bed = "sand" if water[4] == "water" else "packed_ice"
                    for y, block in ((0, water[4]), (-1, water[4] if water[4] == "water" else bed), (-2, bed), (-3, "stone"), (-4, "stone")):
                        self.put(x, y, z, block)
                else:
                    self.top[(x, z)] = h

    def blob(self, cx, cy, cz, rx, ry, blocks, hang=0.0):
        for x in range(int(cx - rx - 1), int(cx + rx + 2)):
            for y in range(int(cy - ry - 1), int(cy + ry + 2)):
                for z in range(int(cz - rx - 1), int(cz + rx + 2)):
                    r = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + ((z - cz) / rx) ** 2
                    if r < 1 - self.rng.random() * .22:
                        self.put(x, y, z, self.rng.choice(blocks), keep=True)
                        if hang and y < cy and self.rng.random() < hang:
                            for k in range(1, self.rng.randint(2, 4)):
                                self.put(x, y - k, z, blocks[0], keep=True)

    def limb(self, a, b, log, thick=0):
        steps = int(max(abs(b[i] - a[i]) for i in range(3)) * 2) + 1
        for i in range(steps + 1):
            x, y, z = (round(a[k] + (b[k] - a[k]) * i / steps) for k in range(3))
            for dx in range(thick + 1):
                for dz in range(thick + 1):
                    self.put(x + dx, y, z + dz, log)

    def path(self, blocks):
        for z in range(-1, 19):
            off = round(math.sin(z / 4) * 1.2)
            for x in range(off - 1, off + 2):
                if (x, z) in self.top and self.rng.random() < .9:
                    self.put(x, self.top[(x, z)], z, self.rng.choice(blocks))

    def tree(self, x, z, height, log, leaves, crown=5, limbs=5, hang=0.0, thick=1):
        y = self.top.get((x, z), 0)
        lx, lz = self.rng.uniform(-2, 2), self.rng.uniform(-1.5, 1.5)
        head = (x + lx, y + height, z + lz)
        self.limb((x, y - 1, z), head, log, thick)
        self.blob(head[0], head[1] + 2, head[2], crown, crown * .6, leaves, hang)
        for i in range(limbs):
            a = i / limbs * math.tau + self.rng.random() * .5
            reach = crown * self.rng.uniform(.9, 1.35)
            end = (head[0] + math.cos(a) * reach, y + height * self.rng.uniform(.75, 1.05), head[2] + math.sin(a) * reach)
            self.limb((x + lx * .6, y + height * .6, z + lz * .6), end, log)
            self.blob(end[0], end[1] + 1, end[2], crown * .72, crown * .42, leaves, hang)

    def scatter(self, blocks, count):
        spots = sorted(self.top)
        for _ in range(count):
            x, z = self.rng.choice(spots)
            if not (abs(x) < 4 and z > -2):
                self.plant(x, z, self.rng.choice(blocks))

    def lamp(self, x, z, post, light):
        y = self.top.get((x, z), 0)
        for k in range(1, 4):
            self.put(x, y + k, z, post)
        self.late[(x, y + 4, z)] = light

    def commands(self):
        """Greedy boxes, solid first, plants after. `strict` skips neighbour updates so nothing pops off."""
        ox, oy, oz = SPOTS[self.name]
        out = []
        for grid in (self.solid, self.late):
            left = dict(grid)
            for pos in sorted(grid, key=lambda p: (p[1], p[2], p[0])):
                if pos not in left:
                    continue
                block, (x, y, z) = left[pos], pos
                x2, y2, z2 = pos
                while left.get((x2 + 1, y, z)) == block:
                    x2 += 1
                while all(left.get((i, y, z2 + 1)) == block for i in range(x, x2 + 1)):
                    z2 += 1
                while all(left.get((i, y2 + 1, k)) == block for i in range(x, x2 + 1) for k in range(z, z2 + 1)):
                    y2 += 1
                for i in range(x, x2 + 1):
                    for j in range(y, y2 + 1):
                        for k in range(z, z2 + 1):
                            del left[(i, j, k)]
                a, b = f"~{x + ox} ~{y + oy} ~{z + oz}", f"~{x2 + ox} ~{y2 + oy} ~{z2 + oz}"
                out.append(f"setblock {a} minecraft:{block} strict" if a == b else f"fill {a} {b} minecraft:{block} strict")
        return out


def spring():
    s = Scene("spring")
    s.ground(hill=(-8, -9, 4, 10), water=(9, -3, 5, 6, "water"))
    s.path(["dirt_path", "dirt_path", "coarse_dirt", "gravel"])
    pink = ["cherry_leaves" + LEAF]
    s.tree(-8, -7, 9, "cherry_wood", pink, 6, 6, .10)
    s.tree(9, -12, 7, "cherry_wood", pink, 5, 5, .10)
    s.tree(-13, 6, 5, "cherry_wood", pink, 4, 4, .08, 0)
    s.tree(14, 7, 5, "cherry_wood", pink, 4, 4, .08, 0)
    for x, z in ((-4, 9), (4, 9), (-4, 1), (4, 2)):
        s.lamp(x, z, "cherry_fence", "lantern")
    for x, z in ((7, -2), (10, -5), (11, -1), (8, 0)):
        s.late[(x, 1, z)] = "lily_pad"
    s.scatter([f"pink_petals[flower_amount={n},facing={f}]" for n in (2, 3, 4, 4) for f in ("north", "east")], 330)
    s.scatter(["pink_tulip", "white_tulip", "azure_bluet", "short_grass", "short_grass", "flowering_azalea"], 130)
    return s


def summer():
    s = Scene("summer")
    s.ground(hill=(-9, -9, 3, 8), water=(7, -6, 9, 8, "water"))
    s.path(["smooth_sandstone", "sandstone", "sand"])
    for x, z, h in ((-7, -6, 9), (-12, 3, 7), (13, 6, 8), (-2, -14, 8)):
        y = s.top.get((x, z), 0)
        dx = 3 if x < 0 else -3
        s.limb((x, y, z), (x + dx, y + h, z), "stripped_jungle_wood")
        for i in range(8):
            a = i / 8 * math.tau
            for r in range(1, 6):
                s.put(round(x + dx + math.cos(a) * r), y + h + (1 if r < 3 else 0 if r < 5 else -1), round(z + math.sin(a) * r),
                      "jungle_leaves" + LEAF, keep=True)
    for i in range(5):
        for j in range(4):
            s.put(-9 + i, 3 if i in (0, 4) else 4, 4 + j, "white_wool" if i % 2 else "cyan_wool")
    for x, z in ((-9, 4), (-5, 4), (-9, 7), (-5, 7)):
        for y in range(1, 4):
            s.put(x, y, z, "bamboo_fence", keep=True)
    for x, z in ((-4, 9), (4, 9)):
        s.lamp(x, z, "bamboo_fence", "lantern")
    s.scatter(["dead_bush", "short_dry_grass", "tall_dry_grass"], 22)
    return s


def autumn():
    s = Scene("autumn")
    s.ground(hill=(-8, -9, 4, 10))
    s.path(["dirt_path", "coarse_dirt", "podzol"])
    red = ["orange_wool", "orange_terracotta", "orange_concrete_powder", "red_terracotta", "yellow_terracotta"]
    gold = ["yellow_wool", "honeycomb_block", "orange_wool", "yellow_terracotta"]
    s.tree(-8, -7, 9, "dark_oak_wood", red, 6, 6)
    s.tree(9, -11, 8, "oak_wood", gold, 5, 5)
    s.tree(-13, 6, 5, "oak_wood", gold, 3.6, 4, 0, 0)
    s.tree(14, 5, 6, "dark_oak_wood", red, 4, 4, 0, 0)
    for x in range(6, 11):
        for z in range(-3, 1):
            s.put(x, s.top.get((x, z), 0), z, "polished_blackstone_bricks")
    for x, z, block in ((7, -3, "blast_furnace[facing=south,lit=true]"), (8, -3, "campfire[lit=true]"), (9, -3, "smithing_table"), (9, -1, "anvil")):
        s.put(x, s.top.get((x, z), 0) + 1, z, block)
    for x, z in ((-4, 9), (4, 9), (-4, 1), (4, 2)):
        s.lamp(x, z, "dark_oak_fence", "lantern")
    s.scatter([f"leaf_litter[segment_amount={n},facing={f}]" for n in (2, 3, 4) for f in ("north", "west")], 330)
    s.scatter(["pumpkin", "short_grass", "brown_mushroom", "bush"], 60)
    return s


def winter():
    s = Scene("winter")
    s.ground(hill=(-8, -9, 6, 10), water=(8, -4, 6, 7, "ice"))
    s.path(["packed_ice", "snow_block", "stone_bricks"])
    for x, z, h in ((-12, 2, 11), (-3, -13, 13), (13, 6, 10), (4, -15, 9), (-14, -5, 9)):
        y = s.top.get((x, z), 0)
        for k in range(h):
            s.put(x, y + k, z, "spruce_wood")
        for k in range(2, h + 2):
            r = (h + 2 - k) * .36 * (1 if k % 2 else .72) + .4
            for i in range(-5, 6):
                for j in range(-5, 6):
                    if math.hypot(i, j) <= r:
                        s.put(x + i, y + k, z + j, "spruce_leaves" + LEAF, keep=True)
                        if (h - k) % 2 and math.hypot(i, j) > r - 1.1:
                            s.late.setdefault((x + i, y + k + 1, z + j), "snow[layers=1]")
    top = s.top.get((-8, -9), 6)
    for k in range(1, 6):
        for i in range(-3, 4):
            for j in range(-3, 4):
                if 2.4 < math.hypot(i, j) < 3.5:
                    s.put(-8 + i, top + k, -9 + j, "stone_bricks" if k < 5 else "oxidized_cut_copper")
    s.blob(-8, top + 6, -9, 3.4, 2.6, ["oxidized_copper"])
    for i in range(5):
        s.put(-8 + i, top + 7 + i // 2, -9 + i, "copper_block")
    for x, z in ((-4, 9), (4, 9), (-4, 1), (4, 2)):
        s.lamp(x, z, "spruce_fence", "soul_lantern")
    s.late = {p: b for p, b in s.late.items() if p not in s.solid}
    s.scatter(["snow[layers=1]", "snow[layers=2]", "snow[layers=1]"], 420)
    return s


ISLANDS = {"spring": spring, "summer": summer, "autumn": autumn, "winter": winter}
SLICES = range(-20, 28, 12)
GUIDES = [("Koa", "summer", "kai", "wide", "#3CC9C1", "fishing_rod"),
          ("Rowan", "autumn", "noor", "wide", "#F2B134", "iron_axe"),
          ("Isolde", "winter", "zuri", "slim", "#9CCBF0", "spyglass")]
AREA = "~-24 ~-24 ~88 ~88"


def people(scene):
    ground = lambda x, z: scene.top.get((x, z), 0) + 1
    out = ["# People and things to click. All carry the tag seasons.npc.",
           f"execute positioned ~2.5 ~{ground(2, 4)} ~4.5 run function seasons:admin/spawn_mira"]
    for i, (x, z) in enumerate([(-6, 4), (5, 1), (-10, -3)], 1):
        y = ground(x, z)
        out.append(f"setblock ~{x} ~{y} ~{z} minecraft:pink_petals[flower_amount=4] strict")
        out.append(f'summon minecraft:interaction ~{x + .5} ~{y} ~{z + .5} {{Tags:["seasons.npc","seasons.blossom","seasons.blossom_{i}"],'
                   'width:1.2f,height:0.9f,response:true}')
    for name, season, skin, model, color, held in GUIDES:
        ox, _, oz = SPOTS[season]
        at = f"~{ox + 2.5} ~1 ~{oz + 4.5}"
        out.append(
            f'summon minecraft:mannequin {at} {{Tags:["seasons.npc"],Rotation:[20f,0f],'
            f'profile:{{texture:"minecraft:entity/player/{model}/{skin}",model:"{model}"}},'
            f'immovable:true,Invulnerable:true,hide_description:true,CustomName:{{text:"{name}",color:"{color}",bold:true}},CustomNameVisible:true,'
            f'equipment:{{mainhand:{{id:"minecraft:{held}",count:1}}}}}}')
        out.append(f'summon minecraft:interaction {at} {{Tags:["seasons.npc","seasons.npc_{name.lower()}"],width:1.0f,height:2.1f,response:true}}')
    out.append('summon minecraft:text_display ~-2.5 ~2.4 ~5.5 {Tags:["seasons.npc","seasons.board"],billboard:"vertical",shadow:true,background:1880824356,'
               'text:{text:"",extra:[{text:"Four Seasons",color:"#F29BB2",bold:true},{text:"\\nRight-click Mira to begin",color:"#FFF8EC"}]},'
               'transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[1f,1f,1f]}}')
    return "\n".join(out) + "\n"


def functions():
    """{function path: text} of the demo scene."""
    out = {}
    x, z, yaw, pitch = LANDING
    for name, make in ISLANDS.items():
        scene, (ox, _, oz) = make(), SPOTS[name]
        if name == "spring":
            out["demo/people"] = people(scene)
        lines = scene.commands()
        lines += [f"fillbiome ~{ox - 22} ~{y} ~{oz - 22} ~{ox + 22} ~{y + 11} ~{oz + 22} minecraft:{BIOME[name]}" for y in SLICES]
        lines.append(f'execute positioned ~{ox + x + .5} ~1 ~{oz + z + .5} run function seasons:demo/landing {{season:"{name}",yaw:{yaw},pitch:{pitch}}}')
        out[f"demo/island_{name}"] = "\n".join(lines) + "\n"
        out[f"demo/clear_{name}"] = "".join(
            f"fill ~{ox - 24} ~{y} ~{oz - 24} ~{ox + 24} ~{y + 11} ~{oz + 24} minecraft:air strict\n" for y in SLICES)
    marker = "@e[type=minecraft:marker,tag=seasons.landing,distance=..1,limit=1]"
    out["demo/landing"] = (
        "# {season,yaw,pitch}: remember this spot as a travel point.\n"
        'summon minecraft:marker ~ ~ ~ {Tags:["seasons.landing"]}\n'
        "$data modify storage seasons:places $(season) set value {yaw:$(yaw),pitch:$(pitch)}\n"
        "$data modify storage seasons:places $(season).dim set from storage seasons:places dim\n"
        + "".join(f"$data modify storage seasons:places $(season).{a} set from entity {marker} Pos[{i}]\n" for i, a in enumerate("xyz"))
        + f"kill {marker}\n")
    anchor = "execute as @e[type=minecraft:marker,tag=seasons.anchor,limit=1] at @s align xyz run function seasons:demo/"
    out["demo/build"] = (
        "# Operators: builds four small islands around you. Use an empty world: it replaces blocks.\n"
        "# You stand on the spring path; the others appear 64 blocks to the east and south.\n"
        'execute if entity @e[tag=seasons.anchor] run return run tellraw @s "The demo islands already exist. Run /function seasons:demo/clear first."\n'
        "data modify storage seasons:places dim set from entity @s Dimension\n"
        'execute align xyz run summon minecraft:marker ~ ~-1 ~-12 {Tags:["seasons.anchor"]}\n'
        f"execute at @e[type=minecraft:marker,tag=seasons.anchor,limit=1] run forceload add {AREA}\n"
        'tellraw @s {"text":"Building the four islands, about five seconds...","color":"#A5D07F"}\n'
        "schedule function seasons:demo/place 60t\n")
    out["demo/place"] = anchor + "place_here\n"
    out["demo/place_here"] = "".join(f"function seasons:demo/island_{n}\n" for n in ISLANDS) + (
        f"function seasons:demo/people\nforceload remove {AREA}\n"
        'tellraw @a {"text":"Four Seasons is ready. Right-click Mira.","color":"#F29BB2"}\n')
    out["demo/clear"] = "# Operators: removes the demo islands and their people. Stand on the spring island.\n" + anchor + "clear_here\n"
    out["demo/clear_here"] = "".join(f"function seasons:demo/clear_{n}\n" for n in ISLANDS) + (
        "kill @e[tag=seasons.npc]\nkill @e[type=minecraft:item,distance=..120]\nkill @s\n")
    return out
