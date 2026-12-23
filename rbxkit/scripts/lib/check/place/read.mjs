// Reads a finished Roblox file (.rbxl, .rbxm, .rbxlx, .rbxmx) without any other program, exactly as it lies on the disk:
// also names the engine does not know and properties it will ignore. That is the point: Lune and Studio hide them.
//   const place = readPlace("out/game.rbxl")        place.things, place.roots, place.service("Workspace")
//   thing.cls  thing.name  thing.parent  thing.kids  thing.get("CFrame")  thing.has("Size")  thing.path()  thing.tags  thing.attributes
// Values are plain: Vector3 [x,y,z], CFrame [x,y,z,r00..r22], Color3 [r,g,b] 0 to 1, UDim2 [scaleX,offsetX,scaleY,offsetY], enum = number.
// Written from the public description of the format (rbx-dom, docs/binary.md, docs/xml.md, docs/attributes.md).
import { readFileSync } from "node:fs";
import * as zlib from "node:zlib";

export class PlaceFault extends Error {}

// How the file calls a property that scripts know under another name.
const STORED = { Size: "size", Color: "Color3uint8", Shape: "shape", Health: "Health_XML", Use2022Materials: "Use2022MaterialsXml", SignalBehavior: "SignalBehavior2", MaterialVariant: "MaterialVariantSerialized" };

export class Thing {
  constructor(cls, ref) {
    this.cls = cls;
    this.ref = ref;
    this.parent = null;
    this.kids = [];
    this.columns = null; // binary: Map name -> { at(index), type }
    this.index = 0;
    this.own = null; // XML: Map name -> { type, value }
  }

  names() {
    return this.columns ? this.columns.keys() : this.own.keys();
  }

  type(name) {
    return (this.columns ? this.columns.get(name)?.type : this.own.get(name)?.type) ?? null;
  }

  exact(name) {
    if (this.columns) return this.columns.get(name)?.at(this.index);
    return this.own.get(name)?.value;
  }

  // undefined when the file does not hold it: the engine then takes its default
  get(name) {
    const value = this.exact(name);
    return value === undefined && STORED[name] ? this.exact(STORED[name]) : value;
  }

  has(name) {
    return this.exact(name) !== undefined || (STORED[name] !== undefined && this.exact(STORED[name]) !== undefined);
  }

  get name() {
    return (this.called ??= String(this.exact("Name") ?? this.cls));
  }

  get tags() {
    if (!this.tagList) {
      const raw = this.exact("Tags");
      this.tagList = raw ? String(raw).split("\0").filter(Boolean) : [];
    }
    return this.tagList;
  }

  get attributes() {
    if (!this.attributeList) {
      const raw = this.columns ? this.columns.get("AttributesSerialize")?.raw(this.index) : this.own.get("AttributesSerialize")?.raw;
      this.attributeList = raw?.length ? readAttributes(raw) : {};
    }
    return this.attributeList;
  }

  path() {
    return this.parent ? `${this.parent.path()}.${this.name}` : this.name;
  }

  // the outermost thing above: the service in a place
  top() {
    let at = this;
    while (at.parent) at = at.parent;
    return at;
  }

  *all() {
    yield this;
    for (const kid of this.kids) yield* kid.all();
  }

  child(name) {
    return this.kids.find((kid) => kid.name === name) ?? null;
  }

  ofClass(cls) {
    return this.kids.find((kid) => kid.cls === cls) ?? null;
  }
}

function finish(things, more = {}) {
  const roots = things.filter((thing) => !thing.parent);
  return { things, roots, service: (cls) => roots.find((thing) => thing.cls === cls) ?? null, ...more };
}

export function readPlace(source) {
  const data = typeof source === "string" ? readFileSync(source) : source;
  const head = data.subarray(0, 14).toString("latin1");
  if (head.startsWith("<roblox!")) return readBinary(data);
  if (/^\s*(<\?xml|<roblox)/.test(data.subarray(0, 64).toString("latin1").replace(/^\xef\xbb\xbf/, ""))) return readXml(data.toString("utf8"));
  if (head.startsWith("PK\x03\x04")) return readBinary(fromArchive(data));
  if (head.startsWith("version https")) throw new PlaceFault("this file is only a pointer of Git LFS, the place itself was not downloaded");
  throw new PlaceFault("this is no Roblox file");
}

