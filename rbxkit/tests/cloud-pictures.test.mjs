// The pictures of the store page: planned from the world, people inside of the picture, readable when small. Small and quick on purpose.
import assert from "node:assert/strict";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { Cast, LOOKS, POSES } from "../scripts/lib/cloud/figure.mjs";
import { alike, cut, grey, judge, small, takeShot } from "../scripts/lib/cloud/pictures.mjs";
import { Planner, planShots } from "../scripts/lib/cloud/shots.mjs";
import { png, readPng } from "../scripts/lib/look/files.mjs";
import { rbx, smallProject, withRoblox } from "./cloud-lib.mjs";

const flat = [1, 0, 0, 0, 1, 0, 0, 0, 1];
// A field with a tower, a start, three coins and a wall: enough to plan every picture.
function world(time = 14.5) {
  const parts = [], part = (n, s, at, rgb, more = {}) => parts.push(Object.assign({ id: parts.length + 1, n, path: `World/${n}`, cls: "Part", k: "block", s, c: [...at, ...flat], rgb, m: "SmoothPlastic", t: 0, r: 0, sh: true, anchored: true, collide: true, tags: [], attr: {} }, more));
  part("Field", [300, 4, 300], [0, -2, 0], [0.42, 0.66, 0.3]);
  part("Tower", [14, 34, 14], [0, 17, -40], [0.85, 0.42, 0.3], { tags: ["Landmark"] });
  part("Roof", [18, 6, 18], [0, 37, -40], [0.25, 0.4, 0.62], { tags: ["Landmark"] });
  part("Start", [8, 1, 8], [0, 0.5, 40], [0.8, 0.8, 0.8], { cls: "SpawnLocation", tags: ["Spawn"] });
  for (const [x, z] of [[-18, 6], [4, 0], [22, 12]]) part("Coin", [0.5, 2.4, 2.4], [x, 3.4, z], [0.98, 0.78, 0.16], { k: "cylinder", tags: ["Coin"], collide: false });
  part("Wall", [40, 16, 2], [60, 8, 0], [0.6, 0.6, 0.62]);
  return { format: "rbxkit-scene", version: 1, parts, groups: [], lights: [], emit: [], beam: [], text: [], decal: [], prompt: [], terrain: null, voxels: null, lighting: { time, latitude: 20, brightness: 2.5, ambient: [0.3, 0.3, 0.34], outdoor: [0.5, 0.5, 0.54], shadows: true, softness: 0.2 } };
}

test("five pictures are planned in any world with a landmark, and nobody stands in a wall or in the air", () => {
  const scene = world(), plan = planShots(scene, null, { promises: { place: "Here I want to be." } }), planner = new Planner(scene, null);
  assert.deepEqual(plan.shots.map((shot) => shot.id), ["place", "action", "friends", "reward", "icon"]);
  assert.equal(plan.shots[0].promise, "Here I want to be.");
  for (const shot of plan.shots.filter((one) => !one.stage)) {
    assert.ok(shot.eye[1] > 1, `${shot.id}: the camera is above the ground`);
    assert.ok(shot.people.length > 0, `${shot.id}: somebody is in it`);
    for (const one of shot.people) {
      assert.ok(Math.abs(one.at[1] - (planner.ground(one.at[0], one.at[2]) ?? 99)) < 0.3, `${shot.id}: feet on the ground`);
      const [x, y] = planner.seenAt(shot.eye, shot.look, shot.fov, [one.at[0], one.at[1] + 4.8, one.at[2]]);
      assert.ok(x > 0.05 && x < 0.95 && y > 0.03 && y < 0.85, `${shot.id}: the head lies in the picture (${x.toFixed(2)}, ${y.toFixed(2)})`);
      assert.ok(planner.free(shot.eye, [one.at[0], one.at[1] + 4.6, one.at[2]]), `${shot.id}: nothing stands in front of the face`);
    }
  }
  assert.equal(plan.shots.find((shot) => shot.id === "friends").people.length, 3);
  assert.equal(plan.shots.at(-1).people[0].hold.tag, "Coin");
});

test("a world with nothing in it still gives an icon, and no crash", () => {
  const scene = world();
  scene.parts = scene.parts.slice(0, 1);
  const plan = planShots(scene, null);
  assert.equal(plan.shots.at(-1).id, "icon");
  assert.equal(plan.shots.at(-1).people[0].hold, undefined);
});

