// Reads Luau source into a tree, so that the rules look at code and not at letters.
//   const { tree, comments } = parse(text)      throws SyntaxFault { line, message } when the text is no Luau
// Every node has t (kind), line, s and e (place in the text). Types are read too: rules use "player: Player".
// It does not check types and does not repair broken code; luau-lsp does the first, the person the second.

export class SyntaxFault extends Error {
  constructor(message, line) {
    super(message);
    this.line = line;
  }
}

const KEYWORDS = new Set("and break do else elseif end false for function if in local nil not or repeat return then true until while".split(" "));
const THREE = new Set(["...", "..=", "//="]);
const TWO = new Set(["==", "~=", "<=", ">=", "..", "+=", "-=", "*=", "/=", "%=", "^=", "::", "->", "//"]);
const ONE = new Set("+-*/%^#<>=(){}[];:,.?|&@".split(""));
const COMPOUND = new Set(["+=", "-=", "*=", "/=", "//=", "%=", "^=", "..="]);
const BINARY = {
  or: [1, 1], and: [2, 2], "<": [3, 3], ">": [3, 3], "<=": [3, 3], ">=": [3, 3], "~=": [3, 3], "==": [3, 3],
  "..": [9, 8], "+": [10, 10], "-": [10, 10], "*": [11, 11], "/": [11, 11], "//": [11, 11], "%": [11, 11], "^": [14, 13],
};
const UNARY = 12;
const letter = (c) => (c >= 97 && c <= 122) || (c >= 65 && c <= 90) || c === 95;
const digit = (c) => c >= 48 && c <= 57;

function unescape(text, line) {
  if (!text.includes("\\")) return text;
  return text.replace(/\\(?:u\{([0-9a-fA-F]+)\}|x([0-9a-fA-F]{2})|z\s*|(\d{1,3})|(\r\n|[\s\S]))/g, (all, unicode, hex, decimal, plain) => {
    if (unicode) return parseInt(unicode, 16) <= 0x10ffff ? String.fromCodePoint(parseInt(unicode, 16)) : "";
    if (hex) return String.fromCharCode(parseInt(hex, 16));
    if (decimal) return String.fromCharCode(Number(decimal) & 255);
    if (plain === undefined) return "";
    return { n: "\n", t: "\t", r: "\r", a: "\x07", b: "\b", f: "\f", v: "\v" }[plain] ?? plain;
  });
}

class Lexer {
  constructor(text) {
    this.text = text;
    this.at = 0;
    this.line = 1;
    this.comments = [];
    if (text.charCodeAt(0) === 0xfeff) this.at = 1;
    if (text.startsWith("#!", this.at)) while (this.at < text.length && text[this.at] !== "\n") this.at++;
  }

  countLines(from, to) {
    for (let i = this.text.indexOf("\n", from); i >= 0 && i < to; i = this.text.indexOf("\n", i + 1)) this.line++;
  }

  // [[ ... ]] and [=[ ... ]=]: gives the text inside, or null when this is no long bracket.
  long() {
    const { text } = this;
    let level = 0, i = this.at + 1;
    while (text[i] === "=") level++, i++;
    if (text[i] !== "[") return null;
    const close = "]" + "=".repeat(level) + "]";
    const end = text.indexOf(close, i + 1);
    if (end < 0) throw new SyntaxFault("a long text or comment is never closed", this.line);
    let from = i + 1;
    this.countLines(this.at, end);
    if (text[from] === "\r") from++;
    if (text[from] === "\n") from++;
    this.at = end + close.length;
    return text.slice(from, end);
  }

