// Looks through the files of a project for words that matter for the questionnaire and for the safety questions (data/store-page.json).
// It finds things so that nobody forgets them. It decides nothing: a word may be harmless, and what has no word is not found.
import { readFileSync, statSync } from "node:fs";
import { walk } from "../core/files.mjs";

const OURS = /(^|\/)(Kit|kit|gen|out|tests|release)\/|(^|\/)Packages\//;
export const ownFiles = (project) => walk(project.root).map((file) => file.replaceAll("\\", "/")).filter((file) => /\.(luau|lua|json)$/.test(file) && /^(src|world)\//.test(file) && !OURS.test(file));

const plainWord = /^[a-z][a-z ]*$/;
const finder = (sign) => {
  const safe = sign.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return plainWord.test(sign) ? new RegExp(`(?<![A-Za-z])${safe}s?(?![a-z])`, "i") : new RegExp(safe); // ordinary words in any case, names of functions exactly
};

export function openFiles(project) {
  return ownFiles(project).flatMap((file) => { try { return statSync(project.path(file)).size > 2_000_000 ? [] : [{ file, lines: readFileSync(project.path(file), "utf8").split("\n") }]; } catch { return []; } });
}

// list: [{ id, signs }] -> Map id -> [{ file, line, text, sign }]. Notes behind -- do not reach players and are left out.
export function findSigns(files, list, most = 6) {
  const answer = new Map(list.map((one) => [one.id, []])), all = list.map((one) => ({ id: one.id, signs: (one.signs ?? []).map((sign) => [sign, finder(sign)]) }));
  for (const { file, lines } of files) lines.forEach((raw, i) => {
    const line = raw.replace(/--(?!\[\[).*$/, "");
    if (!line.trim()) return;
    for (const { id, signs } of all) {
      const found = answer.get(id);
      if (found.length >= most) continue;
      const hit = signs.find(([, form]) => form.test(line) || form.test(line.replace(/([a-z])([A-Z])/g, "$1 $2")));
      if (hit) found.push({ file, line: i + 1, text: line.trim().slice(0, 110), sign: hit[0] });
    }
  });
  return answer;
}
