// Looks a name of the engine up, so that nobody has to remember one:   rbx check --about ParticleEmitter.Rate
//   about(api, "Part")  "Part.Color"  "Humanoid:MoveTo"  "Enum.Material"  "Color"      gives { found, lines, near }
const KINDS = { P: "property", F: "method", E: "event", C: "callback" };
const list = (names) => names.join(", ");

// float 5 -> "float, 5 when nobody sets it"; Emit(int) -> "Emit(int)"
function shape(member) {
  if (member.kind === "P") return `${member.name}: ${member.type}${member.value !== "" ? ` = ${member.value}` : ""}`;
  const [args, back] = member.type.split("->"), plain = args.split(",").filter(Boolean).join(", ");
  return `${member.name}(${plain})${back && back !== "null" && back !== "void" ? ` gives ${back}` : ""}`;
}

function notes(member) {
  const has = (mark) => member.marks.includes(mark), said = [];
  if (has("d")) said.push(`old${member.better ? `, the new name is ${member.better}` : ""}`);
  if (has("r")) said.push("read only");
  if (has("k") || (has("n") && member.kind === "P")) said.push("no script may write it: set it in the project file or the world script");
  else if (has("w") && !has("r")) said.push("only plugins may write it");
  if (has("v")) said.push("no script of a game may read it");
  if (member.kind === "P" && has("x") && !has("r") && !has("w")) said.push("never read from a file: set it from a script");
  if (has("y")) said.push("waits for an answer, wrap it in pcall when it asks a server");
  return said;
}

const line = (member) => { const more = notes(member); return `${shape(member)}${more.length ? `   (${more.join("; ")})` : ""}`; };

// old names, and what only the engine and plugins touch
const hidden = (member) => member.marks.includes("d") || (member.marks.includes("v") && member.marks.includes("w") && !member.marks.includes("k"));

function ofClass(api, cls) {
  const marks = api.marks(cls), chain = api.chain(cls).slice(1), own = [...api.own(cls).values()], out = [];
  const what = [marks.includes("s") ? `a service: game:GetService("${cls}")` : marks.includes("c") ? "cannot be made with Instance.new" : `made with Instance.new("${cls}")`, marks.includes("d") ? `old${api.better(cls) ? `, the new one is ${api.better(cls)}` : ", not for new games"}` : ""].filter(Boolean);
  out.push(`${cls}: ${what.join("; ")}.`);
  for (const kind of ["P", "F", "E", "C"]) {
    const mine = own.filter((member) => member.kind === kind && !hidden(member));
    if (mine.length) out.push(`${KINDS[kind][0].toUpperCase()}${KINDS[kind].slice(1).replace(/y$/, "ie")}s:`, ...mine.map((member) => `  ${line(member)}`));
  }
  for (const above of chain) {
    const names = [...api.own(above).values()].filter((member) => !hidden(member) && !(member.marks.includes("n") && !member.marks.includes("k"))).map((member) => member.name);
    if (names.length) out.push(`Also everything of ${above}: ${list(names)}.`);
  }
  return out;
}

export function about(api, word) {
  const text = String(word).trim().replace(/^game[.:]/, "").replace(/\(.*$/, "");
  const asEnum = /^(?:Enum\.)?(\w+)(?:\.(\w+))?$/.exec(text), [first, second] = text.split(/[.:]/);
  if ((/^Enum\./.test(text) || !api.has(first)) && asEnum && api.enums[asEnum[1]]) {
    const [, name, item] = asEnum, items = Object.keys(api.enums[name]);
    if (!item || item in api.enums[name]) return { found: true, near: null, lines: item ? [`Enum.${name}.${item} exists; its number is ${api.enums[name][item]}.`] : [`Enum.${name}: ${list(items)}.`] };
    const near = api.near(item, items);
    return { found: false, near, lines: [`Enum.${name} has no "${item}"${near ? `; "${near}" is meant` : ""}.`, `It has: ${list(items)}.`] };
  }
  if (api.has(first)) {
    if (!second) return { found: true, near: null, lines: ofClass(api, first) };
    const member = api.member(first, second);
    if (member) return { found: true, near: null, lines: [`${first} has the ${KINDS[member.kind]} ${line(member)}${member.owner === first ? "" : `, from ${member.owner}`}.`] };
    const near = api.near(second, api.chain(first).flatMap((cls) => [...api.own(cls).keys()]));
    return { found: false, near, lines: [`${first} has no "${second}"${near ? `; "${near}" is meant` : ""}.`, ...(near ? about(api, `${first}.${near}`).lines : [])] };
  }
  if (!second) {
    // a word without its class: who has it?
    const owners = Object.keys(api.raw).flatMap((cls) => { const member = api.own(cls).get(first); return member ? [[cls, member]] : []; });
    if (owners.length) return { found: true, near: null, lines: [`"${first}" is no class. ${owners.length === 1 ? "One class has it" : `${owners.length} classes have it`}:`, ...owners.slice(0, 12).map(([cls, member]) => `  ${cls}, ${KINDS[member.kind]} ${line(member)}`), ...(owners.length > 12 ? [`  and ${owners.length - 12} more.`] : [])] };
  }
  const near = api.near(first, [...Object.keys(api.raw), ...Object.keys(api.enumText)]);
  return { found: false, near, lines: [`The engine knows no "${first}"${near ? `; "${near}" is meant` : ""}.`] };
}
