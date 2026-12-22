#!/usr/bin/env python3
"""The pictures of the font page. python3 -B showcase/font/specimen.py site/media/font"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import pixel_font as pf  # noqa: E402

INK, PAPER, RED, GOLD, NIGHT = "#1f1a2b", "#f3e6cd", "#c3402f", "#f0b43c", "#23304a"


def board(ground, lines, size=(320, 180), zoom=4):
    m = Image.new("RGB", size, ground)
    for text, cut, x, y, ink, *more in lines:
        p = pf.picture(text, cut, ink, shadow=more[0] if more else None)
        m.paste(p, (x, y), p)
    return m.resize((size[0] * zoom, size[1] * zoom), Image.NEAREST)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    poster = board(GOLD, [("Chữ pixel vẽ tay,", "text", 14, 8, INK), ("dấu nào ra dấu nấy.", "text", 14, 24, INK), ("ẤẦẨẪẬ ẮẰẲẴẶ ỐỒỔỖỘ ỚỜỞỠỢ", "text", 14, 142, RED), ("ấầẩẫậ ắằẳẵặ ếềểễệ ốồổỗộ", "text", 14, 158, RED),
                          ("0123456789 → ★ ♥", "bold", 204, 158, INK)])
    word = pf.picture("Mộc", "heavy", INK, shadow="#d08a1c", zoom=16)
    poster.paste(word, (250, 60), word)
    poster.save(out / "moc.webp", lossless=True)
    board(NIGHT, [("text", "text", 14, 6, "#8fa3c9"), ("Chào mừng đến Phố Đèn Lồng, bạn muốn đi đâu?", "text", 60, 6, PAPER), ("bold", "text", 14, 30, "#8fa3c9"), ("Chào mừng đến Phố Đèn Lồng", "bold", 60, 30, PAPER),
                  ("display", "text", 14, 62, "#8fa3c9"), ("Phố Đèn Lồng", "display", 60, 50, GOLD), ("heavy", "text", 14, 112, "#8fa3c9"), ("ĐẤU TRƯỜNG", "heavy", 60, 98, "#ef6a4c", "#141c2e")], (320, 150)).save(out / "cuts.webp", lossless=True)
    chars = pf.charset()
    step = 38
    lines = [(" ".join(chars[i:i + step]), "text", 10, 4 + j * 18, INK) for j, i in enumerate(range(0, len(chars), step))]
    wide = max(pf.width(t[0]) for t in lines) + 20
    board(PAPER, lines, (wide, 10 + 18 * len(lines)), 3).save(out / "all.webp", lossless=True)


if __name__ == "__main__":
    main()
