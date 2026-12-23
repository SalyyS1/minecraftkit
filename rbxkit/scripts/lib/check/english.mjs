// Reads every text of the game the way a careful proof-reader does: forgotten placeholders, spelling, a second language
// in between, numbers nobody can read. It knows only mistakes, no dictionary: a strange word may be a name you invented.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";
import { VALUE } from "./texts.mjs";

const PLACEHOLDER = /^(button|label|text ?label|text ?button|text ?box|text|title|subtitle|description|placeholder|item name|item description|your text here|insert .{0,20}here|enter text here|sample text|example text|new text|lorem ipsum.*|asdf\w*|xxx+|todo.*|tbd|tba|fixme.*|untitled|my (new )?game|game name|name here|price here)[.!:]?$/i;
const AN_EXCEPTIONS = /^(hour|honest|honou?r|heir|herb|x|mvp|npc|fps|led|sos|ufo|rpg|r\d)/i;
const A_EXCEPTIONS = /^(uni|use|usual|usurp|user|eu|ewe|one|once|ouija|u$|ufo|utopi|ubiq|uk)/i;
const TWICE = new Set("a an the to of in on at is it its are and or for your you we he she they this will with from be can has have not".split(" "));
const GENERIC = [
  [/^(epic|legendary|mega|super|ultimate|cool|awesome|magic|basic|common|rare|best) (sword|gun|pet|hat|potion|item|weapon|armou?r|shield|staff|bow|axe|coins?|gems?|egg|blade|wand|boots)$/i, "Everybody has this name."],
  [/^(item|zone|area|quest|npc|enemy|mob|monster|pet|sword|weapon|map|world|shop|island|upgrade)\s*#?\d+$/i, "A number is no name."],
  [/^welcome to (the|my|our) (game|experience|world)[.!]*$/i, "This greeting says nothing about your game."],
];
const VIETNAMESE = /[ăđơưĂĐƠƯ\u1ea0-\u1ef9]/;
const VIETNAMESE_PLAIN = new Set(["khong", "duoc", "nguoi", "cua", "nhiem", "thoat", "choi", "vang", "tien", "thuong", "nhan", "dang", "muon", "phai", "dong", "xu"]);
const OTHER_LETTERS = /[\u0400-\u04ff\u0600-\u06ff\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]/;
const LANGUAGE_WORDS = {
  es: ["jugar", "tienda", "monedas", "comprar", "salir", "nivel", "ganar", "bienvenido", "siguiente", "necesitas"],
  pt: ["jogar", "loja", "moedas", "sair", "comprou", "bem-vindo", "próximo", "voltar", "você"],
  de: ["kaufen", "spielen", "münzen", "zurück", "schließen", "willkommen", "nächste", "du brauchst", "weiter"],
  fr: ["jouer", "acheter", "pièces", "bienvenue", "suivant", "retour", "vous avez", "niveau"],
  id: ["mulai", "beli", "keluar", "selamat datang", "berikutnya"],
};
// one of these words says that a text is meant to be English
const COMMON = new Set("the you your to of in on is are for with it this that and or have can from at get go no new be will has not all my".split(" "));
const LETTERS = /[\p{L}\p{M}'’-]+/gu;

const otherLanguage = (text) => { const line = ` ${(text.toLowerCase().match(LETTERS) ?? []).join(" ")} `; return Object.keys(LANGUAGE_WORDS).find((name) => LANGUAGE_WORDS[name].some((word) => line.includes(` ${word} `))); };
const clean = (text) => text.replaceAll(VALUE, " … ");

export function english({ units, texts, config, signs, place }) {
  const out = [], languages = new Set([config?.languages ?? "en"].flat().concat(config?.languages?.length === 0 ? "en" : []).map((one) => String(one).slice(0, 2).toLowerCase()));
  const typos = signs.english.typos, seen = new Set();
  const add = (one, rule, say, todo, more = {}) => {
    const key = `${rule}|${one.file ?? one.path}|${one.line}|${say}`;
    if (seen.has(key)) return;
    seen.add(key);
    out.push(finding(rule, { file: one.file ?? null, line: one.line ?? null, path: one.path, say, do: todo, ...more }));
  };
  const short = (text) => `"${clean(text).replace(/\s+/g, " ").trim().slice(0, 60)}${clean(text).trim().length > 60 ? "..." : ""}"`;
  const others = texts.some((one) => VIETNAMESE.test(one.text) || OTHER_LETTERS.test(one.text) || otherLanguage(one.text)); // a game that holds texts of another language already
  for (const one of texts) {
    const text = one.text.trim(), plain = clean(text), words = plain.match(LETTERS) ?? [];
    if (!words.length && !/\d/.test(plain)) continue;
    // { name = "Label" } names an object of the screen; only "Item name" and the like can be meant for people
    if (one.kind !== "title" && PLACEHOLDER.test(text) && (one.kind !== "name" || /\s|^(todo|tbd|placeholder)/i.test(text))) {
      add(one, "placeholder", `The player reads ${short(text)}.`);
      continue;
    }
    if (/\b(TODO|FIXME|lorem ipsum)\b/i.test(text)) add(one, "placeholder", `A note was forgotten in ${short(text)}.`);
    // another language
    const small = words.map((word) => word.toLowerCase()), sure = languages.size === 1 && !others || small.some((word) => COMMON.has(word));
    const language = VIETNAMESE.test(text) || small.filter((word) => VIETNAMESE_PLAIN.has(word)).length >= 2 ? "vi" : OTHER_LETTERS.test(text) ? "other" : otherLanguage(text);
    if (language) {
      if (!languages.has(language) && !(language === "other" && languages.size > 1)) add(one, "mixed-language", `${short(text)} is ${language === "vi" ? "Vietnamese" : "not English"}.`);
      continue; // the spelling of another language is not ours to judge
    }
    for (const word of words) {
      const right = typos[word.toLowerCase()];
      if (right) add(one, "typo", `"${word}" in ${short(text)} is spelt wrong.`, `Write "${right}".`);
    }
    for (const [, article, next] of plain.matchAll(/\b(an?)\s+([A-Za-z][\w-]*)/gi)) {
      const vowel = /^[aeiou]/i.test(next);
      // HP, UIShadow, X: names and letters are spoken, not read
      if (!sure || next.length === 1 || /^[A-Z]{2}|[a-z][A-Z]/.test(next)) continue;
      if (article.toLowerCase() === "a" && article !== "A" && vowel && !A_EXCEPTIONS.test(next)) add(one, "typo", `"a ${next}" in ${short(text)} is wrong.`, `Write "an ${next}".`);
      if (article.toLowerCase() === "an" && !vowel && !AN_EXCEPTIONS.test(next)) add(one, "typo", `"an ${next}" in ${short(text)} is wrong.`, `Write "a ${next}".`);
    }
    for (const [, word] of plain.matchAll(/\b([A-Za-z]+)[ \t]+(?=\1\b)/gi)) if (TWICE.has(word.toLowerCase())) add(one, "double-word", `"${word} ${word.toLowerCase()}" stands in ${short(text)}.`);
    if (/—|\s–\s|\s--\s|\*\*/.test(text)) add(one, "dash", `A long dash or stars stand in ${short(text)}.`);
    const generic = one.kind !== "title" && GENERIC.find(([pattern]) => pattern.test(plain.trim()));
    if (generic) add(one, "generic-name", `${short(text)}: ${generic[1].charAt(0).toLowerCase()}${generic[1].slice(1)}`);
    if (/!!+|\?!\?|!\?!/.test(text)) add(one, "shouting", `${short(text)} shouts.`, "One exclamation mark is enough.");
    const number = /(?<![\d.,#x])\d{5,}(?![\d.,]*\d*[a-f])/i.exec(plain);
    if (number && !/^(19|20)\d\d/.test(number[0]) && !/id|code|#/i.test(plain)) add(one, "long-number", `${short(text)} shows a number with ${number[0].length} digits.`);
    if (one.kind === "say" && (words.length > 32 || plain.length > 200)) add(one, "long-text", `This text has ${words.length} words: ${short(text)}.`);
  }
  // label.Text = tostring(coins): fine at 50, unreadable at 1250000
  for (const unit of units) {
    if (unit.side !== "client" || unit.kit || unit.foreign || !unit.code) continue;
    for (const assign of unit.code.all("Assign")) assign.targets.forEach((target, i) => {
      if (target.t !== "Member" || target.name !== "Text") return;
      const value = bare(assign.values[i]);
      const inner = value?.t === "Call" && dotted(value.fn) === "tostring" ? bare(value.args[0]) : value?.t === "Interp" && value.values.length === 1 ? bare(value.values[0]) : null;
      const words = inner ? unit.code.source(inner) : "";
      if (/(coins?|cash|gold|gems?|money|bucks|score|points)\b/i.test(words) && !/format|short|comma|abbrev/i.test(words)) out.push(finding("long-number", { file: unit.file, line: assign.line, say: `The amount "${words.replace(/\s+/g, " ").slice(0, 50)}" is shown digit by digit.` }));
    });
  }
  return out;
}