// Since engine 751 the cloud can hand out .rbx: a ZIP file with the ordinary place inside.
function fromArchive(data) {
  for (let at = data.length - 22; at >= 0 && at > data.length - 66000; at--) {
    if (data.readUInt32LE(at) !== 0x06054b50) continue;
    let entry = data.readUInt32LE(at + 16);
    for (let left = data.readUInt16LE(at + 10); left > 0; left--) {
      const [how, size, nameLength, extra, note, local] = [data.readUInt16LE(entry + 10), data.readUInt32LE(entry + 20), data.readUInt16LE(entry + 28), data.readUInt16LE(entry + 30), data.readUInt16LE(entry + 32), data.readUInt32LE(entry + 42)];
      const from = local + 30 + data.readUInt16LE(local + 26) + data.readUInt16LE(local + 28);
      const body = data.subarray(from, from + size);
      const plain = how === 8 ? zlib.inflateRawSync(body, { maxOutputLength: 1 << 30 }) : body;
      if (plain.subarray(0, 8).toString("latin1") === "<roblox!") return plain;
      entry += 46 + nameLength + extra + note;
    }
  }
  throw new PlaceFault("this archive holds no place");
}

// The binary format

function lz4(from, size) {
  const to = Buffer.allocUnsafe(size);
  let i = 0, o = 0;
  while (i < from.length) {
    const token = from[i++];
    let count = token >> 4;
    if (count === 15) for (let more = 255; more === 255; ) (more = from[i++]), (count += more);
    from.copy(to, o, i, i + count);
    i += count;
    o += count;
    if (i >= from.length) break;
    const back = from[i] | (from[i + 1] << 8);
    i += 2;
    count = (token & 15) + 4;
    if (count === 19) for (let more = 255; more === 255; ) (more = from[i++]), (count += more);
    if (back === 0 || back > o || o + count > size) throw new PlaceFault("the file is damaged (a packed part does not open)");
    if (back >= count) to.copy(to, o, o - back, o - back + count), (o += count);
    else for (let end = o + count; o < end; o++) to[o] = to[o - back];
  }
  if (o !== size) throw new PlaceFault("the file is damaged (a packed part has the wrong size)");
  return to;
}

export class NeedsNewerNode extends PlaceFault {}

function unpack(data, at) {
  const packed = data.readUInt32LE(at + 4), size = data.readUInt32LE(at + 8), from = at + 16;
  if (packed === 0) return data.subarray(from, from + size);
  const body = data.subarray(from, from + packed);
  if (body.readUInt32LE(0) === 0xfd2fb528) {
    // Studio packs with Zstandard; Node knows it since 22.15
    if (!zlib.zstdDecompressSync) throw new NeedsNewerNode("this place was saved by Studio in a packing that Node opens only since version 22.15");
    return zlib.zstdDecompressSync(body, { maxOutputLength: 1 << 30 });
  }
  return lz4(body, size);
}

class Reader {
  constructor(data) {
    this.data = data;
    this.at = 0;
  }
  u8() {
    return this.data[this.at++];
  }
  u16() {
    return this.data.readUInt16LE((this.at += 2) - 2);
  }
  u32() {
    return this.data.readUInt32LE((this.at += 4) - 4);
  }
  i32() {
    return this.data.readInt32LE((this.at += 4) - 4);
  }
  f32() {
    return this.data.readFloatLE((this.at += 4) - 4);
  }
  f64() {
    return this.data.readDoubleLE((this.at += 8) - 8);
  }
  bytes() {
    const size = this.u32();
    if (this.at + size > this.data.length) throw new PlaceFault("the file is damaged (a text is longer than its part)");
    return this.data.subarray(this.at, (this.at += size));
  }
  text() {
    return this.bytes().toString("utf8");
  }
  f32s(count) {
    const list = new Array(count);
    for (let i = 0; i < count; i++) list[i] = this.f32();
    return list;
  }
  // interleaved big endian
  woven(count) {
    const { data, at } = this, list = new Uint32Array(count);
    for (let i = 0; i < count; i++) list[i] = ((data[at + i] << 24) | (data[at + count + i] << 16) | (data[at + 2 * count + i] << 8) | data[at + 3 * count + i]) >>> 0;
    this.at += 4 * count;
    return list;
  }
  ints(count) {
    const raw = this.woven(count), list = new Int32Array(count);
    for (let i = 0; i < count; i++) list[i] = (raw[i] >>> 1) ^ -(raw[i] & 1);
    return list;
  }
  floats(count) {
    const raw = this.woven(count);
    for (let i = 0; i < count; i++) raw[i] = (raw[i] >>> 1) | (raw[i] << 31);
    return new Float32Array(raw.buffer);
  }
  refs(count) {
    const list = this.ints(count);
    for (let i = 1; i < count; i++) list[i] += list[i - 1];
    return list;
  }
  longs(count) {
    const list = new Array(count), { data, at } = this;
    for (let i = 0; i < count; i++) {
      let value = 0n;
      for (let b = 0; b < 8; b++) value = (value << 8n) | BigInt(data[at + b * count + i]);
      value = (value >> 1n) ^ -(value & 1n);
      list[i] = Number(value);
    }
    this.at += 8 * count;
    return list;
  }
}