  next() {
    const { text } = this;
    for (;;) {
      const c = text.charCodeAt(this.at);
      if (c === 10) this.line++, this.at++;
      else if (c === 32 || c === 9 || c === 13 || c === 11 || c === 12) this.at++;
      else if (c === 45 && text.charCodeAt(this.at + 1) === 45) this.comment();
      else break;
    }
    const s = this.at, line = this.line;
    if (s >= text.length) return { k: "end", v: "<end of file>", s, e: s, line };
    const c = text.charCodeAt(s);
    if (letter(c)) {
      let i = s + 1;
      while (letter(text.charCodeAt(i)) || digit(text.charCodeAt(i))) i++;
      this.at = i;
      const v = text.slice(s, i);
      return { k: KEYWORDS.has(v) ? "key" : "name", v, s, e: i, line };
    }
    if (digit(c) || (c === 46 && digit(text.charCodeAt(s + 1)))) {
      const found = /0[xX][0-9a-fA-F_]+|0[bB][01_]+|(?:\d[\d_]*)?\.?[\d_]*(?:[eE][+-]?[\d_]+)?/y;
      found.lastIndex = s;
      const raw = found.exec(text)[0];
      this.at = s + raw.length;
      if (letter(text.charCodeAt(this.at))) {
        // 10i and the like: whole numbers with 64 bits
        const tail = /[a-zA-Z0-9_]*/y;
        tail.lastIndex = this.at;
        if (tail.exec(text)[0] !== "i") throw new SyntaxFault("this number is not written correctly", line);
        this.at++;
      }
      return { k: "num", v: Number(raw.replace(/_/g, "")), raw, s, e: this.at, line };
    }
    if (c === 34 || c === 39) return this.quoted(c, s, line);
    if (c === 96) return this.interpolated(s, line);
    if (c === 91 && (text[s + 1] === "[" || text[s + 1] === "=")) {
      const v = this.long();
      if (v !== null) return { k: "str", v, s, e: this.at, line, long: true };
    }
    for (const [size, set] of [[3, THREE], [2, TWO], [1, ONE]]) {
      const v = text.slice(s, s + size);
      if (v.length === size && set.has(v)) {
        this.at = s + size;
        return { k: "op", v, s, e: this.at, line };
      }
    }
    throw new SyntaxFault(`the sign "${String.fromCodePoint(text.codePointAt(s))}" does not belong here`, line);
  }

  comment() {
    const s = this.at, line = this.line;
    this.at += 2;
    let v = this.text[this.at] === "[" ? this.long() : null;
    if (v === null) {
      let end = this.text.indexOf("\n", this.at);
      if (end < 0) end = this.text.length;
      v = this.text.slice(this.at, end).replace(/\r$/, "");
      this.at = end;
    }
    this.comments.push({ v, line, s, e: this.at });
  }

  quoted(quote, s, line) {
    const { text } = this;
    let i = s + 1;
    for (;;) {
      const c = text.charCodeAt(i);
      if (c === quote) break;
      if (c === 92) {
        if (text[i + 1] === "z") {
          i += 2;
          while (/\s/.test(text[i] ?? "")) text[i] === "\n" && this.line++, i++;
          continue;
        }
        if (text[i + 1] === "\r" && text[i + 2] === "\n") i++;
        if (text[i + 1] === "\n") this.line++;
        i += 2;
        continue;
      }
      if (i >= text.length || c === 10) throw new SyntaxFault("a text in quotes is never closed", line);
      i++;
    }
    this.at = i + 1;
    return { k: "str", v: unescape(text.slice(s + 1, i), line), s, e: this.at, line };
  }

  // `Hello {name}`: gives the piece up to the first { or the closing sign. The parser reads the value and calls it again.
  interpolated(s, line, from = s + 1) {
    const { text } = this;
    let i = from;
    for (;;) {
      const c = text.charCodeAt(i);
      if (i >= text.length) throw new SyntaxFault("a text in backticks is never closed", line);
      if (c === 92) {
        if (text[i + 1] === "z") {
          i += 2;
          while (/\s/.test(text[i] ?? "")) text[i] === "\n" && this.line++, i++;
          continue;
        }
        if (text[i + 1] === "\r" && text[i + 2] === "\n") i++;
        if (text[i + 1] === "\n") this.line++;
        i += text.startsWith("u{", i + 1) ? 3 : 2;
      } else if (c === 96 || c === 123) break;
      else if (c === 10) throw new SyntaxFault("a text in backticks is never closed", line);
      else i++;
    }
    this.at = i + 1;
    return { k: "interp", v: unescape(text.slice(from, i), line), open: text[i] === "{", s, e: this.at, line };
  }
}

