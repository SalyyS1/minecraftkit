"""Draws the skin of Mira, the gardener who speaks in the tour: mira.png, 64 x 64, slim arms.

    python3 -B skins.py

Every number is a pixel of the usual skin layout. Four short colour ramps, light from the top, no noise.
"""
from pathlib import Path

from PIL import Image, ImageColor

SKIN = ("#B97A5A", "#D59A74", "#E9B790", "#F4CDA8")
HAIR = ("#3B2430", "#553240", "#6F4450", "#8A5A5E")
LEAF = ("#2F4A3A", "#3F6246", "#557D52", "#729A60")
CREAM = ("#B9A582", "#D8C7A2", "#EEE1C3", "#F8F0DB")
ROSE = ("#A8485F", "#C9627A", "#E48A9B", "#F2AEB6")
BOOT = ("#3A2A26", "#523B32", "#6B4E3F", "#856450")
img = Image.new("RGBA", (64, 64))


def dot(x, y, c): img.putpixel((x, y), ImageColor.getrgb(c))


def fill(x, y, w, h, c):
    for i in range(w):
        for j in range(h): dot(x + i, y + j, c)


def box(x, y, w, d, h, ramp, foot=True):
    """All six sides of one box: top light, bottom dark, front a step lighter than the sides and the back."""
    fill(x + d, y, w, d, ramp[3]); fill(x + d + w, y, w, d, ramp[0])
    for at, wide, k in ((x, d, 1), (x + d, w, 2), (x + d + w, d, 1), (x + 2 * d + w, w, 1)):
        fill(at, y + d, wide, h, ramp[k])
        if foot: fill(at, y + d + h - 1, wide, 1, ramp[k - 1])


# head: 8 8 is the upper left corner of the face
box(0, 0, 8, 8, 8, SKIN)
fill(8, 0, 8, 8, HAIR[2]); fill(24, 8, 8, 8, HAIR[1]); fill(24, 8, 8, 2, HAIR[2])
for x in (0, 16):
    fill(x, 8, 8, 3, HAIR[2])
    fill(x if x == 0 else x + 3, 11, 5, 5, HAIR[1])
fill(8, 8, 8, 1, HAIR[2]); fill(8, 9, 3, 1, HAIR[2]); fill(14, 9, 2, 1, HAIR[2]); dot(8, 10, HAIR[1]); dot(15, 10, HAIR[1])
for x, white, eye in ((9, 0, 1), (13, 1, 0)):
    dot(x + white, 12, "#FBF6EC"); dot(x + eye, 12, "#4E7A4B"); fill(x, 11, 2, 1, HAIR[1])
fill(11, 14, 2, 1, ROSE[1]); dot(9, 13, "#E9A084"); dot(14, 13, "#E9A084")
# a straw hat as the second layer, with a rose ribbon
fill(40, 0, 8, 8, CREAM[2]); fill(42, 2, 4, 4, CREAM[3]); fill(42, 5, 4, 1, CREAM[1])
for x in range(32, 64):
    dot(x, 8, CREAM[2 if x % 4 else 1]); dot(x, 9, ROSE[1 if 40 <= x < 48 else 0]); dot(x, 10, CREAM[3 if 40 <= x < 48 else 2])
# body: green shirt, cream apron with one pocket, rose scarf
box(16, 16, 8, 4, 12, LEAF)
fill(21, 23, 6, 9, CREAM[2]); fill(21, 31, 6, 1, CREAM[1]); fill(22, 27, 4, 3, CREAM[1]); fill(22, 27, 4, 1, CREAM[0])
dot(21, 21, CREAM[1]); dot(26, 21, CREAM[1]); dot(21, 22, CREAM[1]); dot(26, 22, CREAM[1])
fill(16, 28, 24, 1, CREAM[0]); fill(21, 28, 6, 1, CREAM[1])
fill(16, 20, 24, 1, ROSE[1]); fill(22, 20, 4, 1, ROSE[2]); fill(23, 21, 2, 1, ROSE[1]); dot(24, 22, ROSE[0])
dot(24, 26, ROSE[2])
# arms, slim: rolled sleeves, bare forearms, garden gloves
for x, y in ((40, 16), (32, 48)):
    box(x, y, 3, 4, 12, LEAF, foot=False)
    fill(x + 7, y, 3, 4, BOOT[1])
    fill(x, y + 9, 14, 1, LEAF[0]); fill(x, y + 10, 14, 3, SKIN[1]); fill(x + 4, y + 10, 3, 3, SKIN[2])
    fill(x, y + 13, 14, 3, BOOT[2]); fill(x + 4, y + 13, 3, 3, BOOT[3]); fill(x, y + 13, 14, 1, BOOT[1])
# legs: skirt, stockings, boots
for x, y in ((0, 16), (16, 48)):
    box(x, y, 4, 4, 12, LEAF, foot=False)
    fill(x, y + 9, 16, 1, LEAF[0]); fill(x, y + 10, 16, 2, SKIN[1]); fill(x + 4, y + 10, 4, 2, SKIN[2])
    fill(x, y + 12, 16, 4, BOOT[1]); fill(x + 4, y + 12, 4, 4, BOOT[2]); fill(x, y + 12, 16, 1, BOOT[3]); fill(x, y + 15, 16, 1, BOOT[0]); fill(x + 8, y, 4, 4, BOOT[0])
img.save(Path(__file__).resolve().parent / "mira.png", optimize=True)