const AXES = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [-1, 0, 0], [0, -1, 0], [0, 0, -1]];
const TURNS = new Map();
for (let x = 0; x < 6; x++) {
  for (let y = 0; y < 6; y++) {
    if (x % 3 === y % 3) continue;
    const [a, b] = [AXES[x], AXES[y]];
    const c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    TURNS.set(x * 6 + y + 1, [a[0], b[0], c[0], a[1], b[1], c[1], a[2], b[2], c[2]].map((v) => v + 0));
  }
}

function cframes(r, count) {
  const turns = new Array(count);
  for (let i = 0; i < count; i++) {
    const id = r.u8();
    turns[i] = id === 0 ? r.f32s(9) : TURNS.get(id) ?? TURNS.get(2);
  }
  const x = r.floats(count), y = r.floats(count), z = r.floats(count);
  return turns.map((turn, i) => [x[i], y[i], z[i], ...turn]);
}

const each = (count, make) => Array.from({ length: count }, (_, i) => make(i));
const columnsOf = (r, count, kinds) => {
  const columns = kinds.map((kind) => (kind === "f" ? r.floats(count) : r.ints(count)));
  return each(count, (i) => columns.map((column) => column[i]));
};

const TYPES = {
  0x01: ["string", null],
  0x02: ["bool", (r, n) => each(n, () => r.u8() !== 0)],
  0x03: ["int", (r, n) => r.ints(n)],
  0x04: ["float", (r, n) => r.floats(n)],
  0x05: ["double", (r, n) => each(n, () => r.f64())],
  0x06: ["UDim", (r, n) => columnsOf(r, n, ["f", "i"])],
  0x07: ["UDim2", (r, n) => columnsOf(r, n, ["f", "f", "i", "i"]).map(([sx, sy, ox, oy]) => [sx, ox, sy, oy])],
  0x08: ["Ray", (r, n) => each(n, () => r.f32s(6))],
  0x09: ["Faces", (r, n) => each(n, () => r.u8())],
  0x0a: ["Axes", (r, n) => each(n, () => r.u8())],
  0x0b: ["BrickColor", (r, n) => r.woven(n)],
  0x0c: ["Color3", (r, n) => columnsOf(r, n, ["f", "f", "f"])],
  0x0d: ["Vector2", (r, n) => columnsOf(r, n, ["f", "f"])],
  0x0e: ["Vector3", (r, n) => columnsOf(r, n, ["f", "f", "f"])],
  0x10: ["CFrame", cframes],
  0x12: ["enum", (r, n) => r.woven(n)],
  0x13: ["Ref", (r, n) => r.refs(n)],
  0x14: ["Vector3int16", (r, n) => each(n, () => [0, 0, 0].map(() => r.data.readInt16LE((r.at += 2) - 2)))],
  0x15: ["NumberSequence", (r, n) => each(n, () => each(r.u32(), () => r.f32s(3)))],
  0x16: ["ColorSequence", (r, n) => each(n, () => each(r.u32(), () => r.f32s(5).slice(0, 4)))],
  0x17: ["NumberRange", (r, n) => each(n, () => r.f32s(2))],
  0x18: ["Rect", (r, n) => columnsOf(r, n, ["f", "f", "f", "f"])],
  0x19: ["PhysicalProperties", (r, n) => each(n, () => { const bits = r.u8(); return bits & 1 ? r.f32s(bits & 2 ? 6 : 5) : null; })],
  0x1a: ["Color3", (r, n) => { const at = r.at, d = r.data; r.at += 3 * n; return each(n, (i) => [d[at + i] / 255, d[at + n + i] / 255, d[at + 2 * n + i] / 255]); }],
  0x1b: ["int64", (r, n) => r.longs(n)],
  0x1c: ["SharedString", (r, n) => r.woven(n)],
  0x1d: ["Bytecode", null],
  0x1e: ["OptionalCFrame", (r, n) => { r.u8(); const list = cframes(r, n); r.u8(); return list.map((value) => (r.u8() ? value : null)); }],
  0x1f: ["UniqueId", (r, n) => { r.at += 16 * n; return each(n, () => ""); }],
  0x20: ["Font", (r, n) => each(n, () => { const family = r.text(), weight = r.u16(), style = r.u8(); r.bytes(); return { family, weight, style }; })],
  0x21: ["SecurityCapabilities", (r, n) => r.longs(n)],
  0x22: ["Content", (r, n) => { const kinds = r.ints(n), uris = each(r.u32(), () => r.text()); let next = 0; return each(n, (i) => (kinds[i] === 1 ? uris[next++] : "")); }],
};