class Parser {
  constructor(text) {
    this.lexer = new Lexer(text);
    this.last = { e: 0, line: 1 };
    this.now = this.lexer.next();
    this.depth = 0;
  }

  step() {
    this.last = this.now;
    this.now = this.lexer.next();
    return this.last;
  }

  peek() {
    const { at, line } = this.lexer, comments = this.lexer.comments.length;
    const token = this.lexer.next();
    this.lexer.at = at;
    this.lexer.line = line;
    this.lexer.comments.length = comments;
    return token;
  }

  is(v) {
    return this.now.v === v && (this.now.k === "op" || this.now.k === "key");
  }

  word(v) {
    return this.now.k === "name" && this.now.v === v;
  }

  take(v) {
    return this.is(v) ? this.step() : null;
  }

  need(v, open) {
    if (this.is(v)) return this.step();
    throw new SyntaxFault(`"${v}" is missing before "${this.now.v}"${open ? `, for the "${open.v}" in line ${open.line}` : ""}`, this.now.line);
  }

  name() {
    if (this.now.k === "name") return this.step();
    throw new SyntaxFault(`a name is missing before "${this.now.v}"`, this.now.line);
  }

  node(t, from, more) {
    return Object.assign({ t, line: from.line, s: from.s, e: this.last.e }, more);
  }

  // Statements

  block(...ends) {
    const from = this.now, body = [];
    if (++this.depth > 180) throw new SyntaxFault("the blocks are nested too deeply", from.line);
    while (this.now.k !== "end" && !(this.now.k === "key" && ["end", "else", "elseif", "until"].includes(this.now.v))) {
      const statement = this.statement();
      body.push(statement);
      this.take(";");
      if (statement.t === "Return" || statement.t === "Break" || statement.t === "Continue") break;
    }
    this.depth--;
    if (ends.length && !ends.some((end) => this.is(end))) this.need(ends[0]);
    return this.node("Block", from, { body });
  }

  statement() {
    const from = this.now;
    if (from.k === "key") {
      switch (from.v) {
        case "if": return this.ifStatement();
        case "while": {
          this.step();
          const test = this.condition();
          this.need("do");
          const body = this.block("end");
          this.need("end", from);
          return this.node("While", from, { ...test, body });
        }
        case "do": {
          this.step();
          const body = this.block("end");
          this.need("end", from);
          return this.node("Do", from, { body });
        }
        case "for": return this.forStatement();
        case "repeat": {
          this.step();
          const body = this.block("until");
          this.need("until", from);
          return this.node("Repeat", from, { body, cond: this.expr() });
        }
        case "function": return this.functionStatement([]);
        case "local": return this.localStatement([]);
        case "return": {
          this.step();
          const values = this.now.k === "end" || this.is(";") || ["end", "else", "elseif", "until"].some((v) => this.is(v)) ? [] : this.exprs();
          return this.node("Return", from, { values });
        }
        case "break": return this.step(), this.node("Break", from);
      }
    }
    if (this.is("@")) {
      const attributes = this.attributes();
      if (this.is("local") || this.word("const")) return this.localStatement(attributes);
      if (this.word("export")) {
        this.step();
        return this.is("local") || this.word("const") ? this.localStatement(attributes, true) : this.exportFunction(from, attributes);
      }
      return this.functionStatement(attributes);
    }
    if (from.k === "name") {
      const more = from.v === "type" || from.v === "export" || from.v === "continue" || from.v === "const" ? this.peek() : null;
      if (from.v === "type" && more.k === "name") return this.typeStatement(false);
      if (from.v === "type" && more.k === "key" && more.v === "function") return this.typeStatement(false);
      if (from.v === "const" && (more.k === "name" || (more.k === "key" && more.v === "function"))) return this.localStatement([]);
      if (from.v === "export") {
        if (more.k === "name" && more.v === "type") return this.step(), this.typeStatement(true);
        if ((more.k === "key" && more.v === "local") || (more.k === "name" && more.v === "const")) return this.step(), this.localStatement([], true);
        if (more.k === "key" && more.v === "function") return this.step(), this.exportFunction(from, []);
      }
      if (from.v === "continue" && !(more.k === "op" && [".", ":", "(", "{", "[", "=", ","].includes(more.v)) && !(more.k === "op" && COMPOUND.has(more.v)) && more.k !== "str") {
        this.step();
        return this.node("Continue", from);
      }
    }
    const first = this.suffixed();
    if (this.is(",") || this.is("=")) {
      const targets = [first];
      while (this.take(",")) targets.push(this.suffixed());
      this.need("=");
      return this.node("Assign", from, { targets, values: this.exprs() });
    }
    if (this.now.k === "op" && COMPOUND.has(this.now.v)) {
      const op = this.step().v;
      return this.node("Compound", from, { op, target: first, value: this.expr() });
    }
    if (first.t !== "Call") throw new SyntaxFault("this line does nothing: a call or an assignment is missing", from.line);
    return this.node("Do1", from, { call: first });
  }

