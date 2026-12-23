// The things a sentence speaks of, without a dictionary: groups of words after "the", "his", "two", after a preposition or a verb.
//   groupsOf("You carry his towers on your back.")      -> ["towers"]      "back" is part of everybody and needs no card
//   named("towers", wordsOf(["Nail Tower"]))            -> true
// It is meant for one short sentence in plain English. What it misses are bare words after "and" ("pot and spoon"): one of them is enough.
const set = (text) => new Set(text.split(/\s+/));
const OPENS = set("a an the this that these those his her its their your my our one two three four five six seven eight nine ten twelve twenty thirty hundred every each some any no all both another enough many few more");
const JOINS = set("and or then but");
const WHO = set("you he she it they we i who which nobody somebody everybody everyone someone what");
const HELPS = set("is are was were be been am do does did don't doesn't has have had must may might can can't cannot could should will won't would not never always let lets");
const BEFORE = set("in on at to of from with without into onto under over behind before after between beside through across against around along down up off out near past towards for by inside outside as until till while during than like about above below");
const STOPS = set("them him me us himself herself itself themselves yourself so too very just only again back away home still already soon safe safely together alone apart there here where when why how if because come comes came coming go goes going gone get gets run runs is not left right first last next once twice long far fast slowly quickly quietly before");
// Everybody has a body, and every game has time and people: no card for those.
const FREE = set("back hand hands arm arms head feet foot shoulder shoulders eye eyes ear ears mouth knees face finger fingers voice breath name morning evening night nights day days dawn dusk sunrise sunset midnight noon time times moment moments second seconds minute minutes hour hours while way ways side sides front middle end ends beginning top bottom edge corner place places spot distance other others friend friends player players people person team everybody crowd turn turns game world thing things something nothing anything everything life lives own whole half rest order row pair couple bit kind number numbers ground floor air sky dark darkness light silence noise wrong right new old big small bigger smaller best better");

export function singular(word) {
  if (/ves$/.test(word)) return word.replace(/ves$/, "f");
  if (/ies$/.test(word) && word.length > 4) return word.replace(/ies$/, "y");
  if (/(s|x|z|ch|sh)es$/.test(word)) return word.slice(0, -2);
  return /[^su]s$/.test(word) && word.length > 3 ? word.slice(0, -1) : word;
}

const ODD = { men: "man", women: "woman", children: "child", people: "person", mice: "mouse", teeth: "tooth", knife: "knif", life: "lif", wife: "wif", leaf: "leaf" };
const stem = (word) => ODD[word] ?? singular(word);
export const wordsOf = (names) => new Set(names.flatMap((name) => String(name).replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().replace(/['’]s\b/g, "").split(/[^a-z]+/)).filter((word) => word.length > 1).map(stem));

export function groupsOf(sentence) {
  const groups = [], tokens = String(sentence).toLowerCase().replace(/’/g, "'").match(/[a-z']+(?:-[a-z]+)*|[.,;:!?]/g) ?? [];
  let group = null, verb = true; // verb: the next plain word is what somebody does
  const close = () => { if (group?.length) groups.push(group); group = null; };
  tokens.forEach((token, i) => {
    if (/^[.,;:!?]$/.test(token)) { close(); verb = !OPENS.has(tokens[i + 1]) && !WHO.has(tokens[i + 1]) && !BEFORE.has(tokens[i + 1]); return; }
    // "the next one waits": here "one" is somebody, in "one chair" it is a number
    if (token === "one" && (group?.length || /^(next|last|first|only|other|this|that|each|every)$/.test(tokens[i - 1] ?? ""))) { close(); verb = true; return; }
    if (OPENS.has(token)) { if (!group?.length) group = []; else close(), (group = []); verb = false; return; }
    if (JOINS.has(token)) { close(); verb = true; return; }
    if (WHO.has(token) || HELPS.has(token)) { close(); verb = true; return; }
    // "hand it to ghosts" and "want to win", "without a word" and "without looking"
    if (BEFORE.has(token)) { close(); group = []; verb = (token === "to" && !/s$/.test(tokens[i + 1] ?? "") && !OPENS.has(tokens[i + 1])) || /[a-z]{2}ing$/.test(tokens[i + 1] ?? ""); return; }
    if (STOPS.has(token) || /ly$/.test(token)) { close(); verb = false; return; }
    if (verb) { verb = false; close(); group = []; return; }
    group?.push(token.replace(/'s$/, ""));
  });
  close();
  return groups.map((words) => words.filter((word) => !FREE.has(word))).filter((words) => words.length > 0).map((words) => words.join(" "));
}

export const named = (group, words) => group.split(/[ -]/).some((word) => words.has(stem(word)));
