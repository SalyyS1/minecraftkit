// The check for names: each habit of a generator is found and told in a sentence, and the habits of people are left in peace.
import assert from "node:assert/strict";
import { test } from "node:test";
import { namesLikeAGenerator } from "../scripts/lib/check/names.mjs";
import { finding } from "../scripts/lib/check/rules.mjs";
import { check } from "./check-lib.mjs";

const many = (n, name, cls = "Part") => Array.from({ length: n }, (_, i) => ({ name: typeof name === "function" ? name(i) : name, cls, path: `World.Props.${typeof name === "function" ? name(i) : name}` }));
const kinds = (list) => namesLikeAGenerator(list).map((one) => one.kind);
const WORDS = ["Roof", "Door", "Window", "Well", "Fence", "Lantern", "Bridge", "Barrel", "Crate", "Bench", "Boat", "Anchor", "Bell", "Oven", "Shelf", "Ladder", "Statue", "Tower", "Bush", "Path", "Gate", "Sign", "Chair", "Table"];
// a village as people build it: boards stay Part, copies share a name, a few words for what somebody looks for
const village = [...many(240, "Part"), ...many(60, "Wedge", "WedgePart"), ...many(80, "Leaves"), ...many(40, "Trunk"), ...many(30, "Tree", "Model"), ...WORDS.flatMap((word) => many(3, word, "Model")), ...many(4, (i) => `Checkpoint${i + 1}`)];

const HABITS = {
  series: many(40, (i) => `Plank_${i}`),
  odd: many(40, (i) => `${WORDS[i % 24]}Trim${["North", "South", "East", "West"][i % 4]}`),
  prefix: many(120, (i) => `Harbour_${WORDS[i % 24]}${"ABCDE"[i % 5]}`, "Model"),
  technical: ["RoofGeometry", "WallSegment", "TreeInstance", "LampContainer", "FenceElement", "RockObject", "DoorComponent"].flatMap((name) => many(2, name, "Model")),
  kit: many(9, (i) => (i % 2 ? "Accent2" : "KitFigures")),
};

test("a village built by hand gets no finding", () => assert.deepEqual(namesLikeAGenerator(village), []));

for (const [kind, planted] of Object.entries(HABITS)) test(`${kind}: found, once, in a whole sentence`, () => {
  const found = namesLikeAGenerator([...village, ...planted]);
  assert.deepEqual(found.map((one) => one.kind), [kind]);
  assert.match(found[0].say, /^\d.*"\w+.*\.$/);
  assert.ok(found[0].path && found[0].count >= 5);
  const told = finding("invented-names", found[0]);
  assert.ok(told.do.endsWith(".") && told.why.endsWith("."));
  assert.doesNotMatch(`${told.say} ${told.do}`, /undefined|NaN/);
});

test("named: every board has a word of its own", () => {
  const all = village.map((one) => (one.name === "Part" || one.name === "Wedge" ? { ...one, name: "Board" } : one));
  assert.deepEqual(kinds(all), ["named"]);
  assert.match(namesLikeAGenerator(all)[0].say, /^None of \d+ plain parts keeps the name Part;/);
});

test("small things, numbers people type and copies of one name are no fault", () => {
  assert.deepEqual(kinds(many(50, "Board")), [], "a small model may name each part");
  assert.deepEqual(kinds([...village, ...many(30, (i) => `Stage${i + 1}`, "Model")]), [], "stages have an order");
  assert.deepEqual(kinds([...village, ...many(150, "fence_15")]), [], "one name, many copies");
  assert.deepEqual(kinds([...village, ...many(4, (i) => `Tree_${i}`, "Model")]), [], "four are not a row");
  assert.deepEqual(kinds([...village, ...many(30, "Primary")]), [], "the main part of a door may be called Primary");
  assert.deepEqual(kinds([]), []);
});

test("the models around the parts of a real place are read too, by rbx check", async (t) => {
  const box = (i) => ["Part", { Name: "Part", Anchored: true, Size: [3, 3, 3], CFrame: [i * 6 - 40, 2, -30] }];
  const place = (name) => ({ place: { Workspace: Array.from({ length: 14 }, (_, i) => ["Model", { Name: name(i) }, [box(i)]]) }, only: ["world"] });
  const rows = async (name) => (await check(t, place(name))).filter((one) => one.rule === "invented-names");
  const found = await rows((i) => `House_${i + 1}`);
  assert.equal(found.length, 1);
  assert.match(found[0].say, /14 things are numbered in a row, "House_1" to "House_14"/);
  assert.match(found[0].do, /House1, House2/);
  assert.deepEqual(await rows(() => "House"), []);
});
