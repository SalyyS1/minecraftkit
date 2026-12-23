// Reads a wish in the person's own words, English or Vietnamese, also without accents, with slang and small spelling mistakes.
//   understand(text, readKinds(kitRoot), { games, styles, asNew, kind })      kind: chosen already, so only the rest is read from the words
//   -> { about: "new" | a topic of data/kinds.json, kind, also, maybe, sure, title, starter, style, mood, players, numbers, likes, copy, twist,
//        tooBig, plan, doubts: [text], questions: [text], say: [text], language }
// It works with lists of words and knows its limits: when it finds no kind it says so and asks, instead of guessing.
// What it gives is a suggestion for the assistant, who has read the whole conversation and may know better.
import { join } from "node:path";
import { readJson } from "./files.mjs";
import { distance, listed, plain } from "./words.mjs";

export const readKinds = (kitRoot) => readJson(join(kitRoot, "data", "kinds.json"));

const ACCENTS = /[ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ]/;
const SLANG = { ko: "không", k: "không", kh: "không", khg: "không", hok: "không", hong: "không", hông: "không", hem: "không", hổng: "không", đc: "được", dc: "được", đk: "được", lm: "làm", mún: "muốn", mun: "muốn", ngta: "người ta", ng: "người", mn: "mọi người", nv: "nhân vật", sv: "server", vs: "với", bít: "biết", pls: "please", plz: "please", pleaaase: "please", u: "you", ur: "your", ppl: "people", gonna: "going to", wanna: "want to", gimme: "give me", defence: "defense" };
const FLAT_SLANG = { khong: "không", duoc: "được" };
// Little words that show a Vietnamese text written without accents.
const VIETNAMESE = new Set("toi tui minh lam cho khong duoc anh em cai nguoi choi giup voi muon tao di nha vay sao nhu giong them bi ban trong ngoai nao gi roi thi la va cua nhung mot hai ba".split(" "));

