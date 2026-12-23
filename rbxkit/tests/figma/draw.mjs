// Only for the tests: writes designs as Figma files, in the JSON that Figma's REST interface and exportAsync({ format: "JSON_REST_V1" }) give.
//   const f = figma({ name: "Balloon stand", vars: { ink: "#1B2440" } })
//   f.page([ f.frame("Phone", { w: 888, h: 410 }, [ f.text("Title", "BALLOONS", { font: "LuckiestGuy", size: 34 }) ]) ])      f.json()
// Boxes: x y w h in the parent; w or h may be "hug" or "fill" inside a row or column. pin: "left top" | "right bottom" | "center" | "stretch top" | "scale scale"
// Paint: "#RRGGBB", "#RRGGBBAA", "$token", "$token/60" (percent), { fade: [degrees, c1, c2, …] } (90 = from top to bottom, c = colour or [place, colour]),
//        { glow: [c1, c2, …], at: [x, y], r: [rx, ry] } (parts of the box), { img: "file.png", mode: "FIT" | "FILL" | "TILE" | "STRETCH", scale }
import { basename } from "node:path";
import { faceOf, lineOf, titleOf, width, WEIGHTS, wrap } from "../../scripts/lib/figma/letters.mjs";
// How far capitals and numbers stand off the middle of their line: Luckiest Guy sits high, Patrick Hand low. Designers push it back by eye; here it is counted.
export const off = (font, weight = 400) => { const { m } = faceOf(font, weight); return m ? m.rise - m.cap / 2 - m.line / 2 : 0; };