class Column {
  constructor(type, reader, count, shared, byRef, broken) {
    Object.assign(this, { type: TYPES[type]?.[0] ?? `type ${type}`, kind: type, reader, count, shared, byRef, broken, values: null });
  }
  load() {
    const make = TYPES[this.kind];
    try {
      if (!make) this.values = new Array(this.count).fill(null);
      else if (make[1] === null) this.values = each(this.count, () => this.reader.bytes());
      else this.values = make[1](this.reader, this.count);
    } catch {
      this.broken(); // read only when somebody asks, so the damage shows late: it is told once, at the end
      this.values = new Array(this.count).fill(null);
    }
    this.reader = null;
  }
  raw(index) {
    if (!this.values) this.load();
    const value = this.values[index];
    return this.kind === 0x1c ? this.shared[value] ?? Buffer.alloc(0) : value;
  }
  at(index) {
    const value = this.raw(index);
    if (Buffer.isBuffer(value)) return this.kind === 0x1c || value.includes(0) || value.length > 200000 ? value.toString("latin1") : value.toString("utf8");
    if (this.kind === 0x13) return this.byRef.get(value) ?? null;
    return value;
  }
}

function readBinary(data) {
  const classes = new Map(), byRef = new Map(), things = [], shared = [], unread = [], damaged = [];
  const file = new Reader(data);
  file.at = 32;
  while (file.at + 16 <= data.length) {
    const start = file.at, kind = data.subarray(start, start + 4).toString("latin1");
    const size = data.readUInt32LE(start + 4) || data.readUInt32LE(start + 8);
    file.at = start + 16 + size;
    if (kind === "END\0") break;
    if (kind === "SSTR") {
      const r = new Reader(unpack(data, start));
      r.u32();
      for (let left = r.u32(); left > 0; left--) (r.at += 16), shared.push(r.bytes());
    } else if (kind === "INST") {
      const r = new Reader(unpack(data, start)), id = r.u32(), cls = r.text();
      r.u8();
      const count = r.u32(), refs = r.refs(count), columns = new Map(), list = [];
      for (let i = 0; i < count; i++) {
        const thing = new Thing(cls, refs[i]);
        thing.columns = columns;
        thing.index = i;
        byRef.set(refs[i], thing);
        list.push(thing);
        things.push(thing);
      }
      classes.set(id, { cls, columns, list });
    } else if (kind === "PROP") {
      const r = new Reader(unpack(data, start)), of = classes.get(r.u32()), name = r.text(), type = r.u8();
      if (!of) continue;
      if (!TYPES[type]) unread.push(`${of.cls}.${name}`);
      of.columns.set(name, new Column(type, r, of.list.length, shared, byRef, () => damaged.push(`${of.cls}.${name}`)));
    } else if (kind === "PRNT") {
      const r = new Reader(unpack(data, start));
      r.u8();
      const count = r.u32(), kids = r.refs(count), parents = r.refs(count);
      for (let i = 0; i < count; i++) {
        const kid = byRef.get(kids[i]), parent = byRef.get(parents[i]);
        if (kid && parent) (kid.parent = parent), parent.kids.push(kid);
      }
    }
  }
  return finish(things, { bytes: data.length, unread, damaged });
}

