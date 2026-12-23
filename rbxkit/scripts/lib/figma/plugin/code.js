// RBXKit bridge. Runs inside Figma, sends nothing anywhere: the files go to the download folder.
async function bring(figma, json) {
  const { variables, variableCollections } = json.meta, sets = await figma.variables.getLocalVariableCollectionsAsync(), old = await figma.variables.getLocalVariablesAsync(); let made = 0, changed = 0;
  for (const c of Object.values(variableCollections)) {
    const set = sets.find((s) => s.name === c.name) ?? figma.variables.createVariableCollection(c.name), mode = set.modes[0].modeId; set.renameMode(mode, c.modes[0].name);
    for (const v of Object.values(variables)) { if (v.variableCollectionId !== c.id) continue; let w = old.find((o) => o.variableCollectionId === set.id && o.name === v.name && o.resolvedType === v.resolvedType); if (w) changed++; else { w = figma.variables.createVariable(v.name, set, v.resolvedType); made++; } w.setValueForMode(mode, Object.values(v.valuesByMode)[0]); }
  }
  return { made, changed };
}
const DRAWN = ["VECTOR", "BOOLEAN_OPERATION", "STAR", "POLYGON", "TEXT_PATH"];
const drawn = (n) => DRAWN.includes(n.type) || /#picture\b/i.test(n.name) || n.isMask || (n.type === "ELLIPSE" && Math.abs(n.width - n.height) > 0.04 * Math.max(n.width, n.height));
const icon = (n) => "children" in n && n.width <= 256 && n.height <= 256 && !n.findOne((c) => c.type === "TEXT" || /#\w/.test(c.name)) && !!n.findOne((c) => DRAWN.includes(c.type));

async function save() {
  const top = figma.currentPage.selection[0];
  if (!top || !("children" in top)) { figma.closePlugin("Click the frame of your screen first, then start the plugin again."); return; }
  const json = await top.exportAsync({ format: "JSON_REST_V1" }), variables = {}, files = [];
  for (const v of await figma.variables.getLocalVariablesAsync()) variables[v.id] = { id: v.id, name: v.name, resolvedType: v.resolvedType };
  json["rbx:variables"] = variables;
  const seen = {}, look = async (n) => {
    if (n.visible === false) return;
    if (drawn(n) || (n !== top && icon(n))) { files.push({ kind: "layer", id: n.id, name: n.name, bytes: await n.exportAsync({ format: "PNG", constraint: { type: "SCALE", value: Math.min(2, 1024 / Math.max(n.width, n.height)) } }) }); return; }
    if ("fills" in n && Array.isArray(n.fills)) for (const p of n.fills) if (p.type === "IMAGE" && p.imageHash && !seen[p.imageHash]) { seen[p.imageHash] = true; const image = figma.getImageByHash(p.imageHash); if (image) { const size = await image.getSizeAsync(); files.push({ kind: "fill", id: p.imageHash, name: n.name, w: size.width, h: size.height, bytes: await image.getBytesAsync() }); } }
    if ("children" in n) for (const c of n.children) await look(c);
  };
  await look(top);
  figma.showUI(__html__, { width: 360, height: 260 }); listen();
  figma.ui.postMessage({ kind: "save", name: top.name.replace(/\s*#.*$/, ""), json, files });
}
const listen = () => { figma.ui.onmessage = async (m) => {
  if (m.kind === "styles") { try { const r = await bring(figma, m.json); figma.closePlugin(`${r.made} variables made, ${r.changed} brought up to date.`); } catch (e) { figma.notify(String(e.message || e), { error: true }); } }
  if (m.kind === "done") figma.closePlugin("Saved. Give the file to your assistant.");
}; };
if (figma.command === "bring") { figma.showUI(__html__, { width: 360, height: 200 }); listen(); figma.ui.postMessage({ kind: "bring" }); } else save().catch((e) => figma.closePlugin(String(e.message || e)));