export function figma({ name, vars = {} }) {
  let n = 1; const id = () => `1:${++n}`, images = {}, used = {}, comps = {}; let pages = [];
  const rgba = (c) => { const v = c.slice(1), q = (i) => parseInt(v.slice(i, i + 2), 16) / 255; return { r: q(0), g: q(2), b: q(4), a: v.length > 6 ? q(6) : 1 }; };
  const color = (c) => { if (c[0] !== "$") return { color: rgba(c) }; const [key, part] = c.slice(1).split("/"); if (!vars[key]) throw new Error(`fig: no variable "${key}"`); used[key] = vars[key]; const v = rgba(vars[key]); if (part) v.a = Number(part) / 100; return { color: v, boundVariables: { color: { type: "VARIABLE_ALIAS", id: `VariableID:${key}` } } }; };
  const stops = (list) => list.map((s, i) => { const [p, c] = Array.isArray(s) ? s : [list.length > 1 ? i / (list.length - 1) : 0, s]; return { position: p, ...color(c) }; });
  const paint = (p, w = 1, h = 1) => {
    if (typeof p === "string") { const c = color(p), a = c.color.a; return { type: "SOLID", blendMode: "NORMAL", ...(a < 1 ? { opacity: a } : {}), ...c, color: { ...c.color, a: 1 } }; }
    if (p.fade) { const a = p.fade[0] * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), own = Math.min(Math.abs(c) > 1e-4 ? w / Math.abs(c) : Infinity, Math.abs(s) > 1e-4 ? h / Math.abs(s) : Infinity) / 2 * (p.scale ?? 1), at = p.at ?? [.5, .5]; return { type: "GRADIENT_LINEAR", blendMode: "NORMAL", gradientHandlePositions: [[-c * own / w, -s * own / h], [c * own / w, s * own / h], [-s * own / w - c * own / w, c * own / h - s * own / h]].map(([x, y]) => ({ x: at[0] + x, y: at[1] + y })), gradientStops: stops(p.fade.slice(1)) }; }
    if (p.glow) { const [x, y] = p.at ?? [.5, .5], [rx, ry] = p.r ?? [.5, .5]; return { type: "GRADIENT_RADIAL", blendMode: "NORMAL", gradientHandlePositions: [{ x, y }, { x: x + rx, y }, { x, y: y + ry }], gradientStops: stops(p.glow) }; }
    if (p.turnaround) { const [x, y] = p.at ?? [.5, .5]; return { type: "GRADIENT_ANGULAR", blendMode: "NORMAL", gradientHandlePositions: [{ x, y }, { x: x + .5, y }, { x, y: y + .5 }], gradientStops: stops(p.turnaround) }; }
    if (p.img) { const ref = p.img; images[ref] = ref; return { type: "IMAGE", blendMode: "NORMAL", scaleMode: p.mode ?? "FIT", imageRef: ref, ...(p.mode === "TILE" ? { scalingFactor: p.scale ?? .5 } : {}), ...(p.alpha !== undefined ? { opacity: p.alpha } : {}), ...(p.tint ? { filters: {}, "rbx:tint": p.tint } : {}) }; }
    throw new Error("fig: paint " + JSON.stringify(p));
  };
  const paints = (v, w, h) => (v === undefined || v === null ? [] : Array.isArray(v) ? v : [v]).map((p) => paint(p, w, h));
  const effects = (o) => [o.shadow].flat().filter(Boolean).map((s) => { const c = color(s.color ?? "#00000066"); return { type: s.inset ? "INNER_SHADOW" : "DROP_SHADOW", visible: true, blendMode: "NORMAL", ...c, offset: { x: s.x ?? 0, y: s.y ?? 0 }, radius: s.blur ?? 0, ...(s.spread ? { spread: s.spread } : {}), ...(s.inset ? {} : { showShadowBehindNode: s.behind ?? false }) }; }).concat(o.blur ? [{ type: "LAYER_BLUR", visible: true, radius: o.blur }] : []);
  const H = { left: "LEFT", right: "RIGHT", center: "CENTER", stretch: "LEFT_RIGHT", scale: "SCALE" }, V = { top: "TOP", bottom: "BOTTOM", center: "CENTER", stretch: "TOP_BOTTOM", scale: "SCALE" };
  const pins = (p = "left top") => { const w = p.split(" "); const a = w.find((k) => H[k]) ?? "left", b = (w.length > 1 && w[0] === a ? w.slice(1) : w).find((k) => V[k]) ?? "top"; return { horizontal: H[a], vertical: V[b] }; };

  const node = (type, title, o, children) => ({ o, children, out: { id: id(), name: title, type } });
  const api = {
    frame: (title, o = {}, children = []) => node(o.component ? "COMPONENT" : "FRAME", title, o, children.flat(9).filter(Boolean)),
    row: (title, o = {}, children = []) => api.frame(title, { dir: "row", w: "hug", h: "hug", ...o }, children.flat(9).filter(Boolean).map((k) => { if (k.out.type !== "TEXT" || k.o.raw || k.o.free) return k; const d = off(k.o.font, k.o.weight) * k.o.size * 2; return Math.abs(d) < .06 * k.o.size ? k : api.frame(k.out.name.replace(/ ?#.*/, "") + " lift", { dir: "col", w: k.o.w === "fill" ? "fill" : "hug", h: "hug", pad: d < 0 ? [-d, 0, 0, 0] : [0, 0, d, 0] }, [k]); })),
    col: (title, o = {}, children = []) => api.frame(title, { dir: "col", w: "hug", h: "hug", ...o }, children),
    group: (title, o = {}, children = []) => node("GROUP", title, o, children.flat(9).filter(Boolean)),
    rect: (title, o) => node("RECTANGLE", title, o), oval: (title, o) => node("ELLIPSE", title, o), shape: (title, type, o) => node(type, title, o),
    img: (title, file, o = {}) => node("RECTANGLE", title, { fill: { img: file, mode: o.mode ?? "FIT", scale: o.scale, alpha: o.alpha, tint: o.tint }, ...o }),
    text: (title, words, o = {}) => { const v = { font: "BuilderSans", weight: 400, size: 16, fill: "#FFFFFF", w: "hug", h: "hug", ...o, words }; if (typeof v.y === "number" && !v.raw && (v.valign ?? "center") === "center") v.y -= off(v.font, v.weight) * v.size; return node("TEXT", title, v); },
    use: (title, component, props, o = {}, children = []) => { comps[component] ??= `9:${Object.keys(comps).length + 1}`; const v = node("INSTANCE", title, o, children.flat(9).filter(Boolean)); v.out.componentId = comps[component]; v.out.componentProperties = Object.fromEntries(Object.entries(props ?? {}).map(([k, x]) => [k, { type: typeof x === "boolean" ? "BOOLEAN" : "TEXT", value: x }])); return v; },
    page: (frames) => { pages = frames.flat(9); }, images, vars,
  };

  function measure(v) {                                                    // own size of a node when it hugs
    const o = v.o; if (v.size) return v.size;
    if (v.out.type === "TEXT") { const line = o.size * (o.line ?? lineOf(o.font, o.weight, o.italic)); let w = o.w, lines; if (o.w === "hug" || o.w === undefined) { lines = o.words.split("\n"); w = Math.max(...lines.map((l) => width(l, o.font, o.weight, o.size, o.italic))) + .5; } else if (o.w === "fill") { lines = o.words.split("\n"); w = 0; } else lines = wrap(o.words, o.font, o.weight, o.size, o.w, o.italic); return (v.size = { w, h: typeof o.h === "number" ? o.h : lines.length * line, lines: lines.length }); }
    if (!o.dir) return (v.size = { w: typeof o.w === "number" ? o.w : 0, h: typeof o.h === "number" ? o.h : 0 });
    const [pt, pr, pb, pl] = pad(o.pad), flow = v.children.filter((c) => !c.o.free), across = o.dir === "row", s = flow.map(measure), gap = o.gap ?? 0, main = s.reduce((a, q) => a + (across ? q.w : q.h), 0) + gap * Math.max(0, flow.length - 1), side = Math.max(0, ...s.map((q) => (across ? q.h : q.w)));
    return (v.size = { w: typeof o.w === "number" ? o.w : (across ? main : side) + pl + pr, h: typeof o.h === "number" ? o.h : (across ? side : main) + pt + pb });
  }
  const pad = (p = 0) => (Array.isArray(p) ? (p.length === 2 ? [p[0], p[1], p[0], p[1]] : p) : [p, p, p, p]);
  function place(v, X, Y, W, H, parentTurn) {                              // writes boxes and everything else
    const o = v.o, out = v.out, T = (o.turn ?? 0) * Math.PI / 180;
    if (o.visible === false) out.visible = false; if (o.opacity !== undefined) out.opacity = o.opacity; if (o.blend) out.blendMode = o.blend;
    const c = Math.cos(T), s = Math.sin(T), cx = X + W / 2, cy = Y + H / 2, bw = Math.abs(W * c) + Math.abs(H * s), bh = Math.abs(W * s) + Math.abs(H * c);
    out.absoluteBoundingBox = { x: cx - bw / 2, y: cy - bh / 2, width: bw, height: bh }; out.size = { x: W, y: H }; if (T) out.rotation = T;
    out.relativeTransform = [[c, -s, cx - v.px - (W / 2 * c - H / 2 * s)], [s, c, cy - v.py - (W / 2 * s + H / 2 * c)]];
    if (!v.flow) out.constraints = pins(o.pin); else { out.layoutAlign = "INHERIT"; out.layoutGrow = 0; }
    if (v.absolute) out.layoutPositioning = "ABSOLUTE";
    if (out.type === "TEXT") {
      out.characters = o.words; const f = faceOf(o.font, o.weight, o.italic), line = o.size * (o.line ?? lineOf(o.font, o.weight, o.italic));
      out.style = { fontFamily: titleOf(o.font), fontPostScriptName: null, fontWeight: o.weight, fontStyle: WEIGHTS[o.weight], ...(o.italic ? { italic: true } : {}), fontSize: o.size, textAlignHorizontal: { left: "LEFT", right: "RIGHT", center: "CENTER" }[o.align ?? "left"], textAlignVertical: { top: "TOP", center: "CENTER", bottom: "BOTTOM" }[o.valign ?? "center"], letterSpacing: o.track ?? 0, lineHeightPx: line, lineHeightUnit: o.line ? "PIXELS" : "INTRINSIC_%", textAutoResize: o.w === "hug" ? "WIDTH_AND_HEIGHT" : o.h === "hug" ? "HEIGHT" : "NONE", ...(o.upper ? { textCase: "UPPER" } : {}), ...(o.cutoff ? { textTruncation: "ENDING" } : {}) };
      out.characterStyleOverrides = []; out.styleOverrideTable = {};
      if (o.runs) { const over = new Array(o.words.length).fill(0); o.runs.forEach(([part, st], i) => { const at = o.words.indexOf(part); for (let k = at; k < at + part.length; k++) over[k] = i + 1; out.styleOverrideTable[i + 1] = { ...(st.fill ? { fills: paints(st.fill) } : {}), ...(st.weight ? { fontWeight: st.weight } : {}), ...(st.size ? { fontSize: st.size } : {}), ...(st.italic ? { italic: true } : {}), ...(st.font ? { fontFamily: titleOf(st.font) } : {}) }; }); out.characterStyleOverrides = over; }
      out.lineTypes = []; void f;
    }
    out.fills = paints(o.fill, W, H); out.strokes = o.stroke ? paints(o.stroke[0], W, H) : []; out.strokeWeight = o.stroke ? o.stroke[1] : 1; out.strokeAlign = { in: "INSIDE", out: "OUTSIDE", mid: "CENTER" }[o.stroke?.[2] ?? "out"]; if (o.dash) out.strokeDashes = o.dash;
    if (Array.isArray(o.r)) out.rectangleCornerRadii = o.r; else if (o.r) out.cornerRadius = o.r;
    out.effects = effects(o); if (o.export) out.exportSettings = [{ suffix: "", format: "PNG", constraint: { type: "SCALE", value: 2 } }];
    for (const [k, x] of Object.entries(o.bind ?? {})) (out.boundVariables ??= {})[k] = { type: "VARIABLE_ALIAS", id: `VariableID:${x}` };
    if (!v.children) return out;
    out.clipsContent = Boolean(o.clip); if (o.scroll) out.overflowDirection = { x: "HORIZONTAL_SCROLLING", y: "VERTICAL_SCROLLING" }[o.scroll];
    const [pt, pr, pb, pl] = pad(o.pad); out.children = [];
    const inside = (k, x, y, w, h) => { k.px = X; k.py = Y; out.children.push(place(k, x, y, w, h)); };
    if (o.dir) {
      const across = o.dir === "row", flow = v.children.filter((k) => !k.o.free), gap = o.gap ?? 0, room = (across ? W - pl - pr : H - pt - pb), side = across ? H - pt - pb : W - pl - pr, sizes = flow.map((k) => { const q = measure(k); return { main: across ? q.w : q.h, side: across ? q.h : q.w, k }; });
      const grow = sizes.filter((q) => (across ? q.k.o.w : q.k.o.h) === "fill"), rest = room - sizes.reduce((a, q) => a + (grow.includes(q) ? 0 : q.main), 0) - gap * Math.max(0, flow.length - 1); for (const q of grow) q.main = Math.max(0, rest / grow.length);
      const total = sizes.reduce((a, q) => a + q.main, 0) + gap * Math.max(0, flow.length - 1), spread = o.main ?? "start", between = spread === "between" && flow.length > 1 ? gap + (room - total) / (flow.length - 1) : gap; let at = spread === "center" ? (room - total) / 2 : spread === "end" ? room - total : 0;
      Object.assign(out, { layoutMode: across ? "HORIZONTAL" : "VERTICAL", itemSpacing: gap, paddingLeft: pl, paddingRight: pr, paddingTop: pt, paddingBottom: pb, primaryAxisAlignItems: { start: "MIN", center: "CENTER", end: "MAX", between: "SPACE_BETWEEN" }[spread], counterAxisAlignItems: { start: "MIN", center: "CENTER", end: "MAX" }[o.cross ?? "center"] });
      for (const q of sizes) { let s2 = q.side; const wish = across ? q.k.o.h : q.k.o.w; if (wish === "fill") s2 = side; q.k.flow = true; if (q.k.out.type === "TEXT" && !across && wish === "fill") { const l = wrap(q.k.o.words, q.k.o.font, q.k.o.weight, q.k.o.size, side, q.k.o.italic).length; const hh = l * q.k.o.size * (q.k.o.line ?? lineOf(q.k.o.font, q.k.o.weight)); q.main = Math.max(q.main, hh); } const off = { start: 0, center: (side - s2) / 2, end: side - s2 }[o.cross ?? "center"]; inside(q.k, X + pl + (across ? at : off), Y + pt + (across ? off : at), across ? q.main : s2, across ? s2 : q.main); at += q.main + between; }
      for (const k of v.children.filter((q) => q.o.free)) { k.absolute = true; const q = measure(k); inside(k, X + (k.o.x ?? 0), Y + (k.o.y ?? 0), k.o.w === "fill" ? W : q.w, k.o.h === "fill" ? H : q.h); }
      const order = new Map(v.children.map((k, i) => [k.out, i])); out.children.sort((a, b) => order.get(a) - order.get(b));
    } else for (const k of v.children) { const q = measure(k); inside(k, X + (k.o.x ?? 0), Y + (k.o.y ?? 0), k.o.w === "fill" ? W : q.w, k.o.h === "fill" ? H : q.h); }
    const sizing = (x) => (x === "hug" ? "HUG" : x === "fill" ? "FILL" : "FIXED"); if (o.dir || v.flow) { out.layoutSizingHorizontal = sizing(o.w); out.layoutSizingVertical = sizing(o.h); }
    return out;
  }
  const flowSizing = (v) => { if (v.flow && !v.children) { const s = (x) => (x === "hug" ? "HUG" : x === "fill" ? "FILL" : "FIXED"); v.out.layoutSizingHorizontal = s(v.o.w); v.out.layoutSizingVertical = s(v.o.h); } for (const k of v.children ?? []) flowSizing(k); };
  api.json = () => { let x = 0; const canvas = pages.map((v) => { const q = measure(v); v.px = x; v.py = 0; v.o.x = x; const out = place(v, x, 0, q.w, q.h); flowSizing(v); x += q.w + 100; return out; });
    return { name, lastModified: "2026-12-23T00:00:00Z", version: "1", role: "owner", editorType: "figma", schemaVersion: 0, components: Object.fromEntries(Object.entries(comps).map(([k, v]) => [v, { key: k, name: k, description: "", remote: true, documentationLinks: [] }])), componentSets: {}, styles: {}, document: { id: "0:0", name: "Document", type: "DOCUMENT", scrollBehavior: "SCROLLS", children: [{ id: "0:1", name: "Screens", type: "CANVAS", backgroundColor: { r: .12, g: .12, b: .12, a: 1 }, children: canvas }] },
      "rbx:variables": Object.fromEntries(Object.entries(used).map(([k, v]) => [`VariableID:${k}`, { id: `VariableID:${k}`, name: `color/${k}`, resolvedType: "COLOR", value: v }])) }; };
  api.basename = basename; return api;
}