test("every pose keeps the figure above the ground and gives a face that looks forward", () => {
  for (const pose of Object.keys(POSES)) for (const look of [Object.keys(LOOKS)[0], "leaf"]) {
    const scene = { parts: [], decal: [] }, cast = new Cast(scene), one = cast.person({ at: [0, 0, 0], turn: 0, pose, look, face: "laugh" });
    const low = Math.min(...scene.parts.map((p) => p.c[1] - (Math.abs(p.c[6]) * p.s[0] + Math.abs(p.c[7]) * p.s[1] + Math.abs(p.c[8]) * p.s[2]) / 2));
    assert.ok(low > (pose === "sit" ? -2 : -0.45), `${pose}: ${low.toFixed(2)}`);
    assert.ok(one.head[1] > 2.5, pose);
    assert.ok(scene.parts.every((p) => p.c.every(Number.isFinite) && p.s.every((v) => v > 0)), pose);
  }
});

test("the icon is cut out, stands on a quiet ground and can be read at 150 pixels", async () => {
  const scene = world(), shot = planShots(scene, null).shots.at(-1), before = scene.parts.length, { picture, people } = await takeShot(scene, shot, { w: 192, quality: "quick", threads: 1 });
  assert.deepEqual([picture.w, picture.h, scene.parts.length], [192, 192, before]);
  const { rows, numbers } = judge(picture, shot, people);
  assert.ok(numbers.share > 0.25 && numbers.share < 0.8, `share ${numbers.share}`);
  assert.deepEqual(rows.filter((row) => row.state === "bad"), []);
  assert.ok(numbers.edge > 0.07, `edge ${numbers.edge}`);
});

test("a night picture gets light, and the judge finds a dark, an empty and a flat picture", async () => {
  const scene = world(22), shot = planShots(scene, null).shots.find((one) => one.id === "friends"), { picture, people, exposure } = await takeShot(scene, shot, { w: 192, h: 108, quality: "quick", threads: 1 });
  assert.ok(exposure >= -0.8 && exposure <= 2.4);
  assert.ok(judge(picture, shot, people, { night: true }).numbers.share > 0.05);
  const even = (value) => ({ w: 192, h: 108, rgb: new Uint8Array(192 * 108 * 3).fill(value), mask: new Uint8Array(192 * 108) });
  const names = (picture_) => judge(picture_, { id: "place" }, []).rows.filter((row) => row.state !== "ok").map((row) => row.name);
  assert.deepEqual(names(even(8)), ["light", "depth", "people"]);
  assert.ok(names(even(120)).includes("depth"));
});

test("small helpers: shrinking, grey, cutting to shape, and how alike two pictures are", () => {
  const image = { w: 40, h: 20, rgb: new Uint8Array(2400).map((_, i) => (i % 3 === 0 ? 200 : 40)) };
  assert.deepEqual([...small(image, 4, 2).rgb.slice(0, 3)], [200, 40, 40]);
  assert.equal(new Set(grey(image).rgb).size, 1);
  const part = cut(image, 512, 512);
  assert.deepEqual([part.w, part.h, Math.round(part.lost * 100)], [20, 20, 50]);
  assert.equal(alike(image, image), 0);
});

test("a picture from Studio is cut to 16:9, made smaller, and a file that is no PNG gets a clear sentence", async (t) => {
  const project = smallProject(t);
  await withRoblox(t, project);
  writeFileSync(join(project.root, "shot.png"), png({ w: 2000, h: 1300, rgb: new Uint8Array(2000 * 1300 * 3).map((_, i) => (i >> 9) & 255) }));
  const end = await rbx(project, "ship", "pictures", "--from", "shot.png", "--as", "action");
  assert.equal(end.code, 0, end.all);
  const made = readPng(readFileSync(join(project.root, "release/pictures/action.png")));
  assert.deepEqual([made.w, made.h], [1920, 1080]);
  assert.match(end.said, /% at the edges were cut off/);
  project.put("bad.png", "text");
  assert.match((await rbx(project, "ship", "pictures", "--from", "bad.png")).error, /cannot be read/);
  assert.equal(existsSync(join(project.root, "release/pictures/place.png")), false);
});
