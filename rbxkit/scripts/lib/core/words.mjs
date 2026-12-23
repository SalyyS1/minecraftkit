// Small helpers for words: names for folders, near misses, Vietnamese letters, "3 minutes ago".

const LETTERS = { đ: "d", Đ: "D", ð: "d", ø: "o", Ø: "O", ł: "l", Ł: "L", ß: "ss", æ: "ae", Æ: "AE", œ: "oe", Œ: "OE", ı: "i", þ: "th" };
// "Đảo Câu Cá" -> "Dao Cau Ca"
export const plain = (text) => text.normalize("NFD").replace(/\p{M}+/gu, "").replace(/[đĐðøØłŁßæÆœŒıþ]/g, (letter) => LETTERS[letter] ?? letter);

const TAKEN = /^(con|prn|aux|nul|com\d|lpt\d)$/;
// A name that is safe as a folder and file name on every system: small letters, digits, "-".
export function folderName(title, otherwise = "my-game") {
  let name = plain(String(title)).toLowerCase().replace(/['’`]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
  if (name === "" || /^\d+$/.test(name)) name = name ? `game-${name}` : otherwise;
  return TAKEN.test(name) ? `${name}-game` : name;
}

// How many letters are different (insert, leave out, change, swap two).
export function distance(a, b) {
  const rows = Array.from({ length: a.length + 1 }, (_, i) => [i]);
  for (let j = 1; j <= b.length; j++) rows[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    rows[i][j] = Math.min(rows[i - 1][j] + 1, rows[i][j - 1] + 1, rows[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) rows[i][j] = Math.min(rows[i][j], rows[i - 2][j - 2] + 1);
  }
  return rows[a.length][b.length];
}

// The one word of the list that was probably meant, or null.
export function nearest(word, list) {
  const w = plain(word).toLowerCase();
  let best = null, least = Infinity;
  for (const one of list) {
    const far = one === w ? 0 : w.length > 2 && one.startsWith(w) ? 0.5 : distance(w, one.toLowerCase());
    if (far < least) (least = far), (best = one);
  }
  return least <= Math.max(1, Math.floor(w.length / 3)) ? best : null;
}

export const plural = (count, one, more = one + "s") => `${count} ${count === 1 ? one : more}`;
export const listed = (words, last = "and") => (words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} ${last} ${words.at(-1)}`);
export const shorten = (text, most) => (text.length <= most ? text : text.slice(0, most - 3).trimEnd() + "...");

export function ago(time, now = Date.now()) {
  const seconds = Math.max(0, Math.round((now - new Date(time).getTime()) / 1000));
  if (seconds < 60) return seconds < 5 ? "just now" : `${seconds} seconds ago`;
  if (seconds < 3600) return `${plural(Math.round(seconds / 60), "minute")} ago`;
  if (seconds < 86400) return `${plural(Math.round(seconds / 3600), "hour")} ago`;
  return `${plural(Math.round(seconds / 86400), "day")} ago`;
}
