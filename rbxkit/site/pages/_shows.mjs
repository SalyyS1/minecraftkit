// Working pieces of the wiki pages: each shows the thing itself, out of real data. They can be read without JavaScript; live/site.mjs moves them.
import { esc } from "../shell.mjs";

// What the pictures of Carry Keep show.
export const KEEP = {
  1: ["A porter with a carrying frame walks up a stone path into a timber village, a giant stone knight behind it", "Người khuân vác đeo gùi đi trên con đường đá vào ngôi làng gỗ, phía sau là hiệp sĩ đá khổng lồ"],
  2: ["The square: guests at a table, a tower with red straps, a lamplighter with a ladder", "Quảng trường: khách ngồi bên bàn, một cái tháp buộc dây đỏ, người thắp đèn vác thang"],
  3: ["Under the flags the way leads to the stone knight", "Con đường dưới dây cờ dẫn đến hiệp sĩ đá"],
  4: ["The bread stall of Bram: a customer buys the last loaves, a potling runs off with one", "Sạp bánh của Bram: một người khách mua mấy ổ cuối, một con potling ôm bánh chạy mất"],
  5: ["The whole village from above, the wood around it", "Cả ngôi làng nhìn từ trên cao, xung quanh là rừng"],
  6: ["The square after sunset, only the windows and lamps are lit", "Quảng trường sau hoàng hôn, chỉ còn cửa sổ và đèn sáng"],
  7: ["The baker runs after a potling that has a pot on its head and a loaf in its arms", "Ông thợ bánh đuổi theo con potling đội nồi, tay ôm ổ bánh mì"],
};
export const keepPic = (c, n, more) => c.pic(`img/keep/${n}.webp`, KEEP[n][c.lang === "vi" ? 1 : 0], more);

// ---- you say, and see: the talk on the left, what comes of it on the right
export function talk(c) {
  const { t, asset } = c, rows = [
    [t("a cozy fishing game by the sea", "game câu cá yên bình bên bờ biển"), "img/light/golden.webp", t("The first picture, in the first sitting.", "Tấm hình đầu tiên, ngay trong buổi đầu.")],
    [t("make it night", "cho trời tối đi"), "img/light/blue-hour.webp", t("Every lamp counts now.", "Giờ ngọn đèn nào cũng đáng giá.")],
    [t("too blue. more like a sunset", "xanh quá. giống hoàng hôn hơn đi"), "img/light/story-dusk.webp", t("The sun is nearly gone, the first windows are lit.", "Mặt trời sắp lặn, những ô cửa đầu tiên sáng đèn.")],
    [t("it was better before", "cái trước đẹp hơn"), "img/light/blue-hour.webp", t("Back to the night. Every state is kept.", "Trả lại cảnh đêm. Bản nào cũng được giữ.")],
    [t("and in the morning?", "còn buổi sáng thì sao?"), "img/light/village-morning.webp", t("Clear air, gentle sun.", "Trời trong, nắng nhẹ.")],
  ];
  return `<div class="say-see" data-turns><div class="turns">${rows.map(([say, , answer], i) => `<button type="button" data-turn-to="${i}" aria-pressed="${i === 0}"><b>${say}</b><span>${answer}</span></button>`).join("")}</div><div class="turn-pictures">${rows.map(([say, path], i) => `<img${i ? " hidden" : ""} ${i ? "data-src" : "src"}="${asset(path)}" alt="${esc(say)}" width="800" height="450">`).join("")}</div></div>`;
}

// ---- three drafts of one corner, and the one that stayed
export function drafts(c) {
  const { t, pic } = c, list = [["img/drafts/1.webp", t("Draft one", "Bản nháp một"), t("Good light. But the stall could stand in any village.", "Ánh sáng đẹp. Nhưng sạp hàng này đặt ở làng nào cũng được.")], ["img/drafts/2.webp", t("Draft two", "Bản nháp hai"), t("The bread is seen at once. The small thief looks like every goblin.", "Nhìn là thấy bánh mì ngay. Nhưng tên trộm nhỏ trông như mọi con yêu tinh khác.")], ["img/drafts/3.webp", t("Draft three", "Bản nháp ba"), t("The evening is warm. But who wants to steal here?", "Buổi chiều ấm áp. Nhưng ai là kẻ muốn ăn trộm ở đây?")], ["img/keep/4.webp", t("The one that stayed", "Bản được giữ lại"), t("The shelf, the last loaves, the thief with a pot on his head: one sees the whole game.", "Kệ bánh, mấy ổ cuối cùng, tên trộm đội nồi: nhìn là hiểu cả game.")]];
  return `<div class="drafts" data-turns data-turns-start="3"><div class="turn-pictures">${list.map(([path, name], i) => pic(path, name, {}).replace("<img", `<img${i === 3 ? "" : " hidden"}`)).join("")}</div><div class="turns">${list.map(([, name, words], i) => `<button type="button" data-turn-to="${i}" aria-pressed="${i === 3}"><b>${name}</b><span>${words}</span></button>`).join("")}</div></div>`;
}

