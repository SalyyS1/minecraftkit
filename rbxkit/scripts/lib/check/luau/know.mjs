// What a rule wants to know about a piece of code: where a name was made, which class a value has, which number stands there.
//   const code = know(text, api)          code.tree, code.comments, code.all("Call"), code.classOf(node), code.number(node)
// Everything answers null when it is not sure. Rules speak only about what is known: silence is better than a false alarm.
import { parse } from "./parse.mjs";

// The nodes directly below a node, in the order of the text.
export function kids(node) {
  switch (node.t) {
    case "Block": return node.body;
    case "Local": return node.values;
    case "LocalFn": case "TypeFn": return [node.fn];
    case "Fn": return [node.target, node.fn];
    case "Function": return [node.body];
    case "If": return [...node.clauses.flatMap((c) => [c.local ?? c.cond, c.body]), ...(node.orelse ? [node.orelse] : [])];
    case "IfExpr": return [...node.clauses.flatMap((c) => [c.local ?? c.cond, c.value]), node.orelse];
    case "While": return [node.local ?? node.cond, node.body];
    case "Repeat": return [node.body, node.cond];
    case "For": return [node.first, node.last, ...(node.by ? [node.by] : []), node.body];
    case "ForIn": return [...node.values, node.body];
    case "Return": return node.values;
    case "Do": return [node.body];
    case "Do1": return [node.call];
    case "Assign": return [...node.targets, ...node.values];
    case "Compound": return [node.target, node.value];
    case "Call": return [node.method ? node.obj : node.fn, ...node.args];
    case "Member": return [node.obj];
    case "Index": return [node.obj, node.key];
    case "Table": return node.items.flatMap((item) => (item.kind === "key" ? [item.key, item.value] : [item.value]));
    case "Bin": return [node.a, node.b];
    case "Un": case "Paren": case "Cast": return [node.a];
    case "Interp": return node.values;
    default: return [];
  }
}

// Words of paths: game.Players.LocalPlayer -> "game.Players.LocalPlayer"; null when something else stands in between.
export function dotted(node) {
  if (!node) return null;
  if (node.t === "Name") return node.name;
  if (node.t === "Member") {
    const left = dotted(node.obj);
    return left && `${left}.${node.name}`;
  }
  if (node.t === "Paren" || node.t === "Cast") return dotted(node.a);
  return null;
}

export const bare = (node) => {
  while (node && (node.t === "Paren" || node.t === "Cast")) node = node.a;
  return node;
};

export class Code {
  constructor(text, api) {
    const { tree, comments } = parse(text);
    this.text = text;
    this.api = api;
    this.tree = tree;
    this.comments = comments;
    this.kinds = new Map();
    this.functions = [];
    this.classes = new Map();
    this.aliases = new Map();
    this.globals = [];
    this.bind(tree, null, null, new Map());
    for (const node of this.all("Type")) this.aliases.set(node.name, node.type);
  }

