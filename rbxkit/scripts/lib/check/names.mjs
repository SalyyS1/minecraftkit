// Do the names in a place help somebody who opens it, or do they read like the output of a program?
//   namesLikeAGenerator(scene)      a scene of place/scene.mjs, or a list of { name, cls, path }
//   gives [{ kind, say, do, path, count }]      sentences; nothing for a place that reads well
// The lines are drawn from finished places of Roblox and open levels of others (references/names.md has the numbers).
// It judges only how easily somebody finds his way, never who made a thing.
const percent = (a, b) => (b > 0 ? (100 * a) / b : 0);
const PARTS = new Set(["Part", "WedgePart", "CornerWedgePart", "TrussPart"]);
const SHAPES = new Set([...PARTS, "MeshPart", "UnionOperation", "Model", "Folder"]);
// "Smooth Block Model" is what Studio called a new part long ago
const DEFAULT = /^(Part|Smooth Block Model|Wedge|CornerWedge|Truss|MeshPart|Union|Model|Folder|Block|Ball|Sphere|Cylinder|WedgePart|CornerWedgePart|TrussPart|UnionOperation)$/;

// AwningEdge_3, TrimNorth, seg_04: nobody types that for a board
const ODD = /[a-z]_\d+$|[a-z]_?0\d+$|^(seg|elem|piece|obj)[_\d]|^([A-Z][a-z]+)+(North|South|East|West|Edge|Cap|Trim|Rim|Band|Strip|Slab|Seg|Segment)(_?\d+)?$/;
const ROW = /^(\w+)_(\d+)$/;
// words of programmers; a person says what the thing is
const TECHNICAL = /^(geometry|geom|primitive|segment|seg|element|elem|instance|placeholder|generated|procedural|entity|obj|object|component|node|vertex|chunk|container|wrapper|temp|tmp)\d*$/i;
// the prefix of a kit, and the names its colours have in a style file
const KIT = /^(Kit|RBXKit|Rbx)[A-Z_]|^accent[ _]?\d*$|^(primary|secondary|tertiary|neutral)[ _]?\d+$/;
export const LIMITS = { least: 300, plain: 10, odd: 3, oddNames: 5, series: 12, prefix: 60, prefixNames: 20, technical: 15, kit: 5 };

const words = (name) => name.replace(/([a-z\d])([A-Z])/g, "$1 $2").split(/[ _-]+/).filter(Boolean);
const some = (list, n = 3) => list.slice(0, n).map((name) => `"${name}"`).join(", ");

export function namesLikeAGenerator(given, limits = {}) {
  const line = { ...LIMITS, ...limits }, out = [], own = new Map(), series = new Map(), starts = new Map();
  const list = (Array.isArray(given) ? given : listOf(given)).filter((one) => SHAPES.has(one.cls) && one.name !== "Baseplate");
  for (const one of list) if (!DEFAULT.test(one.name)) { const same = own.get(one.name); if (same) same.push(one); else own.set(one.name, [one]); }

  // 1. Plank_1, Plank_2 ... Plank_40: copies get a number only when a script counts them
  for (const [name, all] of own) {
    const row = ROW.exec(name);
    if (row) series.set(row[1], [...(series.get(row[1]) ?? []), { name, n: Number(row[2]), path: all[0].path }]);
  }
  for (const members of series.values()) members.sort((a, b) => a.n - b.n);
  const rows = [...series].filter(([, members]) => members.length >= line.series && members.at(-1).n - members[0].n < members.length * 2).sort((a, b) => b[1].length - a[1].length);
  if (rows.length) {
    const [[base, members]] = rows, more = rows.length - 1;
    out.push({ kind: "series", path: members[0].path, count: rows.reduce((sum, [, all]) => sum + all.length, 0), say: `${members.length} things are numbered in a row, "${members[0].name}" to "${members.at(-1).name}"${more ? `, and ${more} more ${more === 1 ? "row" : "rows"} like it` : ""}, which no person types.`, do: `Give copies the same name, "${base}", in one folder. Number them only when somebody needs the order, and without an underscore: ${base}1, ${base}2.` });
  }

  // 2. plain parts: most of them simply stay Part
  const parts = list.filter((one) => PARTS.has(one.cls)), plain = parts.filter((one) => DEFAULT.test(one.name)).length;
  const told = new Set(rows.flatMap(([, members]) => members.map((one) => one.name))), odd = parts.filter((one) => !told.has(one.name) && !DEFAULT.test(one.name) && ODD.test(one.name));
  if (parts.length >= line.least) {
    if (percent(odd.length, parts.length) > line.odd && new Set(odd.map((one) => one.name)).size >= line.oddNames) // many copies of one odd name are a person's habit
       out.push({ kind: "odd", path: odd[0].path, count: odd.length, say: `${odd.length} of ${parts.length} plain parts have names like "${odd[0].name}", which no person types.` });
    else if (!rows.length && percent(plain, parts.length) < line.plain) out.push({ kind: "named", say: `${plain ? `Only ${plain}` : "None"} of ${parts.length} plain parts ${plain > 1 ? "keep" : "keeps"} the name Part; in most finished games 30 to 100 of 100 do.` });
  }

  // 3. everything begins with the same word and an underscore
  for (const name of own.keys()) { const first = /^([A-Za-z]+)_./.exec(name)?.[1]; if (first) starts.set(first, [...(starts.get(first) ?? []), name]); }
  const [first, names] = [...starts].sort((a, b) => b[1].length - a[1].length)[0] ?? ["", []];
  if (own.size >= line.prefixNames && !rows.some(([base]) => base === first || base.startsWith(`${first}_`)) && percent(names.length, own.size) > line.prefix) out.push({ kind: "prefix", path: own.get(names[0])[0].path, count: names.length, say: `${names.length} of ${own.size} names begin with "${first}_", for example ${some(names)}.`, do: `Put these things into a folder called ${words(first).join(" ")} and leave the prefix away.` });

  // 4. words of programmers
  const technical = [...own.keys()].filter((name) => words(name).some((word) => TECHNICAL.test(word)));
  if (technical.length >= 3 && percent(technical.length, own.size) > line.technical) out.push({ kind: "technical", path: own.get(technical[0])[0].path, count: technical.length, say: `${technical.length} of ${own.size} names use words of programmers, for example ${some(technical)}.`, do: "Say what the thing is: Roof, Window, Old Well. Things nobody looks for stay Part or Model." });

  // 5. words of a kit
  const kit = [...own.keys()].filter((name) => KIT.test(name) || KIT.test(name.toLowerCase())), uses = kit.reduce((sum, name) => sum + own.get(name).length, 0);
  if (uses >= line.kit) out.push({ kind: "kit", path: own.get(kit[0])[0].path, count: uses, say: `${uses} things carry a word of the tools in place of a name: ${some(kit)}.`, do: "Name the thing itself, not its colour in the style or the kit that made it." });
  return out;
}

// The parts of a scene, and the models and folders around them, each once.
function listOf(scene) {
  const seen = new Set(), out = [];
  for (const part of scene.parts ?? []) {
    out.push({ name: part.n, cls: part.cls, path: part.thing ? part.thing.path() : part.path });
    for (let at = part.thing?.parent; at && !seen.has(at); at = at.parent) { seen.add(at); out.push({ name: at.name, cls: at.cls, path: at.path() }); }
  }
  return out;
}
