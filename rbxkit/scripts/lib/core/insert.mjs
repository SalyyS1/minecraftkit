// Puts one entry into a table of a Luau file, the way a careful person would: behind the last entry, with the same indentation,
// with the comma that was missing. When the table is not found it changes nothing and says so (null), so nobody guesses.
//   addToTable(text, /local ORDER\s*=\s*\{/, '"Shop"')                     { "Coins" }  ->  { "Coins", "Shop" }
//   addToTable(text, /Net\.define\(\{/, 'buy = { from = "client" }')       a new line above the closing bracket

// Steps over texts and comments, so that a bracket inside of them does not count.
function skip(text, at) {
  const two = text.slice(at, at + 2);
  if (two === "--") {
    const long = /^--\[(=*)\[/.exec(text.slice(at, at + 40));
    if (long) { const end = text.indexOf(`]${long[1]}]`, at); return end < 0 ? text.length : end + long[1].length + 2; }
    const end = text.indexOf("\n", at);
    return end < 0 ? text.length : end;
  }
  const long = /^\[(=*)\[/.exec(text.slice(at, at + 40));
  if (long) { const end = text.indexOf(`]${long[1]}]`, at); return end < 0 ? text.length : end + long[1].length + 2; }
  if (text[at] === '"' || text[at] === "'" || text[at] === "`") {
    let i = at + 1;
    while (i < text.length && text[i] !== text[at]) i += text[i] === "\\" ? 2 : 1;
    return i + 1;
  }
  return at;
}

// -> { from, to, last, names, entries, line } of the table that opens at the end of `opening`: `from` is behind "{", `to` is at "}".
//    entries: the text of every entry, names: the names of those written as name = value
export function readTable(text, opening) {
  const hit = opening.exec(text);
  if (!hit) return null;
  const from = hit.index + hit[0].length, names = [], entries = [];
  let depth = 0, last = from, begun = ""; // last: behind the last sign that is no space and no comment
  const close = () => { if (begun.trim()) entries.push(begun.trim()); begun = ""; };
  for (let i = from; i < text.length; ) {
    const next = skip(text, i);
    if (next !== i) {
      const comment = text.startsWith("--", i);
      if (!comment) (last = next), (begun += text.slice(i, next));
      i = next;
      continue;
    }
    const sign = text[i];
    if (sign === "}" && depth === 0) return close(), { from, to: i, last, names, entries, line: text.slice(0, hit.index).split("\n").length };
    if ("{([".includes(sign)) depth++;
    if ("})]".includes(sign)) depth--;
    if (depth === 0) { const name = /^([A-Za-z_]\w*)\s*=(?!=)/.exec(text.slice(i, i + 80)); if (name && !/[\w.]/.test(text[i - 1] ?? "")) names.push(name[1]); }
    if (depth === 0 && (sign === "," || sign === ";")) close(); else begun += sign;
    if (!/\s/.test(sign)) last = i + 1;
    i++;
  }
  return null;
}

export function addToTable(text, opening, entry, comment = "") {
  const table = readTable(text, opening);
  if (!table) return null;
  const { from, to, last } = table, inside = text.slice(from, to), empty = last === from;
  const comma = empty || /[,;]/.test(text[last - 1]) ? "" : ",";
  if (!inside.includes("\n")) {
    const front = empty ? " " : text.slice(from, last) + comma + " ";
    const made = `${text.slice(0, from)}${front}${entry} ${text.slice(to)}`;
    return { text: made, line: table.line };
  }
  const open = text.lastIndexOf("\n", from) + 1, base = /^[\t ]*/.exec(text.slice(open))[0], rows = inside.split("\n").slice(1).filter((row) => row.trim());
  const tab = rows.length > 0 ? /^[\t ]*/.exec(rows[0])[0] : `${base}\t`;
  const head = text.slice(0, last) + comma + text.slice(last, to).replace(/[\t ]*$/, "");
  const made = `${head.endsWith("\n") ? head : `${head}\n`}${tab}${entry},${comment ? ` -- ${comment}` : ""}\n${/[\t ]*$/.exec(text.slice(0, to))[0]}${text.slice(to)}`;
  return { text: made, line: made.slice(0, made.indexOf(entry, last)).split("\n").length };
}
