// Writes values of JSON as Luau, so that a game can read them without any parsing.
const WORDS = new Set("and break do else elseif end false for function if in local nil not or repeat return then true until while continue export type".split(" "));

// A text as Luau reads it. Letters like "ầ" stay as they are: Luau files are UTF-8.
export const quote = (text) => `"${String(text).replace(/[\\"]/g, "\\$&").replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/[\u0000-\u001f\u007f]/g, (sign) => `\\x${sign.charCodeAt(0).toString(16).padStart(2, "0")}`)}"`;
const key = (name) => (/^[A-Za-z_]\w*$/.test(name) && !WORDS.has(name) ? name : `[${quote(name)}]`);

// Luau that stands there as it is: new Raw("Vector3.new(1, 2, 3)")
export class Raw { constructor(text) { this.text = text; } }

export function toLuau(value, depth = 0) {
  if (value === null || value === undefined) return "nil";
  if (value instanceof Raw) return value.text;
  if (typeof value === "string") return quote(value);
  if (typeof value !== "object") return String(value);
  const list = Array.isArray(value), rows = list ? value.map((one) => toLuau(one, depth + 1)) : Object.entries(value).filter(([, one]) => one !== null && one !== undefined).map(([name, one]) => `${key(name)} = ${toLuau(one, depth + 1)}`);
  if (rows.length === 0) return "{}";
  const flat = `{ ${rows.join(", ")} }`;
  if (!flat.includes("\n") && flat.length + depth * 4 <= 110) return flat;
  const tab = "\t".repeat(depth + 1);
  return `{\n${rows.map((row) => `${tab}${row},\n`).join("")}${"\t".repeat(depth)}}`;
}
