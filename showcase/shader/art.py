"""Original pixel art of the Server Effects demo: item icons, one armour set, a logo and gauge skins.

Every picture is a character map plus a palette, or a few drawing rules, so it can be read and changed here.
Light comes from the top left. Pictures are (width, height, RGBA bytes), the format of core_shader_kit.
"""

INK = (0x1E, 0x1A, 0x24)
PAL = {
    ".": None, "k": INK, "K": (0x3A, 0x34, 0x47), "s": (0x6E, 0x6A, 0x86), "S": (0xA9, 0xA8, 0xC4), "w": (0xE9, 0xE8, 0xF6),
    "g": (0x8A, 0x52, 0x1C), "G": (0xF2, 0xB1, 0x34), "y": (0xFF, 0xE5, 0x9A), "b": (0x4A, 0x2E, 0x22), "B": (0x7B, 0x4C, 0x30),
    "1": (0x8C, 0x8C, 0x8C), "2": (0xC8, 0xC8, 0xC8), "3": (0xFF, 0xFF, 0xFF),                       # tinted by the server
    "p": (0xC9, 0x5F, 0x86), "P": (0xF2, 0x9B, 0xB2), "q": (0xFF, 0xD3, 0xDE),
    "m": (0xB9, 0xA8, 0x8C), "M": (0xE4, 0xD8, 0xBE), "n": (0xFF, 0xF8, 0xEC),
}


def picture(rows, palette=None):
    pal = {**PAL, **(palette or {})}
    w = len(rows[0])
    if any(len(r) != w for r in rows):
        raise ValueError([len(r) for r in rows])
    out = bytearray()
    for row in rows:
        for c in row:
            out += bytes((*pal[c], 255)) if pal[c] else bytes(4)
    return w, len(rows), bytes(out)


# The digits 1, 2, 3 are the pixels that carry the effect.
RIFT_BLADE = picture("""
.............kkk
............kwSk
...........kw3Sk
..........kw32sk
.........kw32sk.
........kw32sk..
.......kw32sk...
......kw32sk....
.kk..kw32sk.....
.kGkkw32sk......
.kyGk12sk.......
..kGGksk........
..kkGGkk........
.kBbkGGyk.......
kgBk.kkGk.......
kGgk...kk.......
""".split())

EMBER_AXE = picture("""
......3..3......
.....323323.....
....kk2222k33...
...kSSk21SSk23..
..kwSSskkSSsk2..
..kwSsskBkSssk23
..kwSskBbkkssk2.
...kskBbk.kssk..
....kBbk..kskk..
...kBbk....k....
..kBbk..........
.kBGk...........
kBbk............
kbbk............
.kk.............
................
""".split())

STAR_ORB = picture("""
................
.....kkkkkk.....
...kkw33222kk...
..kw3222222Sk...
..k322222221sk..
.kw222222221sk..
.k3222222211sk..
.k3222222211sk..
.k2222222111sk..
.k222222111ssk..
..k2222111ssk...
..kk11111sskk...
...kGkkkkkGk....
..kGyGGGGGgGk...
..kkkkkkkkkkk...
................
""".split())

SPIRIT_MASK = picture("""
...kk......kk...
..kPqk....kPqk..
..kPpkkkkkkPpk..
..kknnnnnnnnkk..
.knnnnnnnnnnMMk.
.knnnnnnnnnnMMk.
.knkkknnnkkkMMk.
.knkPkknkkPkMmk.
.knnkknnnkknMmk.
.knnnnnkMnnMMmk.
.knqqnnnnnqqMmk.
..knnnkkkMnMmk..
..kMnnnnnnMMmk..
...kMMMMMMmmk...
....kkmmmmkk....
......kkkk......
""".split())

HOLO_CRYSTAL = picture("""
.......33.......
......3332......
......3322......
.....333221.....
.....333221.....
....33332211....
....33322211....
...3333222111...
...3332222111...
...3333222111...
....33322211....
....33322211....
.....332221.....
.....332211.....
......3221......
.......21.......
""".split())

PETAL_COIN = picture("""
................
.....kkkkkk.....
...kkyyyyyGkk...
..kyyGGGGGGGgk..
..kyGGPqPGGGgk..
.kyGGPPqPPGGGgk.
.kyGPqPyPqPGGgk.
.kyGPPyyyPPGGgk.
.kyGPqPyPqPGGgk.
.kyGGPPqPPGGGgk.
..kGGGPqPGGGgk..
..kGGGGGGGGggk..
...kkgggggggk...
.....kkkkkkk....
................
................
""".split())