  condition() {
    if (this.is("local") || (this.word("const") && this.peek().k === "name")) {
      const from = this.step();
      const names = this.bindings();
      this.need("=");
      return { local: this.node("Local", from, { names, values: this.exprs() }), cond: null };
    }
    return { cond: this.expr() };
  }

  ifStatement() {
    const from = this.step(), clauses = [];
    let orelse = null, at = from;
    for (;;) {
      const test = this.condition();
      this.need("then", at);
      clauses.push({ ...test, body: this.block("end", "else", "elseif"), line: at.line });
      if (this.is("elseif")) at = this.step();
      else {
        if (this.take("else")) orelse = this.block("end");
        this.need("end", from);
        return this.node("If", from, { clauses, orelse });
      }
    }
  }

  forStatement() {
    const from = this.step(), names = this.bindings();
    if (names.length === 1 && this.take("=")) {
      const first = this.expr();
      this.need(",");
      const last = this.expr(), by = this.take(",") ? this.expr() : null;
      this.need("do");
      const body = this.block("end");
      this.need("end", from);
      return this.node("For", from, { names, first, last, by, body });
    }
    this.need("in");
    const values = this.exprs();
    this.need("do");
    const body = this.block("end");
    this.need("end", from);
    return this.node("ForIn", from, { names, values, body });
  }

  functionStatement(attributes) {
    const from = this.need("function"), start = this.name();
    let target = { t: "Name", name: start.v, line: start.line, s: start.s, e: start.e }, method = false;
    while (this.is(".") || this.is(":")) {
      method = this.step().v === ":";
      const part = this.now.k === "key" ? this.step() : this.name();
      target = this.node("Member", target, { obj: target, name: part.v, at: part.line });
      if (method) break;
    }
    return this.node("Fn", from, { target, fn: this.functionBody(from, method, attributes) });
  }

  exportFunction(from, attributes) {
    this.need("function");
    const name = this.name();
    return this.node("LocalFn", from, { name: name.v, at: name.line, exported: true, fn: this.functionBody(from, false, attributes) });
  }

  localStatement(attributes, exported = false) {
    const from = this.step();
    if (this.is("function")) {
      this.step();
      const name = this.name();
      return this.node("LocalFn", from, { name: name.v, at: name.line, exported, fn: this.functionBody(from, false, attributes) });
    }
    const names = this.bindings();
    return this.node("Local", from, { names, values: this.take("=") ? this.exprs() : [], exported });
  }

