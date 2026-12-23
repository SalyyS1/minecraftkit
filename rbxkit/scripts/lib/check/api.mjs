// The engine as the kit knows it: which classes, members and enum items exist, with type, default and marks (see api-make.mjs).
//   const api = loadApi({ kitRoot, home })        the newer one of the copy in the kit and the renewed copy at home
//   api.member("Part", "CFrame")  ->  { name, kind: "P", marks, type: "CFrame", value, better, owner: "BasePart" } or null
//   api.isA("Part", "BasePart")   api.enums.Material.Neon   api.near("Colour", ["Color", ...])
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { homeCopy } from "./api-make.mjs";

const newer = (a, b) => {
  const [x, y] = [a, b].map((version) => String(version).split(".").map(Number));
  for (let i = 0; i < 4; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
};

export class Api {
  constructor(short) {
    this.version = short.version;
    this.date = short.date;
    this.raw = short.classes;
    this.enumText = short.enums;
    this.read = new Map();
    this.chains = new Map();
    this.enums = new Proxy({}, { get: (_, name) => (typeof name === "string" ? this.enumItems(name) : undefined) });
  }

  has(cls) {
    return Object.hasOwn(this.raw, cls);
  }

  marks(cls) {
    return this.raw[cls]?.[1] ?? "";
  }

  better(cls) {
    return this.raw[cls]?.[3] ?? "";
  }

  // Part -> [Part, FormFactorPart, BasePart, PVInstance, Instance, Object]
  chain(cls) {
    let list = this.chains.get(cls);
    if (!list) {
      list = [];
      for (let at = cls; at && this.has(at); at = this.raw[at][0]) list.push(at);
      this.chains.set(cls, list);
    }
    return list;
  }

  isA(cls, base) {
    return this.chain(cls).includes(base);
  }

  own(cls) {
    let map = this.read.get(cls);
    if (!map) {
      map = new Map();
      for (const line of (this.raw[cls]?.[2] ?? "").split("\n")) {
        if (!line) continue;
        const [name, marks, type = "", value = "", better = ""] = line.split("\t");
        map.set(name, { name, kind: marks[0], marks: marks.slice(1), type, value, better, owner: cls });
      }
      this.read.set(cls, map);
    }
    return map;
  }

  member(cls, name) {
    for (const at of this.chain(cls)) {
      const found = this.own(at).get(name);
      if (found) return found;
    }
    return null;
  }

  property(cls, name) {
    const found = this.member(cls, name);
    return found?.kind === "P" ? found : null;
  }

  // every class that is or inherits from base
  below(base) {
    this.belowMaps ??= new Map();
    let list = this.belowMaps.get(base);
    if (!list) this.belowMaps.set(base, (list = Object.keys(this.raw).filter((cls) => this.isA(cls, base))));
    return list;
  }

  // all property names of a class, or of everything when cls is null
  propertyNames(cls = null) {
    this.nameSets ??= new Map();
    let set = this.nameSets.get(cls);
    if (!set) {
      set = new Set();
      for (const at of cls ? this.chain(cls) : Object.keys(this.raw)) for (const one of this.own(at).values()) if (one.kind === "P") set.add(one.name);
      this.nameSets.set(cls, set);
    }
    return set;
  }

  enumItems(name) {
    this.enumMaps ??= new Map();
    if (!this.enumMaps.has(name)) {
      const text = this.enumText[name];
      this.enumMaps.set(name, text === undefined ? undefined : Object.fromEntries(text.split(" ").filter(Boolean).map((one) => [one.split("=")[0], parseInt(one.split("=")[1], 10)])));
    }
    return this.enumMaps.get(name);
  }

  enumName(name, value) {
    const items = this.enumItems(name);
    return items ? Object.keys(items).find((key) => items[key] === value) ?? null : null;
  }

  // the name that was probably meant, or null
  near(name, names) {
    const low = name.toLowerCase();
    let best = null, least = Math.min(3, Math.ceil(name.length / 3)) + 0.5;
    for (const other of names) {
      if (other.toLowerCase() === low) return other;
      if (Math.abs(other.length - name.length) > 2) continue;
      const far = distance(low, other.toLowerCase());
      if (far < least) (least = far), (best = other);
    }
    return best;
  }
}

// how many letters must be changed, added, left out or swapped
export function distance(a, b) {
  let two = [], one = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const now = [i];
    for (let j = 1; j <= b.length; j++) {
      now[j] = Math.min(one[j] + 1, now[j - 1] + 1, one[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) now[j] = Math.min(now[j], two[j - 2] + 1);
    }
    two = one;
    one = now;
  }
  return one[b.length];
}

const loaded = new Map();
export function loadApi({ kitRoot, home }) {
  const key = `${kitRoot}|${home}`;
  if (loaded.has(key)) return loaded.get(key);
  let short = JSON.parse(readFileSync(join(kitRoot, "data", "api", "engine.json"), "utf8"));
  if (home && existsSync(homeCopy(home))) {
    try {
      const other = JSON.parse(readFileSync(homeCopy(home), "utf8"));
      if (other.classes?.Part && newer(other.version, short.version)) short = other;
    } catch {
      // a broken copy at home: the one in the kit is good
    }
  }
  const api = new Api(short);
  loaded.set(key, api);
  return api;
}
