// A single file (rbx check FILE) can be read in two ways, and only the person knows which one is right:
//   foreign   a model or place of somebody else. The question is: may this come into the game? This is the usual reading, because it is
//             the careful one: a mistake here costs a sentence, the other way round it lets a back door in.
//   mine      the person's own game, made in Studio (--mine). The question is: what has to be repaired, and in which order?
// The rules and what they find are the same in both. Only the advice and the last sentences differ, and the first one says which it was.
export const firstLine = (name, { mine }) => (mine ? `Read as the person's own game: ${name}. What is found is there to be repaired, not to be thrown away.` : `Read as a file of somebody else: ${name}. Is it the person's own game? Then: rbx check ${/\s/.test(name) ? `"${name}"` : name} --mine`);

// A place file has no project around it, so what a project writes into a file is set in Studio here.
export function adviceFor(row, { mine }) {
  let todo = row.do;
  if (!todo) return row;
  todo = todo.replace(/Write "(\w+)": ("?)([^"]+?)\2 at "(\w+)" in default\.project\.json/g, (_, name, __, value, service) => `In Studio: choose ${service} in the Explorer and set ${name} to ${{ true: "on", false: "off" }[value] ?? value} in the Properties`);
  todo = todo.replace(/Set it in default\.project\.json\./, "Set it in Studio, in the Properties.").replace(/Move it to src\/ServerScriptService/, "Move it to ServerScriptService").replace(/Move it to src\/ReplicatedStorage\/Client/, "Move it to StarterPlayerScripts, as a LocalScript");
  if (mine && row.name === "foreign") todo = todo.replace(/Delete the script, take another model/, "Take this script out of the game, and look which model brought it");
  return { ...row, do: todo };
}

const SAVES = new Set(["failed-load", "no-last-save", "save-by-name", "no-pcall"]);

export function verdict(result, name, { mine }) {
  const bad = result.rows.filter((row) => row.state === "bad"), has = (test) => bad.some(test), behind = has((row) => ["foreign", "secrets"].includes(row.name));
  const eyes = result.look ? ` ${result.look === 1 ? "1 thing" : `${result.look} things`} to look at.` : "";
  if (mine) {
    if (!bad.length) return [`Nothing to repair was found.${eyes}`];
    const order = [behind && "scripts that came from outside and do something behind your back", has((row) => SAVES.has(row.rule)) && "what loses saves", has((row) => row.name === "messages") && "what lets cheaters in", has((row) => !["foreign", "secrets", "messages"].includes(row.name) && !SAVES.has(row.rule)) && "the rest, as far as it is wanted"].filter(Boolean);
    return [`${bad.length} to repair.${eyes}`, `${order.length > 1 || behind ? `In this order: ${order.map((words, i) => `${i + 1}. ${words}`).join("; ")}. ` : ""}Keep a copy of the file first, and delete no script that belongs to the game.`];
  }
  if (behind) return [`Do not take ${name} as it is: it does something behind your back. Delete the scripts named above, or take another one.`];
  if (has((row) => row.name === "messages")) return [`The scripts of ${name} believe everything a player's device sends. Take the things without the scripts, or repair the lines named above first.`];
  if (bad.length) return [`${bad.length} to repair before it comes into a game.${eyes}`];
  return [`Nothing to repair was found in ${name}.${eyes}`];
}