  typeStatement(exported) {
    const from = this.step();
    if (this.is("function")) {
      this.step();
      const name = this.name();
      return this.node("TypeFn", from, { name: name.v, exported, fn: this.functionBody(from, false, []) });
    }
    const name = this.name();
    this.generics(true);
    this.need("=");
    return this.node("Type", from, { name: name.v, exported, type: this.type() });
  }

  attributes() {
    const list = [];
    while (this.is("@")) {
      this.step();
      if (this.take("[")) {
        do {
          list.push(this.name().v);
          if (this.is("(")) this.callArgs();
          else if (this.is("{")) this.table();
          else if (this.now.k === "str") this.step();
        } while (this.take(","));
        this.need("]");
      } else list.push(this.now.k === "key" ? this.step().v : this.name().v);
    }
    return list;
  }

  bindings() {
    const list = [];
    do {
      const name = this.name();
      list.push({ name: name.v, line: name.line, s: name.s, e: name.e, type: this.take(":") ? this.type() : null });
    } while (this.take(","));
    return list;
  }

  functionBody(from, self, attributes = []) {
    this.generics(false);
    const open = this.need("("), params = [];
    let vararg = false;
    while (!this.is(")")) {
      if (this.take("...")) {
        vararg = true;
        if (this.take(":")) this.typeOrPack();
        break;
      }
      const name = this.name();
      params.push({ name: name.v, line: name.line, s: name.s, e: name.e, type: this.take(":") ? this.type() : null });
      if (!this.take(",")) break;
    }
    this.need(")", open);
    const returns = this.take(":") ? this.returnType() : null;
    const body = this.block("end");
    this.need("end", from);
    return this.node("Function", from, { params, vararg, self, attributes, returns, body });
  }

  // Values

  exprs() {
    const list = [this.expr()];
    while (this.take(",")) list.push(this.expr());
    return list;
  }

  expr(limit = 0) {
    const from = this.now;
    if (++this.depth > 400) throw new SyntaxFault("this line is nested too deeply", from.line);
    let left;
    if (this.is("not") || this.is("-") || this.is("#")) {
      const op = this.step().v;
      left = this.node("Un", from, { op, a: this.expr(UNARY) });
      left.e = this.last.e;
    } else left = this.simple();
    for (;;) {
      const op = this.now.k === "op" || this.now.k === "key" ? BINARY[this.now.v] : undefined;
      if (!op || op[0] <= limit) break;
      const sign = this.step().v;
      const b = this.expr(op[1]);
      left = { t: "Bin", line: from.line, s: from.s, e: this.last.e, op: sign, a: left, b };
    }
    this.depth--;
    return left;
  }

  simple() {
    const from = this.now;
    let value;
    if (from.k === "num") this.step(), (value = this.node("Num", from, { value: from.v, raw: from.raw }));
    else if (from.k === "str") this.step(), (value = this.node("Str", from, { value: from.v, long: from.long }));
    else if (from.k === "interp") value = this.interpolated();
    else if (this.is("nil") || this.is("true") || this.is("false")) this.step(), (value = this.node("Const", from, { value: { nil: null, true: true, false: false }[from.v] }));
    else if (this.is("...")) this.step(), (value = this.node("Vararg", from));
    else if (this.is("{")) value = this.table();
    else if (this.is("function")) this.step(), (value = this.functionBody(from, false));
    else if (this.is("@")) {
      const attributes = this.attributes();
      this.need("function");
      value = this.functionBody(from, false, attributes);
    } else if (this.is("if")) value = this.ifExpr();
    else value = this.suffixed();
    while (this.is("::")) {
      this.step();
      value = this.node("Cast", from, { a: value, type: this.type() });
    }
    return value;
  }

  ifExpr() {
    const from = this.step(), clauses = [];
    for (;;) {
      const test = this.condition();
      this.need("then", from);
      clauses.push({ ...test, value: this.expr() });
      if (this.take("elseif")) continue;
      this.need("else", from);
      return this.node("IfExpr", from, { clauses, orelse: this.expr() });
    }
  }