  // Links every name with the place where it was made, and every node with the one above it.
  bind(node, up, fn, scope) {
    node.up = up;
    node.fn1 = fn;
    let list = this.kinds.get(node.t);
    if (!list) this.kinds.set(node.t, (list = []));
    list.push(node);
    const make = (spot, more) => {
      const decl = { name: spot.name, line: spot.line, type: spot.type ?? null, fn, reads: [], writes: [], ...more };
      scope.set(spot.name, decl);
      return decl;
    };
    const go = (kid, inside = scope, func = fn) => this.bind(kid, node, func, inside);
    switch (node.t) {
      case "Block": {
        const inner = new Map(scope);
        for (const kid of node.body) this.bind(kid, node, fn, inner);
        node.scope = inner;
        break;
      }
      case "Local":
        node.values.forEach((value) => go(value));
        node.decls = node.names.map((spot, i) => make(spot, { kind: "local", init: node.values[i] ?? null, from: node, index: i, last: node.values.at(-1) ?? null }));
        break;
      case "LocalFn":
        node.decl = make({ name: node.name, line: node.at }, { kind: "function", init: node.fn, from: node });
        go(node.fn);
        break;
      case "TypeFn":
        go(node.fn, new Map());
        break;
      case "Function": {
        this.functions.push(node);
        const inner = new Map(scope);
        if (node.self) inner.set("self", { name: "self", kind: "self", line: node.line, fn: node, reads: [], writes: [] });
        node.decls = node.params.map((spot, i) => {
          const decl = { name: spot.name, line: spot.line, type: spot.type, kind: "param", index: i, of: node, fn: node, reads: [], writes: [] };
          inner.set(spot.name, decl);
          return decl;
        });
        this.bind(node.body, node, node, inner);
        break;
      }
      case "For": case "ForIn": {
        for (const kid of kids(node)) if (kid !== node.body) go(kid);
        const inner = new Map(scope);
        node.decls = node.names.map((spot, i) => {
          const decl = { name: spot.name, line: spot.line, type: spot.type, kind: "loop", index: i, loop: node, fn, reads: [], writes: [] };
          inner.set(spot.name, decl);
          return decl;
        });
        go(node.body, inner);
        break;
      }
      case "Repeat":
        go(node.body);
        // the condition of repeat still sees the names made inside
        go(node.cond, node.body.scope);
        break;
      case "If": case "While": case "IfExpr": {
        for (const one of node.clauses ?? [node]) {
          let inside = scope;
          if (one.local) {
            inside = new Map(scope);
            go(one.local, inside);
          } else go(one.cond);
          go(one.body ?? one.value, inside);
        }
        if (node.orelse) go(node.orelse);
        break;
      }
      case "Assign":
        node.targets.forEach((target, i) => {
          go(target);
          if (target.t === "Name") {
            const spot = { node: target, value: node.values[i] ?? null };
            if (target.decl) target.decl.writes.push(spot), target.decl.reads.pop();
          }
        });
        node.values.forEach((value) => go(value));
        break;
      case "Compound":
        go(node.target);
        go(node.value);
        if (node.target.decl) node.target.decl.writes.push({ node: node.target, value: node.value, op: node.op });
        break;
      case "Name":
        node.decl = scope.get(node.name) ?? null;
        if (node.decl) node.decl.reads.push(node);
        else this.globals.push(node);
        break;
      default:
        for (const kid of kids(node)) go(kid);
    }
  }

  all(...kinds) {
    return kinds.length === 1 ? this.kinds.get(kinds[0]) ?? [] : kinds.flatMap((kind) => this.kinds.get(kind) ?? []);
  }

  *inside(node) {
    yield node;
    for (const kid of kids(node)) yield* this.inside(kid);
  }

  source(node) {
    return this.text.slice(node.s, node.e);
  }

  // the value a name keeps for its whole life, or null
  settled(node) {
    const decl = node.decl;
    if (!decl || decl.writes.length || !["local", "function"].includes(decl.kind)) return null;
    return decl.init;
  }

  // the function a value is: written here, or named here
  functionOf(node) {
    node = bare(node);
    if (!node) return null;
    if (node.t === "Function") return node;
    if (node.t === "Name") {
      const value = bare(this.settled(node));
      return value && value !== node && value.t === "Function" ? value : null;
    }
    if (node.t === "Member") {
      // Module.name, made in this file by  function Module.name() end
      const path = dotted(node);
      const found = this.all("Fn").filter((one) => dotted(one.target) === path);
      return found.length === 1 ? found[0].fn : null;
    }
    return null;
  }

  // Numbers

  number(node, deep = 0) {
    node = bare(node);
    if (!node || deep > 8) return null;
    if (node.t === "Num") return node.value;
    if (node.t === "Un" && node.op === "-") {
      const a = this.number(node.a, deep + 1);
      return a === null ? null : -a;
    }
    if (node.t === "Bin") {
      const a = this.number(node.a, deep + 1), b = a === null ? null : this.number(node.b, deep + 1);
      if (b === null) return null;
      return { "+": a + b, "-": a - b, "*": a * b, "/": a / b, "//": Math.floor(a / b), "%": a - Math.floor(a / b) * b, "^": a ** b }[node.op] ?? null;
    }
    if (node.t === "Member" && node.obj.t === "Name" && node.obj.name === "math") return { pi: Math.PI, huge: Infinity }[node.name] ?? null;
    if (node.t === "Name") return this.number(this.settled(node), deep + 1);
    return null;
  }

