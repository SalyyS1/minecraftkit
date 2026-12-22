#!/usr/bin/env python3
"""The road from an idea to an open server, drawn in pixels. python3 -B showcase/server/diagram.py site/media/server"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import pack_art as art  # noqa: E402
import pack_icons as icons  # noqa: E402
import pixel_font as pf  # noqa: E402

STEPS = [("scroll", "Idea", "Ý tưởng", "u"), ("map", "Kind and size", "Loại và cỡ", "a"), ("coin", "Host", "Chỗ đặt máy", "u"), ("anvil", "Base", "Nền móng", "a"),
         ("blossom", "Look", "Giao diện", "a"), ("gear", "Plugins", "Plugin", "a"), ("crown", "Ranks", "Phân quyền", "a"), ("sword", "Test", "Chơi thử", "b"),
         ("key", "Open", "Mở cửa", "u"), ("shield", "Backups", "Sao lưu", "a"), ("star", "Growing", "Lớn dần", "a")]
WHO = {"u": ("YOU", "BẠN", "#c3402f"), "a": ("ASSISTANT", "TRỢ LÝ", "#2f6f63"), "b": ("BOTH", "CẢ HAI", "#8a5a1f")}
GROUND, PATH, CARD, RIM, INK = "#f0c35a", "#c98f2c", "#fbf1da", "#2a2036", "#2a2036"
W, H, COLS, CW, CH = 400, 212, 4, 80, 50


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for lang in (0, 1):
        m = Image.new("RGB", (W, H), GROUND)

        def box(x, y, w, h, c):
            m.paste(c, (x, y, x + w, y + h))
        at = []
        for i in range(len(STEPS)):
            row, col = divmod(i, COLS)
            col = COLS - 1 - col if row % 2 else col
            at.append((14 + col * 97, 12 + row * 65))
        for (x, y), (x2, y2) in zip(at, at[1:]):                               # the road: dashes from card to card
            a, b = (x + CW // 2, y + CH // 2), (x2 + CW // 2, y2 + CH // 2)
            if a[1] == b[1]:
                for px in range(min(a[0], b[0]), max(a[0], b[0]), 6):
                    box(px, a[1] - 1, 4, 3, PATH)
            else:
                for py in range(a[1], b[1], 6):
                    box(a[0] - 1, py, 3, 4, PATH)
        for i, ((icon, en, vi, who), (x, y)) in enumerate(zip(STEPS, at)):
            box(x + 2, y + 2, CW, CH, PATH)
            box(x + 1, y, CW - 2, CH, RIM), box(x, y + 1, CW, CH - 2, RIM)
            box(x + 1, y + 1, CW - 2, CH - 2, CARD)
            picture = icons.big(icon).image() if icon in icons.PARTS else art.icon(icon).outline().image()
            m.paste(picture, (x + 5, y + 5), picture)
            word, tag, colour = WHO[who][lang], None, WHO[who][2]
            w = pf.width(word) + 6
            box(x + CW - w - 4, y + 5, w, 13, colour)
            t = pf.picture(word, "text", CARD)
            m.paste(t, (x + CW - w - 1, y + 3), t)
            n = pf.picture(str(i + 1), "bold", PATH)
            m.paste(n, (x + CW - pf.width(str(i + 1), "bold") - 5, y + 18), n)
            name = vi if lang else en
            t = pf.picture(name, "text", INK)
            assert pf.width(name) <= CW - 10, name
            m.paste(t, (x + 5, y + 31), t)
        m = m.resize((W * 4, H * 4), Image.NEAREST)
        m.save(out / f"road{'-vi' if lang else ''}.webp", lossless=True)


if __name__ == "__main__":
    main()