  interpolated() {
    const from = this.now, strings = [from.v], values = [];
    let piece = from;
    while (piece.open) {
      this.step();
      values.push(this.expr());
      if (!this.is("}")) this.need("}");
      // the lexer stands right behind the closing bracket: go on inside the text
      piece = this.lexer.interpolated(from.s, from.line, this.now.e);
      strings.push(piece.v);
      this.now = piece;
    }
    this.last = piece;
    this.now = this.lexer.next();
    if (!values.length) return this.node("Str", from, { value: strings[0] });
    return this.node("Interp", from, { strings, values });
  }

  table() {
    const from = this.need("{"), items = [];
    while (!this.is("}")) {
      const at = this.now;
      if (this.is("[")) {
        this.step();
        const key = this.expr();
        this.need("]");
        this.need("=");
        items.push({ kind: "key", key, value: this.expr(), line: at.line });
      } else if (this.now.k === "name" && this.peek().v === "=" && this.peek().k === "op") {
        this.step();
        this.step();
        items.push({ kind: "name", name: at.v, value: this.expr(), line: at.line, s: at.s, e: at.e });
      } else items.push({ kind: "item", value: this.expr(), line: at.line });
      if (!this.take(",") && !this.take(";")) break;
    }
    this.need("}", from);
    return this.node("Table", from, { items });
  }

  suffixed() {
    const from = this.now;
    let value;
    if (this.take("(")) {
      const inside = this.expr();
      this.need(")", from);
      value = this.node("Paren", from, { a: inside });
    } else {
      if (from.k !== "name") throw new SyntaxFault(`a value is missing before "${from.v}"`, from.line);
      this.step();
      value = this.node("Name", from, { name: from.v });
    }
    for (;;) {
      if (this.is(".")) {
        this.step();
        const name = this.now.k === "key" ? this.step() : this.name();
        value = this.node("Member", from, { obj: value, name: name.v, at: name.line });
      } else if (this.is("[")) {
        const open = this.step(), key = this.expr();
        this.need("]", open);
        value = this.node("Index", from, { obj: value, key });
      } else if (this.is(":")) {
        this.step();
        const name = this.now.k === "key" ? this.step() : this.name();
        this.typeArguments();
        const args = this.callArgs();
        value = this.node("Call", from, { obj: value, method: name.v, at: name.line, args });
      } else if (this.is("<") && this.lexer.text[this.now.e] === "<" && this.explicitTypes()) continue;
      else if (this.is("(") || this.is("{") || this.now.k === "str" || this.now.k === "interp") {
        const at = this.now.line;
        value = this.node("Call", from, { fn: value, at, args: this.callArgs() });
      } else return value;
      value.e = this.last.e;
    }
  }

  // name<<number>>(1): only when it closes with >>, else it is a comparison
  explicitTypes() {
    return this.typeArguments();
  }

  typeArguments() {
    if (!(this.is("<") && this.lexer.text[this.now.e] === "<")) return false;
    this.step();
    this.step();
    if (!this.is(">")) do this.typeOrPack(); while (this.take(","));
    this.need(">");
    this.need(">");
    return true;
  }

  callArgs() {
    if (this.now.k === "str" || this.now.k === "interp") return [this.now.k === "str" ? this.node2(this.step()) : this.interpolated()];
    if (this.is("{")) return [this.table()];
    const open = this.need("("), args = this.is(")") ? [] : this.exprs();
    this.need(")", open);
    return args;
  }

  node2(token) {
    return { t: "Str", line: token.line, s: token.s, e: token.e, value: token.v, long: token.long };
  }

  // Types

  generics(defaults) {
    if (!this.take("<")) return;
    while (!this.is(">")) {
      this.name();
      this.take("...");
      if (defaults && this.take("=")) this.typeOrPack();
      if (!this.take(",")) break;
    }
    this.need(">");
  }

  returnType() {
    if (this.is("(")) return this.type(true);
    if (this.take("...")) return this.type();
    const type = this.type(true);
    this.take("...");
    return type;
  }

