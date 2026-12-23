// The check for phones knows how many triangles a mesh of the kit has; a mesh it does not know counts as 1,000.
import assert from "node:assert/strict";
import { test } from "node:test";
import { meshTriangles, phone } from "../scripts/lib/check/phone.mjs";
import { readFileSync } from "node:fs";

test("every mesh of the kit has its own number", () => {
  const list = JSON.parse(readFileSync(new URL("../data/meshes.json", import.meta.url), "utf8")), known = meshTriangles();
  for (const form of Object.values(list.forms)) for (const [id, , n] of form.shapes) assert.equal(known.get(String(id)), n);
  assert.ok(known.size > 400);
});
test("numbers count, whichever word the file uses for the mesh", () => {
  const limits = JSON.parse(readFileSync(new URL("../data/limits.json", import.meta.url), "utf8"));
  const thing = (words) => ({ cls: "MeshPart", kids: [], tags: [], attributes: {}, get: (key) => words[key], top: () => ({ cls: "Workspace" }), path: () => "", name: "Mesh" });
  const place = (words) => { const one = thing(words); return { scene: { parts: [{ k: "mesh", t: 0, m: "Plastic", s: [4, 4, 4], c: [0, 0, 0], thing: one }], emit: [], lights: [] }, place: { things: [one], bytes: 1000 }, limits }; };
  const [id, , n] = JSON.parse(readFileSync(new URL("../data/meshes.json", import.meta.url), "utf8")).forms.fir.shapes[0];
  assert.equal(phone(place({ MeshId: `rbxassetid://${id}` })).numbers.triangles, n);
  assert.equal(phone(place({ MeshContent: `rbxassetid://${id}` })).numbers.triangles, n);
  assert.equal(phone(place({ MeshContent: "rbxassetid://12345678" })).numbers.triangles, 1000);
});
