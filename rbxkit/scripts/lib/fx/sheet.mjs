// One picture that shows an effect at six moments: above from the camera of the player, below from close by.
import { View, draw } from "./draw.mjs";
import { momentsOf, ready } from "./list.mjs";
import { canvas } from "./png.mjs";
import { cameras, prepare } from "./scene.mjs";

export function sheet(effect, { day = true, wide = 330, high = 210, change = {}, moments, light = false, rows = [0, 1] } = {}) {
  const one = ready(effect, change), scene = prepare(one), times = moments ?? momentsOf(one), views = cameras(one.stage, wide, high).filter((_, i) => rows.includes(i)).map((camera) => new View(camera));
  const page = canvas(wide * times.length, high * views.length + 15);
  times.forEach((t, i) => {
    let alive = 0;
    views.forEach((view, row) => { const picture = draw(scene, view, t, { day, light }); alive = picture.alive; page.paste({ wide, high, pixels: picture.bytes }, i * wide, 15 + row * high); });
    page.text(i * wide + 5, 4, `${t.toFixed(2)} s  ${alive} alive`);
    if (i) page.box(i * wide, 0, 1, page.high, [18, 18, 20]);
  });
  page.text(wide * times.length - 8 - (effect.id.length + (day ? 4 : 6)) * 6, 4, `${effect.id} ${day ? "day" : "night"}`, [255, 214, 120]);
  return page;
}

// Puts several sheets under each other.
export function stack(pages) {
  const all = canvas(Math.max(...pages.map((p) => p.wide)), pages.reduce((sum, p) => sum + p.high + 3, 0));
  let y = 0;
  for (const page of pages) { all.paste({ wide: page.wide, high: page.high, pixels: page.pixels }, 0, y); y += page.high + 3; }
  return all;
}
