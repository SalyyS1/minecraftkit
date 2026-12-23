// One plain list of what is on a screen, whoever laid it out: r-interface (nodesOf) or our own stage.luau (which writes it itself).
// A node: { id, parent, name, class, path, gui, layer, x, y, w, h, clip: [x, y, w, h] | null, shown, order, turn, button, ground: { rgb, alpha } | null,
//   gradient: { colors, clear, turn, scale, kind, tile, offset } | null, corner, strokes: [{ rgb, wide, alpha, words }], text: { words, px, w, h, lines, rgb, alpha, room: [w, h], scaled, wrapped, cut } | null, image, scroll, border }
// All numbers are points of the screen with (0, 0) at its upper left corner. order: later is on top.
const BUTTONS = new Set(["TextButton", "ImageButton", "TextBox"]);
const ROBLOX = /^(TopBarApp|PlayerList|ProximityPrompts|RInterfaceStory)$/;

// One gradient in the words of measure.mjs: colors [[time, r, g, b]], clear [[time, transparency]], turn in degrees.
function fade(gradient) {
  if (!gradient) return null;
  const list = (value) => (Array.isArray(value) ? value : Object.values(value ?? {}));
  return { colors: list(gradient.color), clear: list(gradient.transparency), turn: gradient.rotation ?? 0, scale: gradient.scale ?? 1, kind: gradient.type ?? "Linear", tile: gradient.tileMode ?? gradient.tile ?? "Clamp", offset: list(gradient.offset) };
}

export function nodesOf(scene) {
  const dpi = scene.viewport.scale, all = Object.values(scene.nodes), byId = new Map(all.map((node) => [node.id, node]));
  const layers = Object.values(scene.layers ?? {}), place = new Map(layers.map((layer, i) => [layer.root, i]));
  // the order of painting: siblings by ZIndex, then as they came
  const kids = new Map(), painted = new Map();
  for (const node of all) if (node.parent !== undefined && byId.has(node.parent)) kids.set(node.parent, [...(kids.get(node.parent) ?? []), node]);
  let turn = 0;
  const paint = (node) => { painted.set(node.id, turn++); for (const kid of (kids.get(node.id) ?? []).map((kid, i) => [kid, i]).sort((a, b) => (a[0].zIndex ?? 1) - (b[0].zIndex ?? 1) || a[1] - b[1])) paint(kid[0]); };
  for (const node of all) if (node.parent === undefined || !byId.has(node.parent)) paint(node);
  const nodes = [];
  for (const node of all) {
    let shown = node.visible !== false && !node.culled, root = node;
    while (root.parent !== undefined && byId.has(root.parent)) { root = byId.get(root.parent); if (root.visible === false || root.enabled === false) shown = false; }
    if (ROBLOX.test(root.name)) continue;
    const [x, y, w, h] = node.rect ?? [0, 0, 0, 0];
    const text = node.text, words = node.props?.text ?? "", lines = Object.values(text?.lines ?? {}), glyph = Object.values(lines[0]?.glyphs ?? {})[0], drawn = glyph ? Object.values(scene.fonts ?? {})[glyph[0]]?.family : null;
    const strokes = Object.values(node.strokes ?? {}).map((line) => ({ rgb: line.color, wide: line.thickness, alpha: 1 - line.transparency, words: line.mode === "Contextual" && Boolean(text), at: line.position }));
    nodes.push({
      id: node.id, parent: node.parent, name: node.name, class: node.class, path: node.path.replace(/^Players\.[^.]+\.PlayerGui\./, ""), gui: root.name, layer: place.get(root.id) ?? 0, x, y, w, h,
      clip: node.clip ?? null, shown, order: (place.get(root.id) ?? 0) * 1e5 + painted.get(node.id), turn: node.rotation ?? 0, button: BUTTONS.has(node.class),
      ground: node.bg ? { rgb: node.bg.color, alpha: 1 - node.bg.transparency } : null, gradient: fade(node.gradient), corner: node.corner ?? 0, strokes,
      text: text && words !== "" ? {
        words, px: text.size / dpi, w: text.width / dpi, h: text.height / dpi, lines: lines.length, rgb: text.color, alpha: 1 - text.transparency, room: [text.content[2] / dpi, text.content[3] / dpi],
        scaled: Boolean(node.props?.textScaled), wrapped: Boolean(node.props?.textWrapped), cut: false, dots: Boolean(node.props?.linesDropped) || Boolean(text.truncated), font: node.props?.font ?? (drawn ? drawn.split("/").at(-1).replace(".json", "") : null), x: Math.min(...lines.map((line) => line.x / dpi)), y: Math.min(...lines.map((line) => line.top / dpi)),
      } : null,
      image: node.image ? true : false, scroll: node.scroll ? node.scroll.canvas : node.class === "ScrollingFrame" ? [w, h] : null, border: node.border && !(node.bg?.transparency >= 1) ? node.border.size : 0,
    });
  }
  return nodes;
}