ITEMS = {  # name: (picture, effect, which characters carry it)
    "rift_blade": (RIFT_BLADE, "energy", "123"), "ember_axe": (EMBER_AXE, "flame", "123"), "star_orb": (STAR_ORB, "stars", "123"),
    "spirit_mask": (SPIRIT_MASK, "dissolve", None), "holo_crystal": (HOLO_CRYSTAL, "hologram", None),
    "petal_coin": (PETAL_COIN, "shimmer", None),
}
TINTED = {PAL[c] for c in "123"}


def armor(leggings):
    """(plate, runes): two 64 x 32 layers. The runes are white and get their colour from the dye."""
    plate, rune = bytearray(64 * 32 * 4), bytearray(64 * 32 * 4)
    dark, mid, light, edge = (0x2B, 0x2A, 0x3C), (0x43, 0x43, 0x5C), (0x62, 0x64, 0x84), (0x8E, 0x92, 0xB4)

    def put(img, x, y, c):
        img[(y * 64 + x) * 4:(y * 64 + x) * 4 + 4] = bytes((*c, 255))

    def face(x0, y0, w, h, marks=(), hide=()):
        for y in range(h):
            for x in range(w):
                if (x, y) in hide or any(isinstance(r, range) and y in r for r in hide):
                    continue
                c = light if y == 0 else edge if (x + y) % 11 == 0 and y < 3 else dark if x == w - 1 or y == h - 1 else mid
                put(plate, x0 + x, y0 + y, c)
        for x, y in marks:
            put(rune, x0 + x, y0 + y, (255, 255, 255))
    if leggings:
        for x0 in (0, 4, 8, 12):
            face(x0, 20, 4, 9, [(1, 1), (1, 2), (2, 3), (2, 4), (1, 5)] if x0 in (0, 4) else [])
        face(16, 27, 4, 5), face(20, 27, 8, 5, [(3, 1), (4, 1), (3, 2), (4, 2), (2, 1), (5, 1)]), face(28, 27, 4, 5), face(32, 27, 8, 5)
        return bytes(plate), bytes(rune)
    # helmet: open face with a glowing visor line
    face(8, 0, 8, 8, [(3, y) for y in range(8)] + [(4, y) for y in range(8)])
    face(0, 8, 8, 8, [(x, 3) for x in range(3, 8)] + [(3, 4), (3, 5)])
    face(8, 8, 8, 8, [(x, 3) for x in (0, 1, 6, 7)] + [(3, 0), (4, 0), (3, 1), (4, 1)], hide={(x, y) for x in range(1, 7) for y in range(4, 8)})
    face(16, 8, 8, 8, [(x, 3) for x in range(0, 5)] + [(4, 4), (4, 5)])
    face(24, 8, 8, 8, [(3, y) for y in range(2, 6)] + [(4, y) for y in range(2, 6)])
    # chest: a diamond with branches, arms: rings
    face(20, 16, 8, 4), face(28, 16, 8, 4)
    chest = [(3, 2), (4, 2), (2, 3), (5, 3), (1, 4), (6, 4), (2, 5), (5, 5), (3, 6), (4, 6), (3, 4), (4, 4), (3, 8), (4, 8), (3, 9), (4, 9), (0, 4), (7, 4)]
    face(16, 20, 4, 12, [(x, 4) for x in range(4)]), face(20, 20, 8, 12, chest)
    face(28, 20, 4, 12, [(x, 4) for x in range(4)]), face(32, 20, 8, 12, chest)
    for x0 in (40, 44, 48, 52):
        face(x0, 20, 4, 12, [(x, 3) for x in range(4)] + [(x, 9) for x in range(4)] + [(1, 5), (2, 6), (1, 7)])
    face(44, 16, 4, 4, [(1, 1), (2, 1), (1, 2), (2, 2)]), face(48, 16, 4, 4)
    for x0 in (0, 4, 8, 12):                                            # boots
        for y in range(7, 12):
            for x in range(4):
                put(plate, x0 + x, 20 + y, light if y == 7 else dark if y == 11 or x == 3 else mid)
        for x in range(4):
            put(rune, x0 + x, 29, (255, 255, 255))
    face(8, 16, 4, 4)
    return bytes(plate), bytes(rune)