  string(node, deep = 0) {
    node = bare(node);
    if (!node || deep > 6) return null;
    if (node.t === "Str") return node.value;
    if (node.t === "Name") return this.string(this.settled(node), deep + 1);
    if (node.t === "Bin" && node.op === "..") {
      const a = this.string(node.a, deep + 1), b = a === null ? null : this.string(node.b, deep + 1);
      return b === null ? null : a + b;
    }
    return null;
  }

  // Classes

  classOfType(type) {
    if (!type) return null;
    if (type.t === "TOpt") return this.classOfType(type.of);
    if (type.t === "TName" && !type.prefix && !this.aliases.has(type.name) && this.api.has(type.name)) return type.name;
    if (type.t === "TUnion" && type.kind === "|") {
      const list = type.list.filter((one) => !(one.t === "TConst" && one.value === "nil")).map((one) => this.classOfType(one));
      return list.length === 1 ? list[0] : null;
    }
    return null;
  }

  // The class of a value ("Part", "Players"), or null. It may be a class above the real one: a BasePart can be a Part.
  classOf(node, deep = 0) {
    if (!node || deep > 12) return null;
    if (this.classes.has(node)) return this.classes.get(node);
    this.classes.set(node, null); // against going in circles
    const found = this.findClass(node, deep + 1);
    const real = found && this.api.has(found) ? found : null;
    this.classes.set(node, real);
    return real;
  }

  findClass(node, deep) {
    const { api } = this;
    switch (node.t) {
      case "Paren": return this.classOf(node.a, deep);
      case "Cast": return node.type.t === "TName" && node.type.name === "any" ? null : this.classOfType(node.type) ?? null;
      case "Bin": {
        if (node.op !== "or" && node.op !== "and") return null;
        const a = this.classOf(node.a, deep), b = this.classOf(node.b, deep);
        return node.op === "and" ? b : a && b ? (api.isA(a, b) ? b : api.isA(b, a) ? a : null) : null;
      }
      case "Name": return this.classOfName(node, deep);
      case "Member": {
        const of = this.classOf(node.obj, deep);
        if (!of) return null;
        const member = api.member(of, node.name);
        if (member?.kind === "P") return api.has(member.type) ? member.type : null;
        if (of === "DataModel" && api.marks(node.name).includes("s")) return node.name;
        return null;
      }
      case "Call": {
        if (!node.method) {
          return ["Instance.new", "Instance.fromExisting"].includes(dotted(node.fn)) ? (dotted(node.fn) === "Instance.new" ? this.string(node.args[0]) : this.classOf(node.args[0], deep)) : null;
        }
        const name = node.method;
        if (name === "GetService" || name === "FindService") return this.string(node.args[0]);
        if (/^FindFirst(Child|Ancestor|Descendant)?(OfClass|WhichIsA)$/.test(name)) return this.string(node.args[0]);
        const of = this.classOf(node.obj, deep);
        if (!of) return null;
        if (name === "Clone") return of;
        const back = api.member(of, name)?.type.split("->")[1];
        return back && api.has(back) && back !== "Instance" ? back : back === "Instance" ? "Instance" : null;
      }
      default: return null;
    }
  }

  classOfName(node, deep) {
    const { decl } = node;
    if (!decl) return { game: "DataModel", workspace: "Workspace", Workspace: "Workspace", script: "LuaSourceContainer" }[node.name] ?? null;
    let found = this.classOfType(decl.type);
    if (!found && decl.kind === "local" && !decl.type) {
      const values = [decl.init, ...decl.writes.map((spot) => spot.value)].filter((value) => value && !(value.t === "Const" && value.value === null));
      const list = values.map((value) => this.classOf(value, deep));
      if (list.length && list.every((one) => one && one === list[0])) found = list[0];
    }
    if (!found && decl.kind === "param" && !decl.type) found = this.classOfParam(decl, deep);
    if (!found && decl.kind === "loop" && !decl.type) found = this.classOfLoop(decl, deep);
    return this.narrowed(node, decl, found) ?? found;
  }

  // the functions a value is handed to:  event:Connect(fn)
  usesOf(fn) {
    const list = [];
    const add = (node) => node.up?.t === "Call" && node.up.args.includes(node) && list.push({ call: node.up, index: node.up.args.indexOf(node) });
    add(fn);
    const decl = fn.up?.t === "LocalFn" ? fn.up.decl : fn.up?.t === "Local" ? fn.up.decls[fn.up.values.indexOf(fn)] : null;
    for (const read of decl?.reads ?? []) add(read);
    if (fn.up?.t === "Fn") {
      const path = dotted(fn.up.target);
      for (const one of this.all("Member")) if (one !== fn.up.target && dotted(one) === path) add(one);
    }
    return list;
  }