function tokens(text) {
  const clean = text.normalize("NFC").toLowerCase().replace(/[’`]/g, "'").replace(/'(?=\s|$)/g, "").replace(/(\d)[.,](?=\d{3})/g, "$1").replace(/[^\p{L}\p{N}+' ]+/gu, " ");
  return clean.split(/\s+/).filter(Boolean).flatMap((word) => (SLANG[word] ?? FLAT_SLANG[word] ?? word).split(" "));
}
const cache = new Map();
// "=game ma" counts only in a text with accents: without them "ma" can also be "mà", a little word.
function phrase(text) {
  let found = cache.get(text);
  if (!found) { const list = tokens(text); cache.set(text, (found = { list, text: list.join(" "), flat: plain(list.join(" ")), foreign: ACCENTS.test(text.toLowerCase()), only: text.startsWith("=") })); }
  return found;
}

// "racing", "races", "racer" and "race" are one word for the reader.
const forms = new Map();
function formsOf(word) {
  let found = forms.get(word);
  if (found) return found;
  found = new Set([word]);
  if (/^[a-z]{4,}$/.test(word)) {
    for (const end of ["ing", "ers", "er", "ed", "es", "s"]) {
      if (!word.endsWith(end) || word.length - end.length < 3) continue;
      const stem = word.slice(0, -end.length);
      found.add(stem);
      if (end !== "s") found.add(`${stem}e`);
      if (/([a-z])\1$/.test(stem)) found.add(stem.slice(0, -1));
    }
  }
  forms.set(word, found);
  return found;
}
const alike = (a, b, least) => a === b || [...formsOf(a)].some((form) => form.length >= least && formsOf(b).has(form));

function reader(text) {
  const list = tokens(text), joined = ` ${list.join(" ")} `, flat = ` ${plain(list.join(" "))} `, accents = list.some((word) => ACCENTS.test(word) && !Object.values(SLANG).includes(word) && word !== "không" && word !== "được");
  const flatList = flat.trim().split(" ");
  const language = accents || flatList.filter((word) => VIETNAMESE.has(word)).length >= Math.max(2, list.length * 0.25) ? "vi" : "en";
  const least = language === "vi" ? 5 : 3; // in a Vietnamese text "ban" is no form of "banned"
  let exact = true;
  const at = (words, line) => { const place = line.indexOf(` ${words} `); return place < 0 ? -1 : line.slice(0, place + 1).split(" ").length - 2; };
  // Where a phrase stands (number of the word), or -1.
  function find(words, { loose = true } = {}) {
    const wanted = phrase(words);
    exact = true;
    if (wanted.only && !accents) return -1;
    const place = at(wanted.text, joined);
    if (place >= 0) return place;
    if (wanted.foreign) {
      // Without accents one syllable can mean anything ("trong" is "trồng" and "trong"), two together are safe enough.
      return accents || wanted.list.length < 2 ? -1 : at(wanted.flat, flat);
    }
    exact = false;
    for (let i = 0; i + wanted.list.length <= list.length; i++) if (wanted.list.every((word, k) => alike(word, list[i + k], least))) return i;
    if (wanted.list.length === 2) { const one = wanted.list.join(""), here = list.findIndex((word) => alike(word, one, least)); if (here >= 0) return here; } // "sword fight", "swordfighting"
    if (!loose) return -1;
    if (wanted.list.length === 1 && wanted.text.length >= 6) return flatList.findIndex((word) => Math.abs(word.length - wanted.text.length) <= 1 && word[0] === wanted.text[0] && distance(word, wanted.text) === 1);
    return -1;
  }
  // Names of games are written in every possible way: "grou a garden", "deadrails", "blox fruit".
  function name(words) {
    const wanted = phrase(words).flat.replaceAll(" ", "");
    if (wanted.length < 5) return at(phrase(words).text, joined);
    const count = phrase(words).list.length;
    for (let size = Math.max(1, count - 1); size <= count + 1; size++) for (let i = 0; i + size <= flatList.length; i++) {
      const here = flatList.slice(i, i + size).join("");
      if (here === wanted || (wanted.length >= 8 && Math.abs(here.length - wanted.length) <= 2 && here[0] === wanted[0] && distance(here, wanted) <= (wanted.length >= 11 ? 2 : 1))) return i;
    }
    return -1;
  }
  return { list, flatList, joined, flat, accents, language, find, name, get exact() { return exact; }, has: (pattern) => pattern.test(joined) || pattern.test(flat) };
}

const NOT = [["instead", "of"], ["not", "like"], ["not", "a"], ["not", "an"], ["no"], ["without"], ["not"], ["rather", "than"], ["thay", "vì"], ["không", "phải"], ["đừng"], ["khỏi"], ["thay", "vi"], ["không", "phai"], ["dung", "lam"]];
const denied = (list, place) => NOT.some((words) => place >= words.length && words.every((word, i) => list[place - words.length + i] === word));

const MOOD = 1;
function score(read, kind) {
  let sum = 0, strong = 0, related = 0;
  const seen = [], likes = [], taken = new Set(), worths = new Map(), mood = new Set(kind.mood); // company and mood weigh little: "relaxing, with friends" can be any game
  for (const word of kind.words) {
    const place = read.find(word);
    if (place < 0 || denied(read.list, place)) continue;
    const size = phrase(word).list.length, fresh = !taken.has(place);
    // Only related, not the same ("clothes" for "clothing"): a sign, but no proof. Of several words at one place the best counts.
    const worth = mood.has(word) ? MOOD : (read.exact ? 3 : 2) + 0.4 * (size - 1), before = fresh ? 0 : worths.get(place) ?? Infinity;
    if (worth > before) { sum += worth - before; worths.set(place, worth); }
    if (read.exact) strong++; else if (fresh) related++;
    seen.push(word);
    for (let i = 0; i < size; i++) taken.add(place + i);
  }
  for (const word of kind.like) {
    const place = read.name(word);
    if (place < 0 || denied(read.list, place)) continue;
    if (likes.length === 0) sum += 4.2; // naming a game says more than any single word
    likes.push(word); strong++;
    for (let i = 0; i < phrase(word).list.length; i++) taken.add(place + i);
  }
  let hints = 0, feels = 0;
  for (const word of kind.hints) { const place = read.find(word, { loose: false }); if (place >= 0 && !taken.has(place) && !denied(read.list, place)) { if (mood.has(word)) feels = MOOD / 2; hints += mood.has(word) ? 0 : 1; seen.push(word); taken.add(place); } }
  return { id: kind.id, sum: sum + Math.min(hints, 3) * 0.9 + feels, strong: strong + related, sure: strong > 0, hints, seen, likes, kind };
}

const WANTS = /\b(make|create|build|do|want|design|develop|try|making|turn)\b.*\b(game|games|obby|tycoon|simulator|rpg)\b/;
const WANTS_VI = /(^|\s)(làm|tạo|lam|tao|muốn|muon|thử|thu|chế|xây)\s(?!sao|thế nào|the nao|gì|gi\s|cách)(\S+\s){0,6}?(game|obby|tycoon|map)(\s|$)/;
const EXISTING = /\b(my game|this game|the game|my shop|my map|the map|the sword|the boss|the player|the players|game này|game của|game cua|game em|game mình|cái map|game cu|the tutorial|the sky|the customer|my claude|my studio|claude)\b/;
const HOW = /(^|\s)(how|why|what|which|where|can i|do i|is it possible|làm sao|lam sao|làm thế nào|sao|cách nào|cách|có cách|bao nhiêu|là gì|tại sao|liệu|kiểu gì|(?:được|thật) không)(\s|$)/;

const PLAYERS = [
  [/(?:max(?:imum)?|up to|at most|tối đa|toi da)\s+(\d+)\s*(?:players?|people|friends|người|nguoi)?/, "most"],
  [/(\d+)\s*(?:players?|people|friends|người chơi|nguoi choi|người|nguoi)\s*(?:max|maximum|at most|tối đa|toi da)/, "most"],
  [/(\d+)\s*(?:-|to|đến|den)\s*(\d+)\s*(?:players?|people|người|nguoi)/, "range"],
  [/(\d+)\s*(?:players?|people|friends|người chơi|nguoi choi|người|nguoi|bạn)/, "about"],
];
const COUNTS = [["stages", /(\d+)\s*(?:stages?|levels?|màn|man|ải|tầng|tang|floors?|checkpoints?)\b/], ["waves", /(\d+)\s*(?:waves?|đợt|dot)\b/], ["nights", /(\d+)\s*(?:nights?|days?|đêm|dem|ngày|ngay)\b/], ["rounds", /(\d+)\s*(?:rounds?|vòng|vong)\b/], ["things", /(\d+)\s*(?:weapons?|pets?|items?|cars?|characters?|vũ khí|vu khi|nhân vật|nhan vat|món|con)\b/]];

function players(read) {
  const found = {};
  for (const [pattern, how] of PLAYERS) {
    const hit = pattern.exec(read.joined) ?? pattern.exec(read.flat);
    if (!hit) continue;
    const [a, b] = [Number(hit[1]), Number(hit[2])];
    if (how === "range") (found.least = Math.min(a, b)), (found.most = Math.max(a, b));
    else if (a === 1) found.alone = true;
    else found.most = a;
    break;
  }
  if (read.has(/\b(solo|single ?player|by myself|play alone|một mình|mot minh|1 người|1 nguoi|chơi đơn)\b/)) found.alone = true;
  if (read.has(/\b(with (my )?(friends|friend|brother|sister|others)|together|co ?op|multiplayer|chơi với bạn|chơi chung|choi chung|với bạn|voi ban be|cùng bạn|nhiều người chơi|chung 1 đội)\b/)) found.together = true;
  return Object.keys(found).length > 0 ? found : null;
}

function titleOf(text) {
  const hit = /(?:\bcalled\b|\bnamed\b|\bname it\b|tên là|tên game là|ten la|đặt tên(?: là)?|gọi là)\s*[:"“]?\s*([^"”.,!?\n]{2,40})/iu.exec(text);
  if (!hit) return null;
  const words = hit[1].replace(/\s+(with|where|and|for|mà|để|có)\s.*$/iu, "").trim();
  return words ? words.replace(/(^|\s)\p{L}/gu, (letter) => letter.toUpperCase()) : null;
}

// asNew: somebody has already decided that this is a new game (rbx new), so little is needed to believe it.
export function understand(text, data, { games = [], styles = [], asNew = false, kind: chosen = null } = {}) {
  const read = reader(text), { language } = read;
  const ranked = data.kinds.map((kind) => score(read, kind)).filter((one) => one.sum > 0).sort((a, b) => b.sum - a.sum || b.strong - a.strong);
  const fixed = chosen ? score(read, data.kinds.find((kind) => kind.id === chosen)) : null;
  const wants = asNew || WANTS.test(read.joined) || WANTS_VI.test(read.joined) || WANTS_VI.test(read.flat);
  const best = fixed ?? (ranked[0]?.strong > 0 ? ranked[0] : wants && ranked[0]?.hints >= 2 && ranked[0].sum > (ranked[1]?.sum ?? 0) ? ranked[0] : null);
  const second = best && !fixed ? ranked.find((one) => one !== best && one.strong > 0 && one.sum >= 3) : null;

  // Is it a new game at all, or a question about something that exists?
  const topics = data.topics.map((topic) => ({ topic, sum: topic.words.reduce((sum, word) => sum + (read.find(word, { loose: false }) >= 0 ? 1.8 + 0.7 * (phrase(word).list.length - 1) : 0), 0) })).filter((one) => one.sum > 0).sort((a, b) => b.sum - a.sum);
  const asks = HOW.test(read.joined) || HOW.test(read.flat), existing = EXISTING.test(read.joined);
  const fresh = (wants ? (best ? 3 : 2) : 0) + (best ? Math.min(best.sum, 5) * 0.7 : 0) + (best?.likes.length > 0 ? 1.5 : 0) - (asks ? 2 : 0) - (existing ? 2 : 0);
  const about = fixed || (asNew && (best || !(topics[0]?.sum >= 3))) ? null : topics[0] && topics[0].sum > fresh ? topics[0].topic : fresh >= 2 ? null : topics[0]?.topic ?? (wants || best ? null : { id: "unclear", say: "I cannot tell what is wanted", use: "" });

  const result = { about: about ? about.id : "new", kind: null, also: null, maybe: best ? [] : ranked.slice(0, 3).map((one) => one.id), sure: false, title: titleOf(text), starter: null, style: null, mood: null, players: players(read), numbers: null, likes: best?.likes ?? [], copy: false, twist: null, tooBig: null, plan: "normal", doubts: [], questions: [], say: [], language };
  if (about) {
    result.say = about.id === "unclear" ? ["I cannot tell from this what game it shall be."] : [`This does not sound like a new game, but like a question about ${about.say}.${about.use ? ` Better: ${about.use}` : ""}`];
    result.questions = about.id === "unclear" ? [data.kinds.length > 0 ? "What does the player do every ten seconds?" : ""] : [];
    if (about.id !== "unclear") return result;
  }

  const counts = {};
  for (const [name, pattern] of COUNTS) { const hit = pattern.exec(read.joined) ?? pattern.exec(read.flat); if (hit) counts[name] = Number(hit[1]); }
  if (Object.keys(counts).length > 0) result.numbers = counts;

  if (best) {
    const { kind } = best;
    result.kind = kind.id;
    result.also = second?.id ?? null;
    result.sure = Boolean(fixed) || (best.sure && best.sum - (second?.sum ?? 0) >= 1);
    result.plan = kind.size;
    result.title ??= null;
    result.starter = [kind.id, ...kind.start].map((id) => games.find((game) => game.id === id || game.kind === id || game.also?.includes(id))?.id).find(Boolean) ?? null;
  }
  const twist = /(?:\bbut\b|\bexcept\b|\bonly with\b|\bnhưng\b|\bnhung\b|\bmà nó\b|\bchỉ khác\b)\s+(.{4,120})/iu.exec(text.normalize("NFC"));
  if (twist && best && !/^not (?:like|the)/i.test(twist[1])) result.twist = twist[1].replace(/\s+/g, " ").trim();

  // The look: what the wish says first, then what fits the kind.
  const looks = Object.entries(data.styles).map(([id, words]) => ({ id, sum: words.reduce((sum, word) => sum + (read.find(word, { loose: false }) >= 0 ? 1 + 0.5 * (phrase(word).list.length - 1) : 0), 0) })).filter((one) => one.sum > 0 && (styles.length === 0 || styles.some((style) => style.id === one.id))).sort((a, b) => b.sum - a.sum || (b.id === best?.kind.style) - (a.id === best?.kind.style));
  result.style = looks[0]?.id ?? best?.kind.style ?? null;
  if (styles.length > 0 && result.style && !styles.some((style) => style.id === result.style)) result.style = null;
  const fitting = styles.find((style) => style.id === result.style)?.moods;
  for (const { words, pick } of data.moods) {
    if (result.mood || !words.some((word) => read.find(word, { loose: false }) >= 0)) continue;
    result.mood = pick.find((mood) => !fitting || fitting.length === 0 || fitting.includes(mood)) ?? null;
  }

  // What has to be said before anybody starts.
  const { doubts } = result;
  const names = data.owned.filter((name) => read.name(name) >= 0);
  result.copy = read.has(/\b(copy|clone|exactly like|exact same|same as|remake|recreate|y chang|giống hệt|giong het|giống y|giong y|sao chép|sao chep)\b/) && !read.has(/(not|don't|dont|đừng|dung|không|khong|sợ|so)\s+(a\s+|be\s+)?(copy|clone|exactly|giống|giong|y chang|sao)/);
  if (names.length > 0) doubts.push(`${listed(names)} ${names.length === 1 ? "belongs" : "belong"} to somebody else. The idea of the game is free; names, figures, pictures and music are not. We make our own.`);
  if (result.likes.length > 0 || result.copy) doubts.push(`${result.likes.length > 0 ? `${result.likes[0]} shows which kind of game is meant.` : "A copy is meant."} A copy is not made: Roblox gives games that look too similar less reach, and players know the original. The kind stays, one thing has to be new.`);
  if (read.has(/\b(on|with) (one|the same|1) (ipad|phone|tablet|computer|pc|device|screen)\b|\bsplit ?screen\b|\b(chung|cùng|cung) (một|mot|1) (máy|may|điện thoại|dien thoai|ipad)\b/)) doubts.push("Roblox shows one player per device. Two people on one device do not work, each needs a phone, tablet or computer of his own.");
  if (read.has(/\b(kids?|children|toddler|little (brother|sister)|my (son|daughter)|trẻ em|tre em|em bé|em be|con nít|con nit|em trai|em gái|[3-9] years? old|(he|she) is ([3-9]|1[0-5])\b|([3-9]|1[0-5]) tuổi|([3-9]|1[0-5]) tuoi)/)) doubts.push("A new game is open to players of 16 and older first. Younger ones may come when 100 engaged players have tried it and the owner has fulfilled the conditions of Roblox. Keep the content mild from the start.");
  if (read.has(/\b(dating|date simulator|boyfriend|girlfriend|kiss|romance|hẹn hò|hen ho|người yêu|nguoi yeu)\b/)) doubts.push("Dating and romance are not allowed on Roblox. It can be about friends.");
  if (read.has(/\b(casino|slot machine|poker|blackjack|roulette|betting|cờ bạc|co bac|đánh bài ăn tiền|tài xỉu|tai xiu|cá cược|ca cuoc)\b/)) doubts.push("Gambling, also with play money that can be bought, is not allowed for most players. Luck without a stake is possible.");
  if (read.has(/\b(free robux|robux miễn phí|robux mien phi|hack robux)\b/)) doubts.push("Games that promise free Robux are a trap for children and get accounts banned. This is not made.");
  if (read.has(/\b(gore|bloody|realistic blood|máu me|mau me|chém giết)\b/)) doubts.push("Realistic blood raises the age of the game or gets it refused.");

  const huge = read.has(/\b(big game|huge|massive|really complex|mmo(rpg)?|open world|100 players|biggest|like popular|siêu to|khổng lồ|khong lo|thế giới mở|the gioi mo|roblox inside roblox)\b/);
  if (best?.kind.size === "large" || huge) {
    const week = best?.kind.week ?? "one small place, one action that feels good, one goal and saving";
    result.tooBig = { why: best?.kind.size === "large" ? `Games like this are the work of months, even for teams (${best.kind.title.toLowerCase()}).` : "This is far more than a first version can be.", week };
    result.plan = "large";
  }

  const { kind } = best ?? {};
  if (kind) {
    result.say.push(`Understood${result.sure ? "" : ", but not certain"}: ${kind.title}${second ? `, together with ${second.kind.title}` : ""}. ${kind.loop}`);
    if (!result.starter) result.say.push("The kit has no starter game of this kind yet. It begins with the small collecting game, which is turned into this one step by step.");
    if (result.tooBig) result.say.push(`Too big for the beginning. ${result.tooBig.why} We begin with its first playable week: ${result.tooBig.week}. The large dream stays in GAME.md.`);
    if (kind.lacks.length > 0) result.say.push(`Not ready in the kit yet: ${listed(kind.lacks)}.`);
    result.questions = [...(result.players ? [] : ["Does one play it alone, too, or only with others?"]), ...kind.ask];
    if (!result.sure && second) result.questions.unshift(`Is it more a ${kind.title.toLowerCase()} or more a ${second.kind.title.toLowerCase()}?`);
  } else if (!about) {
    result.say.push(result.maybe.length > 0 ? `I am not sure what kind of game this is. It could be: ${listed(result.maybe.map((id) => data.kinds.find((one) => one.id === id).title), "or")}.` : "I do not know yet what kind of game this is.");
    if (result.tooBig) result.say.push(`It sounds very large. We begin small: ${result.tooBig.week}.`);
    result.questions = ["What does the player do every ten seconds?", "Which game do you like that goes in this direction, and what annoys you in it?", "Alone or together?"];
  }
  for (const doubt of doubts) result.say.push(doubt);
  return result;
}

// The texts of GAME.md for a new project.
export function pageTexts({ kind, game, wish, title }) {
  const first = game?.first ?? kind?.first;
  const start = game ? `the starter game "${game.title ?? game.id}"` : "the small collecting game of the template (ten coins, one landmark)";
  const small = { 1: "The landmark is in sight, the first coin lies on the way and jumps into the counter.", 3: "Seven of ten coins; the last ones lie where one has to look.", 10: "The light burned twice, and the best time stands on the screen." };
  return {
    sentence: game?.sentence ?? kind?.sentence ?? "find ten coins and bring them to the landmark, faster each time.",
    minute1: (first ?? small)[1], minute3: (first ?? small)[3], minute10: (first ?? small)[10],
    twist: wish?.twist ? ` The wish says: ${wish.twist}` : "",
    wish: wish ? `"${wish.text ?? ""}"` : "(open)",
    kindTitle: kind?.title ?? "small collecting game",
    starterTitle: start,
    standing: !game && kind ? `What stands now is ${start}. The first work is to turn it into the game above.` : `What stands now is ${start}.`,
    title,
  };
}