def armor_icon(kind):
    rows = {"helmet": ["................", "................", "....kkkkkkkk....", "...kwSSSSSSsk...", "..kwSSS33SSSsk..", "..kSSSS33SSSsk..", "..kSSSSSSSSSsk..",
                       "..k33SSSSSS33k..", "..kSSkkkkkkSsk..", "..kSSk....kSsk..", "..kSsk....ksKk..", "..kkkk....kkkk.."] + ["................"] * 4,
            "chestplate": ["................", ".kkkk......kkkk.", "kwSSSkkkkkkSSSsk", "kSSSSSSSSSSSSSsk", "k33SSSS33SSSS33k", "kSSkSS3SS3SSkSsk", "kSkkS3SSSS3SkkSk",
                           ".kk.kS3SS3Skk.k.", "....kSS33SSk....", "....kSSSSSsk....", "....kSS33Ssk....", "....kSS33Ssk....", "....kSSSSssk....", "....kssssKKk....", ".....kkkkkk.....", "................"],
            "leggings": ["................", "...kkkkkkkkkk...", "...kwSS33SSsk...", "...kSSS33SSsk...", "...kSSSSSSSsk...", "...kS3SkkS3sk...", "...kS3Sk.kS3sk..", "...kSS3k.kSS3k..",
                         "...kSS3k.kSS3k..", "...kS3Sk.kS3sk..", "...kSSSk.kSSsk..", "...kSssk.kSssk..", "...kkkkk.kkkkk.."] + ["................"] * 3,
            "boots": ["................"] * 5 + ["..kkkk....kkkk..", "..kwSk....kwSk..", "..kSsk....kSsk..", "..k33k....k33k..", "..kSsk....kSsk..", ".kSSsk...kSSsk..", ".kSSsk...kSSsk..", ".kkkkk...kkkkk.."] + ["................"] * 3}[kind]
    rows = [r[:16].ljust(16, ".") for r in rows]
    return picture(rows)


def logo():
    """FOUR SEASONS plate: four small season marks in a frame, 92 x 24."""
    w, h = 92, 24
    px = bytearray(w * h * 4)

    def put(x, y, c, a=255):
        if 0 <= x < w and 0 <= y < h:
            px[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes((*c, a))
    gold, bright, deep = PAL["G"], PAL["y"], PAL["g"]
    for y in range(h):
        for x in range(w):
            cut = min(x, w - 1 - x) + min(y, h - 1 - y)
            if cut < 3:
                continue
            rim = min(x, w - 1 - x, y, h - 1 - y)
            if rim == 0 or cut == 3:
                put(x, y, INK)
            elif rim == 1 or cut == 4:
                put(x, y, bright if y < 3 or x < 3 else deep if y > h - 4 or x > w - 4 else gold)
            elif rim == 2 or cut == 5:
                put(x, y, INK)
            else:
                put(x, y, (0x2A, 0x26, 0x38) if y < h // 2 else (0x24, 0x20, 0x31), 235)
    marks = ["""
..PP.PP..
.PqqPqqP.
.PqqyqqP.
..PyyyP..
.PqqyqqP.
.PqPPPqP.
..P...P..
""", """
....y....
.y..y..y.
..yGGGy..
yyGGGGGyy
..yGGGy..
.y..y..y.
....y....
""", """
....o....
.o.oOo.o.
.oOoOoOo.
..oOOOo..
.oOOOOOo.
...oOo...
....b....
""", """
....W....
.W..W..W.
..W.W.W..
WWWWCWWWW
..W.W.W..
.W..W..W.
....W....
"""]
    pal = {**PAL, "o": (0xD9, 0x66, 0x2B), "O": (0xF2, 0xB1, 0x34), "W": (0x7F, 0xB7, 0xE6), "C": (0xFF, 0xFF, 0xFF)}
    for i, m in enumerate(marks):
        for y, row in enumerate(m.split()):
            for x, c in enumerate(row):
                if pal[c]:
                    put(7 + i * 21 + x + 3, 8 + y, pal[c])
    return w, h, bytes(px)


def bar(w, h, colors, frame=(0x1E, 0x1A, 0x24), notches=0):
    """Two pictures, empty above full. colors: dark, main, light of the fill."""
    dark, main, light = colors
    out = bytearray()
    for full in (0, 1):
        for y in range(h):
            for x in range(w):
                rim = min(x, w - 1 - x, y, h - 1 - y)
                if min(x, w - 1 - x) + min(y, h - 1 - y) == 0:
                    out += bytes(4)
                elif rim == 0:
                    out += bytes((*frame, 255))
                elif notches and x % ((w - 1) / notches) < 1:
                    out += bytes((*frame, 255))
                elif full:
                    out += bytes((*(light if y == 1 else dark if y == h - 2 else main), 255))
                else:
                    out += bytes((*(int(c * (0.20 if y == 1 else 0.30)) + 10 for c in dark), 230))
    return w, h * 2, bytes(out)