function readAttributes(raw) {
  const r = new Reader(raw), list = {};
  try {
    for (let left = r.u32(); left > 0; left--) {
      const name = r.text(), type = r.u8();
      const read = {
        0x02: () => r.text(), 0x03: () => r.u8() !== 0, 0x04: () => r.i32(), 0x05: () => r.f32(), 0x06: () => r.f64(),
        0x09: () => [r.f32(), r.i32()], 0x0a: () => [r.f32(), r.i32(), r.f32(), r.i32()], 0x0e: () => r.u32(), 0x0f: () => r.f32s(3),
        0x10: () => r.f32s(2), 0x11: () => r.f32s(3),
        0x14: () => { const p = r.f32s(3), id = r.u8(); if (id) return [...p, ...TURNS.get(id)]; const [a, b, c, d, e, f, g, h, i] = r.f32s(9); return [...p, a, d, g, b, e, h, c, f, i]; },
        0x15: () => ({ enum: r.text(), value: r.u32() }),
        0x17: () => each(r.u32(), () => { const e = r.f32(); return [r.f32(), r.f32(), e]; }),
        0x19: () => each(r.u32(), () => { r.f32(); return r.f32s(4); }),
        0x1b: () => r.f32s(2), 0x1c: () => r.f32s(4),
        0x21: () => { const weight = r.u16(), style = r.u8(), family = r.text(); r.text(); return { family, weight, style }; },
      }[type];
      if (!read) break; // a kind of value we do not know: what was read so far still counts
      list[name] = read();
    }
  } catch {
    // a damaged list of attributes: keep what was readable
  }
  return list;
}

// The text format (.rbxlx, .rbxmx)

