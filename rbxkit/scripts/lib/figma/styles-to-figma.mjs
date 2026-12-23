// The styles of the kit become Figma variables. The way back is stylesOf in figma-to-kit.mjs.
// The command is rbx figma styles. toVariables: the file the small plugin of the kit reads; toScript: the same as one script for the
// tool use_figma of the Figma MCP server; toPost: body for POST /v1/files/KEY/variables (only full members of an Enterprise plan).
// Each style becomes a collection "RBXKit / <id>" with one mode, because the number of modes per collection depends on the plan of the file.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const GROUP = { colors: "color", fonts: "font" }, LEAVE = new Set(["id", "title", "say"]);
const HEX = /^#[0-9A-F]{6}$/i, rgb = (h) => ({ r: parseInt(h.slice(1, 3), 16) / 255, g: parseInt(h.slice(3, 5), 16) / 255, b: parseInt(h.slice(5, 7), 16) / 255, a: 1 });
// [name, type, value] for every value of a style: color/main, font/title/family, shape/corner, rarity/1
export function flat(style) {
  const out = [], walk = (v, path) => {
    if (Array.isArray(v)) return v.forEach((x, i) => walk(x, [...path, i + 1])); if (v && typeof v === "object") return Object.entries(v).forEach(([k, x]) => walk(x, [...path, k]));
    const name = path.join("/"); out.push(typeof v === "number" ? [name, "FLOAT", v] : typeof v === "boolean" ? [name, "BOOLEAN", v] : HEX.test(v) ? [name, "COLOR", rgb(v)] : [name, "STRING", String(v)]);
  };
  for (const [k, v] of Object.entries(style)) if (!LEAVE.has(k)) walk(v, [GROUP[k] ?? k]); return out;
}
export function readStyles(folder) { const out = {}; for (const d of readdirSync(folder).sort()) { const f = join(folder, d, "ui.json"); if (existsSync(f)) out[d] = JSON.parse(readFileSync(f, "utf8")); } if (!Object.keys(out).length) throw new Error(`No styles/<id>/ui.json below ${folder}.`); return out; }
// the shape GET /v1/files/KEY/variables/local answers with
export function toVariables(styles) {
  const variables = {}, variableCollections = {}; for (const [id, style] of Object.entries(styles)) { const cid = `VariableCollectionId:${id}`, mode = `${id}:0`, ids = []; for (const [name, resolvedType, value] of flat(style)) { const vid = `VariableID:${id}/${name}`; ids.push(vid); variables[vid] = { id: vid, name, variableCollectionId: cid, resolvedType, valuesByMode: { [mode]: value } }; } variableCollections[cid] = { id: cid, name: `RBXKit / ${id}`, defaultModeId: mode, modes: [{ modeId: mode, name: id }], variableIds: ids }; }
  return { status: 200, error: false, meta: { variables, variableCollections } };
}
export function toPost(json) {
  const { variables, variableCollections } = json.meta; return {
    variableCollections: Object.values(variableCollections).map((c) => ({ action: "CREATE", id: c.id, name: c.name, initialModeId: c.defaultModeId })), variableModes: Object.values(variableCollections).map((c) => ({ action: "UPDATE", id: c.defaultModeId, name: c.modes[0].name, variableCollectionId: c.id })),
    variables: Object.values(variables).map((v) => ({ action: "CREATE", id: v.id, name: v.name, variableCollectionId: v.variableCollectionId, resolvedType: v.resolvedType })), variableModeValues: Object.values(variables).flatMap((v) => Object.entries(v.valuesByMode).map(([modeId, value]) => ({ variableId: v.id, modeId, value }))) };
}
// runs inside Figma, in the plugin and through use_figma. Finds what is there already and only changes values, so links in designs stay.
export async function bring(figma, json) {
  const { variables, variableCollections } = json.meta, sets = await figma.variables.getLocalVariableCollectionsAsync(), old = await figma.variables.getLocalVariablesAsync(); let made = 0, changed = 0;
  for (const c of Object.values(variableCollections)) {
    const set = sets.find((s) => s.name === c.name) ?? figma.variables.createVariableCollection(c.name), mode = set.modes[0].modeId; set.renameMode(mode, c.modes[0].name);
    for (const v of Object.values(variables)) { if (v.variableCollectionId !== c.id) continue; let w = old.find((o) => o.variableCollectionId === set.id && o.name === v.name && o.resolvedType === v.resolvedType); if (w) changed++; else { w = figma.variables.createVariable(v.name, set, v.resolvedType); made++; } w.setValueForMode(mode, Object.values(v.valuesByMode)[0]); }
  }
  return { made, changed };
}
export const toScript = (json) => `const json = ${JSON.stringify(json)};\n${bring.toString()}\nreturn await bring(figma, json);\n`;
