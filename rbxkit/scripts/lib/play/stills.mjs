// Pictures of the running game without any other program: the visit is played once more (the same second by second), the stage notes camera,
// people, moved and new parts and the whole screen (stage/Shots.luau), and the renderer of rbx look draws the world with the screen on top.
//	const { pictures, broken } = await takeStills(ctx, engine, story, [{ at: 14, words: "…", name: "2-the-shop" }])
// The figure of the renderer stands for every player. Letters and light are close to Roblox, not the same.
import { join } from "node:path";
import { savePng } from "../look/files.mjs";
import { paintBoard } from "../look/letters.mjs";
import { PictureMaker } from "../look/picture.mjs";
import { getScene } from "../look/scene.mjs";
import { runJobs } from "./engine.mjs";

// The arguments of a visit with more fields for the stage and another length.
export function again(args, fields, seconds) {
  const own = [...args], context = own.indexOf("--context") + 1, length = own.indexOf("--seconds") + 1;
  own[context] = JSON.stringify({ ...JSON.parse(own[context]), ...fields });
  own[length] = String(seconds);
  return own;
}

const near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < 0.2;

// The scene of the place as it is at this moment: what is gone, moved or faded, and what came new.
export function sceneAt(scene, shot) {
  const byPath = new Map();
  for (const one of shot.changed ?? []) { if (!byPath.has(one.path)) byPath.set(one.path, []); byPath.get(one.path).push(one); }
  const parts = scene.parts.map((part) => {
    const one = byPath.get(part.path)?.find((other) => near(other.p, part.c));
    if (!one) return part;
    return one.gone ? { ...part, t: 1 } : { ...part, c: one.c, t: one.t };
  });
  let id = parts.reduce((most, part) => Math.max(most, part.id), 0);
  for (const one of shot.more ?? []) parts.push({ id: ++id, n: "new", path: "new", cls: "Part", r: 0, sh: true, anchored: true, collide: false, ...one });
  return { ...scene, parts, voxels: scene.voxels, folder: scene.folder };
}

// Lays the screen over the picture of the world.
export function overlay(picture, shot) {
  const [vw, vh] = shot.view, board = paintBoard({ px: [vw, vh], items: shot.screen ?? [] }, Math.max(picture.w, picture.h));
  for (let y = 0; y < Math.min(picture.h, board.h); y++) for (let x = 0; x < Math.min(picture.w, board.w); x++) {
    const from = (y * board.w + x) * 4, to = (y * picture.w + x) * 3, a = board.data[from + 3] / 255;
    if (a > 0) for (let k = 0; k < 3; k++) picture.rgb[to + k] = Math.round(picture.rgb[to + k] * (1 - a) + board.data[from + k] * a);
  }
  return picture;
}

export async function drawShot(ctx, scene, shot, file, { quality = "normal" } = {}) {
  const [vw, vh] = shot.view, scale = Math.min(1, 960 / vw), w = Math.round(vw * scale), h = Math.round(vh * scale), c = shot.camera, eye = c.slice(0, 3);
  const me = (shot.people ?? []).find((one) => one.me), others = (shot.people ?? []).filter((one) => !one.me && Math.hypot(one.cf[0] - eye[0], one.cf[2] - eye[2]) < 200);
  // the renderer knows one figure; the others become simple bodies
  const bodies = others.flatMap(({ cf, half }) => { const at = (y, s, rgb) => ({ k: "block", s, c: [cf[0], cf[1] - half + y, cf[2], ...cf.slice(3)], rgb, m: "SmoothPlastic", t: 0 }); return [at(1.2, [1.8, 2.4, 1], [0.25, 0.35, 0.5]), at(3.4, [2, 2, 1], [0.85, 0.45, 0.3]), at(5, [1.2, 1.2, 1.2], [0.93, 0.76, 0.6])]; });
  const maker = await PictureMaker.open(sceneAt(scene, { ...shot, more: [...(shot.more ?? []), ...bodies] }), { quality });
  try {
    // back vector of the camera: columns of the rotation are right, up, back
    const view = { eye, look: [eye[0] - c[5], eye[1] - c[8], eye[2] - c[11]], fov: shot.fov };
    if (me) view.figure = { p: [me.cf[0], me.cf[1] - me.half, me.cf[2]], turn: Math.atan2(me.cf[5], me.cf[11]), walk: me.speed > 1 ? 0.9 : 0 };
    savePng(ctx.project.path("out", "play", file), overlay(await maker.take(view, { w, h }), shot));
  } finally { maker.close(); }
  return file;
}

export async function takeStills(ctx, engine, args, moments, { quality } = {}) {
  const times = moments.map((one) => one.at), last = Math.ceil(Math.max(...times) + 4);
  const [result] = await runJobs(ctx, engine, [{ id: "stills", args: again(args, { Shots: times, Length: last + 5 }, last) }], { limit: 70, side: 1 });
  const shots = result.facts.filter((row) => row.kind === "shot");
  if (shots.length === 0) return { pictures: [], broken: result.broken ?? (result.failure || "the stage noted nothing") };
  const scene = await getScene(ctx, ctx.project.place, join(ctx.project.path("out", "play"), "ground", "scene")), pictures = [];
  for (const [i, one] of moments.entries()) {
    const shot = shots.find((row) => Math.abs(row.at - one.at) < 0.02);
    if (shot) pictures.push({ file: await drawShot(ctx, scene, shot, `${one.name ?? `still-${i + 1}`}.png`, { quality }), words: one.words, at: one.at });
  }
  return { pictures };
}