  typeOrPack() {
    if (this.take("...")) return this.type();
    const type = this.type(true);
    this.take("...");
    return type;
  }

  type(pack = false) {
    const from = this.now, list = [];
    if (++this.depth > 400) throw new SyntaxFault("this type is nested too deeply", from.line);
    let sign = this.take("|") ?? this.take("&"), kind = sign?.v ?? null, optional = false;
    do {
      list.push(this.simpleType(pack));
      while (this.take("?")) optional = true;
      if (this.is("|") || this.is("&")) kind ??= this.now.v;
    } while (this.take("|") || this.take("&"));
    this.depth--;
    const type = list.length === 1 ? list[0] : this.node("TUnion", from, { list, kind });
    if (optional) return this.node("TOpt", from, { of: type });
    return type;
  }

  simpleType(pack) {
    const from = this.now;
    if (from.k === "str") return this.step(), this.node("TStr", from, { value: from.v });
    if (from.k === "interp") return this.interpolated(), this.node("TStr", from, { value: "" });
    if (this.is("nil") || this.is("true") || this.is("false")) return this.step(), this.node("TConst", from, { value: from.v });
    if (this.is("{")) return this.tableType();
    if (this.is("(") || this.is("<")) return this.functionType(pack);
    const first = this.name();
    if (first.v === "typeof" && this.is("(")) {
      this.step();
      const value = this.expr();
      this.need(")");
      return this.node("TTypeof", from, { value });
    }
    let name = first.v, prefix = null;
    if (this.take(".")) (prefix = name), (name = this.name().v);
    const args = [];
    if (this.is("<")) {
      this.step();
      while (!this.is(">")) {
        args.push(this.typeOrPack());
        if (!this.take(",")) break;
      }
      this.need(">");
    }
    return this.node("TName", from, { name, prefix, args });
  }

  tableType() {
    const from = this.need("{"), props = [];
    let indexer = null, array = null;
    while (!this.is("}")) {
      const at = this.now;
      if ((this.word("read") || this.word("write")) && ((this.peek().k === "name") || (this.peek().k === "op" && this.peek().v === "["))) this.step();
      if (this.take("[")) {
        const key = this.type();
        this.need("]");
        this.need(":");
        const value = this.type();
        if (key.t === "TStr") props.push({ name: key.value, type: value, line: at.line });
        else indexer = { key, value };
      } else if (this.now.k === "name" && this.peek().k === "op" && this.peek().v === ":") {
        const name = this.step();
        this.step();
        props.push({ name: name.v, type: this.type(), line: at.line });
      } else {
        array = this.type();
        break;
      }
      if (!this.take(",") && !this.take(";")) break;
    }
    this.need("}", from);
    return this.node("TTable", from, { props, indexer, array });
  }

  functionType(pack) {
    const from = this.now;
    this.generics(false);
    const open = this.need("("), params = [];
    let named = false;
    while (!this.is(")")) {
      if (this.take("...")) {
        params.push(this.type());
        break;
      }
      if (this.now.k === "name" && this.peek().k === "op" && this.peek().v === ":") this.step(), this.step(), (named = true);
      const type = this.type(true);
      if (this.take("...")) type.pack = true;
      params.push(type);
      if (!this.take(",")) break;
    }
    this.need(")", open);
    if (this.take("->")) return this.node("TFn", from, { params, returns: this.returnType() });
    if (params.length === 1 && !named && !params[0].pack) return params[0];
    if (pack) return this.node("TPack", from, { list: params });
    // pcall(...) :: (boolean, any)   is no Luau: a cast takes one type, not a list
    throw new SyntaxFault(`after this list of types "->" is needed: a list in brackets is only the start of a function type`, this.now.line);
  }
}

export function parse(text) {
  const parser = new Parser(text);
  const tree = parser.block();
  if (parser.now.k !== "end") throw new SyntaxFault(`"${parser.now.v}" does not belong here`, parser.now.line);
  return { tree, comments: parser.lexer.comments };
}
