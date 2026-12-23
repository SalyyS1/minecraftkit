// Understanding a wish: the table is complete, plain wishes in English and Vietnamese are taken rightly, and the reader says
// honestly when it does not know, when something is far too big and when something is not possible.
import assert from "node:assert/strict";
import { test } from "node:test";
import { games, moods, styles } from "../scripts/lib/core/shelf.mjs";
import { readKinds, understand } from "../scripts/lib/core/understand.mjs";
import { plain } from "../scripts/lib/core/words.mjs";
import { KIT } from "./tools-lib.mjs";

const data = readKinds(KIT), shelves = { games: games(KIT), styles: styles(KIT) }, read = (text, more = {}) => understand(text, data, { ...shelves, ...more });

test("the table: every kind has what an assistant needs to begin", () => {
  assert.ok(data.kinds.length >= 30, `${data.kinds.length} kinds`);
  const ids = new Set(data.kinds.map((kind) => kind.id)), looks = new Set(styles(KIT).map((style) => style.id)), lights = new Set([...Object.keys(moods(KIT)), ...styles(KIT).flatMap((style) => style.moods)]);
  assert.equal(ids.size, data.kinds.length, "no kind twice");
  for (const kind of data.kinds) {
    for (const field of ["title", "loop", "sentence", "watch"]) assert.ok(kind[field]?.length > 3, `${kind.id}: ${field}`);
    for (const minute of [1, 3, 10]) assert.ok(kind.first[minute]?.length > 15, `${kind.id}: minute ${minute}`);
    assert.ok(kind.words.length >= 5 && kind.words.some((word) => /[ăâđêôơưàáạảãèéẹẻìíịỉòóọỏùúụủỳý]/.test(word)), `${kind.id}: words in both languages`);
    assert.ok(kind.ask.length >= 2, `${kind.id}: own questions`);
    assert.match(kind.size, /^(small|normal|large)$/);
    assert.ok(kind.size !== "large" || kind.week?.length > 20, `${kind.id}: a large game names its first playable week`);
    assert.ok(looks.has(kind.style), `${kind.id}: style ${kind.style}`);
    for (const word of kind.words) assert.ok(!kind.hints.includes(word), `${kind.id}: "${word}" is a word and a hint`);
  }
  for (const id of Object.keys(data.styles)) assert.ok(looks.has(id), id);
  for (const { pick } of data.moods) assert.ok(pick.some((mood) => lights.has(mood)), pick.join());
});

test("wishes in both languages, with and without accents, with slang and mistakes", () => {
  for (const [text, kind] of [
    ["make me a fishing game with my friends", "fishing"], ["làm game câu cá trên đảo", "fishing"], ["lam game cau ca tren dao", "fishing"],
    ["i want an obby with lava", "obby"], ["tạo game nhảy tháp vượt chướng ngại vật", "obby"],
    ["a horor game in an old hospital", "horror"], ["làm game ma kinh dị trong bệnh viện", "horror"],
    ["restaurant where we cook and serve customers", "restaurant"], ["game mở quán phở bán cho khách", "restaurant"],
    ["tower defence with cats", "tower-defence"], ["làm game thủ thành", "tower-defence"],
    ["racing game with drift", "racing"], ["mún lm game đua xe độ", "racing"],
    ["game where we hide and one seeks", "hide-and-seek"], ["làm game trốn tìm", "hide-and-seek"],
    ["game tu tiên có tông môn", "cultivation"], ["survive 99 nights in the forest", "survival"], ["làm game nông trại trồng cây", "garden"],
  ]) assert.equal(read(text, { asNew: true }).kind, kind, text);
});

