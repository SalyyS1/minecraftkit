"""The GIF writer of the website: what it writes must read back as the pictures that went in."""
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
import { gif } from './gif.mjs';
import fs from 'fs';
const W = 160, H = 120, colours = [[10, 10, 10], [200, 40, 40], [40, 200, 60], [60, 60, 220], [250, 250, 250]], frames = [];
let seed = 7;
const next = () => (seed = seed * 1103515245 + 12345 & 0x7fffffff) >> 8;
for (let f = 0; f < 3; f++) {
  const data = new Uint8ClampedArray(W * H * 4);
  for (let i = 0; i < W * H; i++) data.set([...colours[next() % 5], 255], i * 4);
  frames.push({ data, width: W, height: H });
}
fs.writeFileSync('out.gif', Buffer.from(await (await gif(frames, 5)).arrayBuffer()));
fs.writeFileSync('out.raw', Buffer.concat(frames.map(f => Buffer.from(f.data.buffer))));
"""


@unittest.skipUnless(shutil.which("node") and (ROOT / "site").is_dir(), "needs Node.js and the website")
class GifTest(unittest.TestCase):
    def test_noise_survives_the_round_trip(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("needs Pillow")
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            shutil.copy(ROOT / "site" / "gif.js", folder / "gif.mjs")
            (folder / "run.mjs").write_text(SCRIPT, encoding="utf-8")
            subprocess.run(["node", "run.mjs"], cwd=folder, check=True, timeout=60)
            picture, raw = Image.open(io.BytesIO((folder / "out.gif").read_bytes())), (folder / "out.raw").read_bytes()
            self.assertEqual((picture.n_frames, picture.size, picture.info["duration"]), (3, (160, 120), 50))
            for f in range(3):
                picture.seek(f)
                got = picture.convert("RGBA").tobytes()
                want = raw[f * len(got):(f + 1) * len(got)]
                self.assertLessEqual(max(abs(a - b) for a, b in zip(got, want)), 8, f"frame {f}")


if __name__ == "__main__":
    unittest.main()