// ---- who gets through which door: five kinds of people, four words
export function doors(c) {
  const { t } = c, people = [t("you", "bạn"), t("people with edit rights", "người có quyền sửa"), t("up to 10 invited testers", "tối đa 10 người được mời thử"), t("16 and older, age-checked", "từ 16 tuổi, đã xác minh"), t("under 16", "dưới 16 tuổi")];
  const rows = [[t("save", "lưu"), 0, "save"], [t("publish, private", "xuất bản, riêng tư"), 3, "publish"], [t("release", "phát hành"), 4, "release"], [t("all ages, later", "mọi lứa tuổi, sau này"), 5, "all"]], figure = (on) => `<svg viewBox="0 0 24 34" width="24" height="34" aria-hidden="true"><path class="${on ? "in" : "out"}" d="M8 2h8l2 3v5l-2 3H8l-2-3V5zM5 15h14l2 3v9h-4v6H7v-6H3v-9z"/></svg>`;
  return `<div class="scroll"><table class="doors"><thead><tr><th>${t("After the word", "Sau từ này")}</th>${people.map((p) => `<th>${p}</th>`).join("")}</tr></thead><tbody>${rows.map(([word, n, id]) => `<tr id="door-${id}"><td><b>${word}</b></td>${people.map((p, i) => `<td>${figure(i < n)}<span class="hide">${i < n ? t("can play", "chơi được") : t("cannot play", "không chơi được")}</span></td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

// ---- dates that will change something, with the days that are left (counted in the browser)
export function calendar(c) {
  const { t, v, lists, out, lang } = c, list = Object.entries(lists.rules).filter(([id]) => id.startsWith("date.")).sort((a, b) => String(a[1].value).localeCompare(String(b[1].value))), show = (d) => (lang === "vi" ? String(d).split("-").reverse().join("/") : String(d));
  return `<ol class="calendar">${list.map(([id, r]) => `<li id="${id.replace(".", "-")}-day"><time datetime="${r.value}">${show(r.value)}</time><span class="left" data-days="${r.value}" data-words="${t("in {n} days", "còn {n} ngày")}|${t("since {n} days", "đã {n} ngày")}"></span><p>${v("rules", id, r.say)} ${r.link ? out(r.link, t("Page", "Trang gốc")) : ""}</p></li>`).join("")}</ol>`;
}

// ---- a film as a bar: its length, and the minutes that matter
const seconds = (at) => String(at).split(":").reduce((s, x) => s * 60 + Number(x), 0);
export function reel(c, film, short) {
  const long = seconds(film.long); if (!film.minutes.length || !long) return "";
  return `<div class="reel" role="group" aria-label="${c.t("Minutes that matter", "Những phút đáng xem")}">${film.minutes.map((m) => `<a style="left:${Math.min(98.5, (seconds(m.at) / long) * 100).toFixed(1)}%" href="${esc(m.link)}" rel="noopener" title="${esc(m.at)} ${esc(short(m.subject))}" aria-label="${esc(m.at)} ${esc(short(m.subject))}"></a>`).join("")}</div>`;
}

// ---- a small script with real faults; the messages are those of "rbx check" from 23 December 2026
const CODE_LINES = ['local store = DataStoreService:GetDataStore("Gems")', 'local buy = Instance.new("RemoteEvent")', "", "Players.PlayerAdded:Connect(function(player)", "\tlocal ok, value = pcall(function()", "\t\treturn store:GetAsync(player.Name)", "\tend)", "\tgems[player] = value or 0", "end)", "", "buy.OnServerEvent:Connect(function(player, price)", "\tgems[player] -= price", "\twait(1)", "end)", "", "Players.PlayerRemoving:Connect(function(player)", "\tstore:SetAsync(player.Name, gems[player])", "end)"];
const FOUND = [
  [1, "bad", "A RemoteEvent is made by hand. A remote outside of Net has no check and no speed limit: every cheater may send anything, thousands of times.", "Một RemoteEvent được tạo bằng tay. Remote nằm ngoài Net thì không được kiểm tra và không giới hạn tốc độ: kẻ gian lận gửi gì cũng được, hàng nghìn lần."],
  [5, "bad", "The save is stored under the name of the player. Use the number: \"User_\" .. player.UserId.", "Dữ liệu được lưu theo tên người chơi. Hãy dùng số: \"User_\" .. player.UserId. Đổi tên là mất hết đồ."],
  [7, "bad", "When Roblox does not answer, the player goes on with a start value here, and line 17 saves it over the real one.", "Khi Roblox không trả lời, người chơi bắt đầu lại bằng giá trị ban đầu, rồi dòng 17 lưu đè lên số thật."],
  [11, "bad", "\"price\" comes from the player and is booked as it is. A cheater writes his own number here.", "\"price\" do máy người chơi gửi lên và được trừ y nguyên. Kẻ gian lận tự ghi giá của mình vào đây."],
  [12, "look", "wait() is the old way. Write task.wait.", "wait() là cách cũ. Hãy viết task.wait."],
  [16, "bad", "Players are saved by hand, but nothing saves them when the server closes.", "Người chơi được lưu bằng tay, nhưng khi server đóng thì không có gì lưu cho họ."],
];
export function faults(c) {
  const { t, lang } = c, at = new Map(FOUND.map((f) => [f[0], f])), L = lang === "vi" ? 3 : 2;
  return `<div class="faults" data-faults><ol class="lines">${CODE_LINES.map((line, i) => { const f = at.get(i), text = `<code>${esc(line.replace(/\t/g, "  ")) || " "}</code>`; return `<li>${f ? `<button type="button" class="${f[1]}" data-fault="${i}" aria-expanded="${i === 7}">${text}</button>` : text}</li>`; }).join("")}</ol><div class="found" role="status">${FOUND.map((f) => `<p data-for="${f[0]}"${f[0] === 7 ? "" : ' class="later"'}><b class="${f[1]}">${f[1]}</b> ${t("line", "dòng")} ${f[0] + 1}<br>${esc(f[L])}</p>`).join("")}</div></div>`;
}

// ---- the way of the newcomer over a photograph from above. The camera stands 1500 studs over (10, 10) with 7.2 degrees: that gives the scale.
export function way(c, visit) {
  const { t, asset } = c, high = 2 * 1500 * Math.tan((3.6 * Math.PI) / 180), wide = (high * 4) / 3, at = (s) => { const k = 1500 / (1500 - s.at[1]); return [(((s.at[0] - 10) * k) / wide + 0.5) * 1200, (((s.at[2] - 10) * k) / high + 0.5) * 900].map((x) => x.toFixed(0)); }, points = visit.steps.map(at);
  return `<div class="way-map"><img src="${asset("img/above.webp")}" width="1200" height="900" loading="lazy" alt="${t("The island from above: a long dock, a quay with stalls, four houses, the lighthouse on the left", "Hòn đảo nhìn từ trên xuống: bến dài, cầu cảng có quầy hàng, bốn căn nhà, hải đăng bên trái")}"><svg viewBox="0 0 1200 900" role="img" aria-label="${t("The way of the newcomer from the dock to the houses and back", "Lối đi của người chơi mới từ bến đến dãy nhà rồi quay lại")}"><polyline class="under" points="${points.map((p) => p.join(",")).join(" ")}"/><polyline points="${points.map((p) => p.join(",")).join(" ")}" pathLength="100"/>${points.map(([x, y], i) => (i ? `<circle cx="${x}" cy="${y}" r="5"/>` : `<circle class="start" cx="${x}" cy="${y}" r="13"/>`)).join("")}</svg></div>`;
}

// ---- what do I need? two questions, and only the facts that count for the answer
export function helper(c, facts) {
  const { t } = c, ages = [["12", t("under 13", "dưới 13")], ["13", t("13 to 17", "13 đến 17")], ["18", t("18 or older", "18 trở lên")]], who = [["me", t("me and a few friends", "mình và vài người bạn")], ["16", t("players of 16 and older", "người chơi từ 16 tuổi")], ["all", t("players of every age", "người chơi mọi lứa tuổi")]];
  // fact, for which of my ages, for which players
  const need = [["release.private-first", "12 13 18", "me"], ["release.early-testers", "12 13 18", "me"], ["account.age-days", "12 13 18", "16 all"], ["account.age-check", "12 13 18", "16 all"], ["account.id-age", "12 13", "16 all"], ["release.first-audience", "12 13 18", "16"], ["release.first-is-free", "12 13 18", "16"], ["release.one-question", "12 13 18", "16"], ["account.two-step", "12 13 18", "all"], ["account.adult-needs-id", "18", "all"], ["release.all-ages-fee", "12 13 18", "all"], ["release.all-ages-months", "12 13 18", "all"], ["release.all-ages-players", "12 13 18", "all"], ["rating.minutes", "12 13 18", "all"]];
  const list = facts(c, need.map(([id]) => id)).replace(/<li id="([^"]+)"/g, (whole, id) => { const [, age, for_] = need.find(([x]) => x.replace(/\./g, "-") === id); return `<li id="need-${id}" data-age="${age}" data-who="${for_}"`; });
  const keys = (name, title, options, on) => `<div class="ask" role="group" aria-label="${title}"><b>${title}</b><div class="keys">${options.map(([k, words]) => `<button type="button" data-${name}-pick="${k}" aria-pressed="${k === on}">${words}</button>`).join("")}</div></div>`;
  return `<div class="helper" data-helper>${keys("age", t("How old are you?", "Bạn bao nhiêu tuổi?"), ages, "13")}${keys("who", t("Who shall play?", "Ai sẽ chơi?"), who, "16")}<p class="note" data-age="12" data-who="me 16 all">${t("Do everything about the account together with a parent.", "Mọi chuyện về tài khoản, hãy làm cùng bố mẹ.")}</p>${list}</div>`;
}
