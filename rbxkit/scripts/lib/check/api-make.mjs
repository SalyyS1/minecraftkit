// Turns Roblox's own list of the engine (9 MB, new about every week) into the short form the kit carries, and renews it.
//   node api-make.mjs FULL-API-DUMP.json VERSION [OUT]     from a file on the disk (for the makers of the kit)
//   renew({ home })                                        fetches the newest one, at most once a week; keeps the last good copy
// Short form, one text per class, one line per member:   name TAB kind+marks TAB type TAB default TAB better name
//   kind   P property, F function, E event, C callback
//   marks  d old (deprecated)   r read only   n not for scripts   x never read from a file   k only Studio, plugins and
//          Open Cloud may write it   v scripts may not read it   w scripts may not write it   y waits
//   type   of a property; for F, E and C: the types of the arguments, for F and C also "->" and what comes back
import { existsSync, mkdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const VERSION_PAGE = "https://clientsettings.roblox.com/v2/client-version/WindowsStudio64";
const DUMP = (upload) => `https://setup.rbxcdn.com/${upload}-Full-API-Dump.json`;
const WEEK = 7 * 24 * 3600 * 1000;
const NO_DEFAULT = "__api_dump_";

const typeName = (type) => (type.Category === "Enum" ? `Enum.${type.Name}` : type.Name);
const tagsOf = (item) => (item.Tags ?? []).filter((tag) => typeof tag === "string");
const better = (item) => (item.Tags ?? []).find((tag) => typeof tag === "object" && tag.PreferredDescriptorName)?.PreferredDescriptorName ?? "";

function memberLine(member) {
  const tags = tagsOf(member), security = typeof member.Security === "string" ? { Read: member.Security, Write: member.Security } : member.Security ?? {};
  const writes = Array.isArray(member.Capabilities) ? member.Capabilities : member.Capabilities?.Write ?? [];
  const property = member.MemberType === "Property";
  // functions and events of Roblox's own scripts are of no use to anybody who makes a game
  if (!property && !["None", "PluginSecurity"].includes(security.Read)) return null;
  let marks = "";
  if (tags.includes("Deprecated")) marks += "d";
  if (tags.includes("ReadOnly")) marks += "r";
  if (tags.includes("NotScriptable")) marks += "n";
  if (tags.includes("Yields")) marks += "y";
  if (property && !member.Serialization?.CanLoad) marks += "x";
  if (writes.includes("PluginOrOpenCloud")) marks += "k";
  if (security.Read !== "None") marks += "v";
  if (property && security.Write !== "None") marks += "w";
  const args = (member.Parameters ?? []).map((one) => typeName(one.Type) + (one.Default !== undefined ? "?" : "")).join(",");
  const type = property ? typeName(member.ValueType) : member.MemberType === "Event" ? args : `${args}->${typeName(member.ReturnType)}`;
  let value = property ? String(member.Default ?? "") : "";
  if (value.startsWith(NO_DEFAULT) || value.length > 60 || /[^\x20-\x7e]/.test(value)) value = "";
  const prefer = better(member);
  return [member.Name, member.MemberType[0] + marks, type, value, prefer === member.Name ? "" : prefer].join("\t").replace(/\t+$/, "");
}

export function compact(dump, { version, from, date }) {
  const classes = {}, enums = {};
  for (const item of dump.Classes) {
    const tags = tagsOf(item);
    const marks = (tags.includes("Service") ? "s" : "") + (tags.includes("NotCreatable") ? "c" : "") + (tags.includes("Deprecated") ? "d" : "");
    classes[item.Name] = [item.Superclass === "<<<ROOT>>>" ? "" : item.Superclass, marks, item.Members.map(memberLine).filter(Boolean).join("\n"), ...(better(item) ? [better(item)] : [])];
  }
  for (const item of dump.Enums) enums[item.Name] = item.Items.map((one) => `${one.Name}=${one.Value}${tagsOf(one).includes("Deprecated") ? "!" : ""}`).join(" ");
  return { about: "Short form of Roblox's list of the engine, made by scripts/lib/check/api-make.mjs, which explains the marks. Do not edit.", version, date, from, classes, enums };
}

export function write(short, file) {
  mkdirSync(dirname(file), { recursive: true });
  const lines = ["{"];
  for (const key of ["about", "version", "date", "from"]) lines.push(` ${JSON.stringify(key)}: ${JSON.stringify(short[key])},`);
  for (const key of ["classes", "enums"]) {
    const rows = Object.entries(short[key]).map(([name, value]) => `  ${JSON.stringify(name)}: ${JSON.stringify(value)}`);
    lines.push(` ${JSON.stringify(key)}: {`, rows.join(",\n"), key === "classes" ? " }," : " }");
  }
  lines.push("}");
  // first beside it, then in its place: a broken download never replaces a good copy
  writeFileSync(file + ".new", lines.join("\n") + "\n");
  JSON.parse(readFileSync(file + ".new", "utf8"));
  renameSync(file + ".new", file);
}

export const homeCopy = (home) => join(home, "api", "engine.json");

// Gives { state: "fresh" | "renewed" | "kept", say }. Never throws: without network the last good copy stays.
export async function renew({ home, force = false, now = Date.now(), fetcher = fetch }) {
  const file = homeCopy(home), stamp = file + ".asked";
  try {
    const asked = existsSync(stamp) ? statSync(stamp).mtimeMs : 0;
    if (!force && now - asked < WEEK) return { state: "fresh", say: "The list of the engine was renewed less than a week ago." };
    const get = async (address) => {
      const answer = await fetcher(address, { signal: AbortSignal.timeout(60_000) });
      if (!answer.ok) throw new Error(`${address} answered ${answer.status}`);
      return answer.json();
    };
    const { clientVersionUpload: upload, version } = await get(VERSION_PAGE);
    if (!/^version-[0-9a-f]+$/.test(upload ?? "")) throw new Error("the page with the version number has changed");
    mkdirSync(dirname(file), { recursive: true });
    const old = existsSync(file) ? JSON.parse(readFileSync(file, "utf8")).version : "";
    if (old !== version) {
      const short = compact(await get(DUMP(upload)), { version, from: DUMP(upload), date: new Date(now).toISOString().slice(0, 10) });
      if (Object.keys(short.classes).length < 800 || !short.classes.Part) throw new Error("the new list looks incomplete");
      write(short, file);
    }
    writeFileSync(stamp, version + "\n");
    return { state: old === version ? "fresh" : "renewed", version, say: `The list of the engine is version ${version}.` };
  } catch (error) {
    return { state: "kept", say: `The list of the engine could not be renewed (${error.message}). The last good copy is used.` };
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [source, version, out = resolve(dirname(fileURLToPath(import.meta.url)), "../../../data/api/engine.json")] = process.argv.slice(2);
  if (!source || !version) throw new Error("node api-make.mjs FULL-API-DUMP.json VERSION [OUT]");
  const short = compact(JSON.parse(readFileSync(source, "utf8")), { version, from: DUMP("<version>"), date: statSync(source).mtime.toISOString().slice(0, 10) });
  write(short, out);
  console.log(`${out}: ${Object.keys(short.classes).length} classes, ${Object.keys(short.enums).length} enums, ${(statSync(out).size / 1024).toFixed(0)} KB`);
}