  classOfParam(decl, deep) {
    for (const { call } of this.usesOf(decl.of)) {
      if (!call.method || !["Connect", "Once", "ConnectParallel"].includes(call.method)) {
        if (call.method === "listen" && decl.index === 0) return "Player";
        continue;
      }
      const event = bare(call.obj);
      if (event?.t !== "Member") {
        if (event?.t === "Call" && ["GetInstanceAddedSignal", "GetInstanceRemovedSignal"].includes(event.method)) return "Instance";
        continue;
      }
      const of = this.classOf(event.obj, deep), member = of && this.api.member(of, event.name);
      if (member?.kind === "E") return member.type.split(",")[decl.index]?.replace(/\?$/, "") ?? null;
      if (["PlayerAdded", "PlayerRemoving"].includes(event.name) && decl.index === 0) return "Player";
    }
    return null;
  }

  classOfLoop(decl, deep) {
    if (decl.index !== 1 || !decl.loop.values) return null;
    let source = bare(decl.loop.values[0]);
    if (source?.t === "Call" && !source.method && ["ipairs", "pairs"].includes(dotted(source.fn))) source = bare(source.args[0]);
    if (source?.t === "Name") source = bare(this.settled(source)) ?? source;
    if (source?.t !== "Call" || !source.method) return null;
    if (source.method === "GetPlayers" && this.classOf(source.obj, deep) !== "Team") return "Player";
    if (["GetChildren", "GetDescendants", "GetTagged", "GetPartsInPart", "GetPartBoundsInBox", "GetPartBoundsInRadius", "GetTouchingParts"].includes(source.method)) return source.method.includes("Part") ? "BasePart" : "Instance";
    return null;
  }

  // if thing:IsA("BasePart") then ... end        if not thing:IsA("BasePart") then return end
  narrowed(node, decl, known) {
    if (known && known !== "Instance" && !["PVInstance", "GuiObject", "GuiBase2d", "BasePart", "Model"].includes(known)) return null;
    const asks = (test, wanted) => {
      test = bare(test);
      if (!test) return null;
      if (test.t === "Un" && test.op === "not") return asks(test.a, !wanted);
      if (test.t === "Bin" && test.op === "and" && wanted) return asks(test.a, true) ?? asks(test.b, true);
      if (test.t === "Bin" && test.op === "or" && !wanted) return asks(test.a, false) ?? asks(test.b, false);
      if (!wanted) return null;
      if (test.t === "Call" && test.method === "IsA" && bare(test.obj)?.decl === decl) return this.string(test.args[0]);
      if (test.t === "Bin" && test.op === "==" && test.a.t === "Member" && test.a.name === "ClassName" && test.a.obj.decl === decl) return this.string(test.b);
      return null;
    };
    for (let at = node, up = node.up; up; at = up, up = up.up) {
      if (up.t === "If" || up.t === "IfExpr") {
        const one = up.clauses.find((clause) => clause.body === at || clause.value === at);
        const found = one?.cond && asks(one.cond, true);
        if (found) return found;
      } else if (up.t === "Bin" && up.op === "and" && up.b === at) {
        const found = asks(up.a, true);
        if (found) return found;
      } else if (up.t === "Block") {
        for (const one of up.body) {
          if (one === at) break;
          const last = one.t === "If" && one.clauses.length === 1 && !one.orelse ? one.clauses[0].body.body.at(-1) : null;
          if (last && ["Return", "Continue", "Break"].includes(last.t)) {
            const found = one.clauses[0].cond && asks(one.clauses[0].cond, false);
            if (found) return found;
          }
        }
      }
      if (up === decl.of || up === decl.loop) break;
    }
    return null;
  }

  // Is this node inside a function that is called again and again, or inside a loop?
  within(node, ...kinds) {
    for (let up = node.up; up; up = up.up) if (kinds.includes(up.t)) return up;
    return null;
  }
}

export const know = (text, api) => new Code(text, api);