const ENTITY = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const plain = (text) => (text.includes("&") ? text.replace(/&(?:#x([0-9a-fA-F]+)|#(\d+)|(\w+));/g, (all, hex, dec, name) => (hex ? String.fromCodePoint(parseInt(hex, 16)) : dec ? String.fromCodePoint(Number(dec)) : ENTITY[name] ?? all)) : text);
const number = (text) => ({ INF: Infinity, "-INF": -Infinity, NAN: NaN })[(text ?? "0").trim()] ?? Number(text ?? 0);

function* tokens(xml) {
  const find = /<!\[CDATA\[([\s\S]*?)\]\]>|<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<(\/?)([\w:.-]+)((?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>|([^<]+)/g;
  for (let m = find.exec(xml); m; m = find.exec(xml)) {
    if (m[1] !== undefined) yield { text: m[1] };
    else if (m[6] !== undefined) yield { text: plain(m[6]) };
    else if (m[3]) {
      const attrs = {};
      for (const [, name, a, b] of (m[4] ?? "").matchAll(/([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) attrs[name] = plain(a ?? b);
      yield { tag: m[3], close: m[1] === "/" || m[2] === "/", open: m[2] !== "/", empty: m[5] === "/", attrs };
    }
  }
}

function xmlTree(xml) {
  const root = { tag: "", kids: [], text: "", attrs: {} }, stack = [root];
  for (const token of tokens(xml)) {
    const top = stack[stack.length - 1];
    if (token.text !== undefined) top.text += token.text;
    else if (token.open) {
      const node = { tag: token.tag, attrs: token.attrs, kids: [], text: "" };
      top.kids.push(node);
      if (!token.empty) stack.push(node);
    } else if (stack.length > 1) {
      if (top.tag !== token.tag) throw new PlaceFault(`the file is damaged: <${top.tag}> is closed by </${token.tag}>`);
      stack.pop();
    }
  }
  return root;
}

const part = (node, tag) => node.kids.find((kid) => kid.tag === tag);
const parts = (node, tags) => tags.map((tag) => number(part(node, tag)?.text));
const FRAME = ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"];
const row = (node, size) => {
  const all = node.text.trim().split(/\s+/).filter(Boolean).map(number), list = [];
  for (let i = 0; i + size <= all.length; i += size) list.push(all.slice(i, i + size));
  return list;
};
const XML = {
  bool: (n) => n.text.trim() === "true",
  int: (n) => number(n.text), int64: (n) => number(n.text), float: (n) => number(n.text), double: (n) => number(n.text), token: (n) => number(n.text), SecurityCapabilities: (n) => number(n.text),
  Vector3: (n) => parts(n, ["X", "Y", "Z"]), Vector2: (n) => parts(n, ["X", "Y"]), Vector3int16: (n) => parts(n, ["X", "Y", "Z"]),
  CoordinateFrame: (n) => parts(n, FRAME),
  OptionalCoordinateFrame: (n) => (part(n, "CFrame") ? parts(part(n, "CFrame"), FRAME) : null),
  Color3: (n) => (part(n, "R") ? parts(n, ["R", "G", "B"]) : XML.Color3uint8(n)),
  Color3uint8: (n) => { const v = number(n.text) >>> 0; return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255]; },
  UDim: (n) => parts(n, ["S", "O"]),
  UDim2: (n) => parts(n, ["XS", "XO", "YS", "YO"]),
  NumberRange: (n) => row(n, 2)[0] ?? [0, 0],
  NumberSequence: (n) => row(n, 3),
  ColorSequence: (n) => row(n, 5).map((key) => key.slice(0, 4)),
  Rect2D: (n) => { const [min, max] = [part(n, "min"), part(n, "max")]; return [...parts(min, ["X", "Y"]), ...parts(max, ["X", "Y"])]; },
  PhysicalProperties: (n) => (part(n, "CustomPhysics")?.text.trim() === "true" ? parts(n, ["Density", "Friction", "Elasticity", "FrictionWeight", "ElasticityWeight"]) : null),
  Font: (n) => ({ family: (part(part(n, "Family") ?? n, "url")?.text ?? "").trim(), weight: number(part(n, "Weight")?.text), style: part(n, "Style")?.text.trim() === "Italic" ? 1 : 0 }),
  Content: (n) => (part(n, "url")?.text ?? part(n, "uri")?.text ?? "").trim(),
  ContentId: (n) => (part(n, "url")?.text ?? "").trim(),
};
const XML_TYPE = { CoordinateFrame: "CFrame", OptionalCoordinateFrame: "OptionalCFrame", token: "enum", Color3uint8: "Color3", ProtectedString: "string", BinaryString: "string", Rect2D: "Rect", ContentId: "Content" };

function readXml(xml) {
  const root = xmlTree(xml).kids.find((node) => node.tag === "roblox");
  if (!root) throw new PlaceFault("this is no Roblox file");
  const things = [], byRef = new Map(), links = [], shared = new Map();
  for (const node of part(root, "SharedStrings")?.kids ?? []) shared.set(node.attrs.md5, Buffer.from(node.text, "base64"));
  const walk = (node, parent) => {
    const thing = new Thing(node.attrs.class ?? "?", node.attrs.referent);
    thing.own = new Map();
    things.push(thing);
    if (thing.ref !== undefined) byRef.set(thing.ref, thing);
    if (parent) (thing.parent = parent), parent.kids.push(thing);
    for (const prop of part(node, "Properties")?.kids ?? []) {
      const name = prop.attrs.name, type = XML_TYPE[prop.tag] ?? prop.tag;
      if (prop.tag === "Ref") links.push([thing, name, prop.text.trim()]), thing.own.set(name, { type, value: null });
      else if (prop.tag === "BinaryString" || prop.tag === "SharedString") {
        const raw = prop.tag === "SharedString" ? shared.get(prop.text.trim()) ?? Buffer.alloc(0) : Buffer.from(prop.text, "base64");
        thing.own.set(name, { type, raw, value: raw.toString("latin1") });
      } else thing.own.set(name, { type, value: XML[prop.tag] ? XML[prop.tag](prop) : prop.text });
    }
    for (const kid of node.kids) if (kid.tag === "Item") walk(kid, thing);
  };
  for (const node of root.kids) if (node.tag === "Item") walk(node, null);
  for (const [thing, name, ref] of links) thing.own.get(name).value = byRef.get(ref) ?? null;
  return finish(things, { bytes: Buffer.byteLength(xml), unread: [], damaged: [] });
}