test("what one does decides, not with whom or how it feels", () => {
  for (const [text, kind] of [
    ["làm game câu cá thư giãn cho bạn bè", "fishing"], ["lam game cau ca thu gian cho ban be", "fishing"], ["a chill racing game with my friends at sunset", "racing"],
    ["lam game xay nha thu gian voi ban be", "building"], ["chill farming game where me and my friends grow strawberries", "garden"], ["chill obby with friends and nice music", "obby"],
    ["relaxing game about collecting shells on a beach with friends", "collector"], ["funny tower defense with my friends", "tower-defence"],
  ]) { const wish = read(text, { asNew: true }); assert.equal(wish.kind, kind, text); assert.ok(wish.sure, `sure: ${text}`); }
  // and when nothing else is said, they still mean something
  for (const text of ["a relaxing game with friends", "tao mot cho chill de gap ban moi", "game thư giãn với bạn bè", "hang out with friends at the beach and talk"]) assert.equal(read(text, { asNew: true }).kind, "hangout", text);
  for (const kind of data.kinds) for (const word of kind.mood ?? []) assert.ok(kind.words.includes(word) || kind.hints.includes(word), `${kind.id}: "${word}" stands in none of its lists`);
});

test("a kind that was chosen decides text and questions", () => {
  const wish = read("a chill place to meet friends, lantern light, 4 players max", { asNew: true, kind: "fishing" });
  assert.deepEqual([wish.kind, wish.also, wish.sure, wish.players.most], ["fishing", null, true, 4]);
  assert.match(wish.say[0], /^Understood: Fishing game\./);
  assert.deepEqual(wish.questions, data.kinds.find((kind) => kind.id === "fishing").ask);
  assert.equal(read("", { asNew: true, kind: "obby" }).kind, "obby");
});

test("questions about a game that exists are not taken for a new one", () => {
  for (const text of ["my shop button does nothing when i click it", "game em bị lỗi đỏ quá trời", "how do i publish my game", "sao game của em ko ai chơi"]) assert.notEqual(read(text).about, "new", text);
});

test("what it does not know it says, and asks", () => {
  for (const text of ["something cool", "làm cái gì đó vui vui đi", "asdf qwer"]) {
    const wish = read(text, { asNew: true });
    assert.equal(wish.kind, null, text);
    assert.match(wish.say.join(" "), /I (do not know|am not sure)|cannot tell/, text);
    assert.ok(wish.questions.length > 0);
  }
});

test("too big: it names the first playable week instead of saying yes or no", () => {
  const wish = read("make a game like Blox Fruits but with pirates and 100 islands", { asNew: true });
  assert.ok(wish.likes.length > 0);
  assert.equal(wish.plan, "large");
  assert.match(wish.say.join(" "), /Too big for the beginning\..*We begin with its first playable week: .{20,}/);
  assert.match(wish.doubts.join(" "), /A copy is not made/);
});

test("what cannot be done is said before anybody starts", () => {
  for (const [text, doubt] of [
    ["a racing game for my son, he is 9 years old", /16 and older first/], ["làm game cho bé 8 tuổi", /16 and older first/],
    ["2 players on one ipad fighting game", /one player per device/], ["casino game with slot machine", /Gambling/], ["a dating game", /not allowed/],
    ["obby with free robux at the end", /trap for children/], ["a horror game with pikachu", /belongs? to somebody else/],
  ]) assert.match(read(text, { asNew: true }).doubts.join(" "), doubt, text);
});

test("name, look, players and numbers are taken from the words", () => {
  const wish = read("a survival game called Frost Harbor for 4 players, 30 nights, dark forest", { asNew: true });
  assert.equal(wish.title, "Frost Harbor");
  assert.equal(wish.players.most, 4);
  assert.equal(wish.numbers.nights, 30);
  assert.equal(wish.style, "lantern");
  assert.equal(read("làm game tên là Quán Của Bé", { asNew: true }).title, "Quán Của Bé");
});

test("reading a wish takes a moment, also a very long one", () => {
  const begun = performance.now();
  read("làm game câu cá ".repeat(400), { asNew: true });
  assert.ok(performance.now() - begun < 3000);
  assert.equal(plain("Đảo Nhỏ ở Phú Quốc"), "Dao Nho o Phu Quoc");
});
