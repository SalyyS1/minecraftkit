// The start page. Its words are here in both languages side by side; the island behind them is live/home.mjs.
import { esc, frame } from "../shell.mjs";
import { keepPic } from "./_shows.mjs";

export const nav = { en: "Start", vi: "Trang đầu" }, id = "";
export const title = { en: "make a Roblox game by talking", vi: "làm game Roblox bằng lời nói" };
export const say = { en: "A free kit with which an AI assistant builds a Roblox game together with you. Walk through an island made with it, change it with a sentence, and see what you need to start.", vi: "Bộ kit miễn phí giúp trợ lý AI làm game Roblox cùng bạn. Dạo quanh hòn đảo làm bằng bộ kit, đổi nó bằng một câu nói, và xem cần gì để bắt đầu." };

const SAY = [
  { id: "lighthouse", words: ["Put a lighthouse on the rock", "Đặt một ngọn hải đăng lên mỏm đá"], answer: (f) => [`Done. ${f.lighthouse.parts} parts, and its light goes round.`, `Xong. ${f.lighthouse.parts} khối, đèn đang quay.`] },
  { id: "noodles", words: ["Open a noodle stall at the dock", "Mở một quầy mì ngoài bến"], answer: () => ["Open. Three stools, and the lamps are on.", "Mở rồi. Có ba cái ghế, đèn đã bật."] },
  { id: "night", words: ["Make it night", "Cho trời tối đi"], answer: () => ["Night. Now the lamps do the work.", "Tối rồi. Giờ đèn mới đáng tiền."] },
  { id: "lanterns", words: ["Let lanterns rise", "Thả đèn trời lên"], answer: () => ["Thirty lanterns are in the air.", "Ba mươi chiếc đèn đang bay."] },
  { id: "rain", words: ["Let it rain", "Cho mưa xuống"], answer: () => ["Clouds first, then rain.", "Mây kéo tới, rồi mưa."] },
];
export const PIECES = { windmill: "windmill", cabin: "cabin", tree: "old-tree", gumball: "giant-gumball", shuttle: "shuttle", knight: "stone-knight" };
// Words the line on the start page understands, without accents: what is asked for first counts first.
const UNDERSTAND = [["undo", "undo|before|back|quay lai|luc nay|tra lai|bo di"], ["noodles", "noodle|ramen|stall|quay mi|mi |shop|quan"], ["lanterns", "sky lantern|lanterns|den troi|long den|tha den"], ["lighthouse", "lighthouse|light house|hai dang|tower|thap"], ["rain", "rain|wet|mua"], ["mood:snow-morning", "snow|winter|cold|tuyet|mua dong|lanh"], ["mood:story-dusk", "sunset|dusk|evening|hoang hon|chieu|sunrise"], ["mood:pink-dawn", "dawn|pink|binh minh|hong"], ["mood:moon-fog", "fog|mist|scary|horror|suong|dang so|kinh di|ma "], ["mood:storm", "storm|thunder|bao|giong"], ["mood:neon-night", "neon|city|cyber|thanh pho"], ["mood:desert-heat", "desert|hot|sa mac|nong"], ["mood:village-morning", "morning|buoi sang|sang som"], ["mood:clear-noon", "noon|sunny|day|bright|trua|nang|ngay|sang"], ["night", "night|dark|moon|stars|toi|dem|trang|sao"], ["piece:windmill", "windmill|mill|coi xay"], ["piece:cabin", "cabin|house|home|nha"], ["piece:tree", "tree|forest|cay|rung"], ["piece:gumball", "gumball|candy|keo"], ["piece:shuttle", "space|rocket|ship|tau vu tru|phi thuyen"], ["piece:knight", "knight|castle|hiep si|lau dai"]];
const PIECE_NAMES = { windmill: ["Windmill", "Cối xay gió"], cabin: ["Log cabin", "Nhà gỗ"], tree: ["Old tree", "Cây cổ thụ"], gumball: ["Giant gumball machine", "Máy kẹo khổng lồ"], shuttle: ["Small space ship", "Tàu vũ trụ nhỏ"], knight: ["Stone knight", "Hiệp sĩ đá"] };
export const EFFECTS = ["coin", "explosion", "level-up", "lightning", "chest", "heal", "ice-burst", "portal", "win"];
export const SIX = [
  { id: "amber-vale", words: ["a knight village where we defend the bread from monsters", "ngôi làng hiệp sĩ, tụi mình giữ bánh mì khỏi quái vật"] },
  { id: "lucky-fox", words: ["a neon night market where I sell noodles", "chợ đêm đèn neon, mình bán mì"] },
  { id: "mango-dock", words: ["a cozy fishing game by the sea", "game câu cá yên bình bên bờ biển"] },
  { id: "lantern-hollow", words: ["a scary forest at night where you only have a lamp", "khu rừng đêm đáng sợ, chỉ có một cây đèn"] },
  { id: "orbit-garden", words: ["a space station where friends keep the plants alive", "trạm vũ trụ, cả nhóm cùng giữ cây sống"] },
  { id: "wish-hill", words: ["a bright funny obby for my little brother", "obby vui nhộn, sáng sủa cho em trai mình"] },
];

// The wheel: every wedge shows four colours of the same place under one light, taken out of its photograph (ready/lights.json).
// Around it goes from bright to dark, and in each half from warm to cold, so that neighbours look alike.
const parts = (h) => { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }, bright = (h) => parts(h).reduce((s, v, i) => s + v * [0.3, 0.59, 0.11][i], 0), warm = (h) => { const [r, , b] = parts(h); return r - b; };
export function wheelOrder(colours) { const list = Object.keys(colours).sort((a, b) => bright(colours[b][1]) - bright(colours[a][1])), half = Math.ceil(list.length / 2), by = (a, b) => warm(colours[b][1]) - warm(colours[a][1]); return [...list.slice(0, half).sort(by), ...list.slice(half).sort((a, b) => -by(a, b))]; }
export function wheel(c, { attr = "data-mood" } = {}) {
  const { lists, v, t, facts } = c, list = wheelOrder(facts.lights).filter((id) => lists.moods[id]), n = list.length, at = (k, r) => { const a = (k / n) * Math.PI * 2 - Math.PI / 2; return `${(50 + Math.cos(a) * r).toFixed(2)}% ${(50 + Math.sin(a) * r).toFixed(2)}%`; };
  const wedge = (i) => { const gap = 0.045; return `polygon(${at(i + gap, 50)}, ${at(i + 0.5, 50.2)}, ${at(i + 1 - gap, 50)}, ${at(i + 1 - gap * 1.8, 25)}, ${at(i + gap * 1.8, 25)})`; };
  return `<div class="wheel" role="group" aria-label="${t("Moods of light", "Các kiểu ánh sáng")}">${list.map((mood, i) => { const [sky, far, sea, ground] = facts.lights[mood]; return `<button type="button" ${attr}="${mood}" data-name="${esc(moodName(mood, c.lang))}" data-words="${esc(v("looks", `mood ${mood}`, lists.moods[mood].say, { raw: true }))}" aria-pressed="${mood === "golden"}" aria-label="${esc(moodName(mood, c.lang))}" style="clip-path:${wedge(i)};background:radial-gradient(closest-side, ${ground} 0 59%, ${sea} 59.5% 68%, ${far} 68.5% 80%, ${sky} 80.5%)"></button>`; }).join("")}</div>`;
}
const MOODS_VI = { "toy-day": "Ngày đồ chơi", "clear-noon": "Trưa trong", "bright-jump": "Sáng nhẹ tênh", storybook: "Truyện tranh", "candy-dusk": "Hoàng hôn kẹo", "village-afternoon": "Chiều làng", golden: "Nắng vàng", "sea-morning": "Sáng biển", "pink-dawn": "Bình minh hồng", "village-morning": "Sáng ở làng", "story-dusk": "Chạng vạng", "snow-morning": "Sáng tuyết", "blue-hour": "Giờ xanh", storm: "Bão", "desert-heat": "Nắng sa mạc", "lantern-night": "Đêm lồng đèn", "moon-fog": "Trăng sương mù", "campfire-evening": "Tối lửa trại", "misty-forest": "Rừng sương", "dark-rooms": "Phòng tối", "cave-glow": "Hang phát sáng", "neon-night": "Đêm neon", "neon-rain": "Mưa neon", "city-sundown": "Hoàng hôn phố", "show-night": "Đêm sân khấu", "clean-station": "Trạm trắng", "orbit-night": "Đêm vũ trụ", "red-alert": "Báo động đỏ", "bright-shop": "Cửa hàng sáng", "warm-room": "Phòng ấm" };
export const moodName = (mood, lang = "en") => (lang === "vi" && MOODS_VI[mood]) || mood.replace(/-/g, " ").replace(/^./, (l) => l.toUpperCase());

export function body(c) {
  const { lang, t, v, lists, href, asset, pic, copy, facts } = c, L = lang === "vi" ? 1 : 0, groups = facts.island.groups, visit = facts.visit, effect = Object.fromEntries(lists.effects.map((e) => [e.id, e])), sized = Object.fromEntries(lists.pieces.map((p) => [p.id, p]));
  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`, step = (n) => Number(n ?? 0).toFixed(0);
  const rowWords = (r) => ({ start: t("They stand on the dock and see the mark of the first coin.", "Họ đứng trên bến và thấy dấu chỉ đồng xu đầu tiên."), coin: r.n === 1 ? t("The first coin.", "Đồng xu đầu tiên.") : t(`Coin number ${r.n}.`, `Đồng xu thứ ${r.n}.`), gap: t(`From here on nothing new for ${step(r.seconds)} seconds. This is a fault. The assistant has to repair it before it says "done".`, `Từ đây suốt ${step(r.seconds)} giây không có gì mới. Đây là lỗi. Trợ lý AI phải sửa trước khi nói là xong.`), end: t("Three minutes are over.", "Hết ba phút.") })[r.kind];
  const data = {
    world: { file: asset("worlds/island.world"), land: asset("worlds/island.land") }, flat: asset("img/island-full.webp"), light: asset("img/light/golden.webp"), coins: facts.island.coins, beam: 50, moods: lists.moods, visit: { ...visit, pace: 9 },
    say: [...SAY.map((s) => ({ id: s.id, words: s.words[L], answer: s.answer(groups)[L] })), { id: "undo", words: t("It was better before", "Lúc nãy đẹp hơn"), answer: t("Back to how it was. Nothing is ever lost.", "Đã trả lại như cũ. Không mất gì cả.") }],
    pieces: Object.fromEntries(Object.entries(PIECES).map(([k, piece]) => [k, { size: sized[piece].size, words: t(`${sized[piece].size.join(" x ")} studs, ${groups[k].parts} parts. A player is 5 studs high.`, `${sized[piece].size.join(" x ")} stud, ${groups[k].parts} khối. Người chơi cao 5 stud.`) }])),
    effects: Object.fromEntries([...EFFECTS, "rain"].map((e) => [e, { ...effect[e], words: v("effects", `${e} see`, effect[e].see, { raw: true }) }])),
    understand: UNDERSTAND, words: { light: t("There. That light is called", "Đây. Kiểu ánh sáng này tên là"), stands: t("It stands on the meadow behind the lighthouse. Scroll down to see it.", "Nó đứng trên bãi cỏ sau ngọn hải đăng. Cuộn xuống để xem."), lost: t("This page knows only a few wishes. An assistant with the kit understands your own words.", "Trang này chỉ hiểu vài điều ước. Trợ lý AI dùng bộ kit thì hiểu lời của bạn."), nothing: t("There is nothing to take back.", "Chưa có gì để trả lại."), walkKeys: t("Walk with W A S D, jump with the space bar, turn by dragging. Esc brings you back.", "Đi bằng W A S D, nhảy bằng phím cách, kéo chuột để quay. Esc để quay lại."), walkThumb: t("Left thumb walks, right thumb turns.", "Ngón trái để đi, ngón phải để quay."), allCoins: t("All ten. That was the whole first version of this game.", "Đủ mười xu. Bản đầu tiên của game chỉ có vậy."), goal: t("You reached the goal.", "Bạn đã đến đích.") },
  };
  const next = [
    ["start", t("Get started", "Bắt đầu"), t("The command, with Studio and without, and the first ten minutes.", "Câu lệnh, có hoặc không có Studio, và mười phút đầu tiên.")],
    ["account", t("Your account", "Tài khoản của bạn"), t("What Roblox asks for before a game goes public.", "Roblox đòi gì trước khi game được công khai.")],
    ["learn", t("Learn", "Học"), t(`${lists.films.length} films with the minute that matters, and open games to read.`, `${lists.films.length} video kèm đúng phút cần xem, và các game mã mở để đọc.`)],
  ];
  return frame(c, `<canvas id="world" tabindex="-1" aria-label="${t("A small harbour island, drawn live", "Một hòn đảo có bến cảng nhỏ, vẽ trực tiếp")}"></canvas>
<div class="still" aria-hidden="true">${pic("img/island.webp", "", { lazy: false, sizes: "100vw" })}</div>
<main id="page" tabindex="-1">
<section class="hero" data-stop="talk">
<div class="lead"><h1>${t("Make a Roblox game by talking", "Làm game Roblox bằng lời nói")}</h1>
<p>${t("You say what you want. An AI assistant builds it with RBXKit, a free kit: the place, the rules, the screens, the sound. This island was made that way. Say something to it.", "Bạn nói điều mình muốn. Trợ lý AI dùng RBXKit, bộ kit miễn phí, để dựng thế giới, luật chơi, màn hình và âm thanh. Hòn đảo này được làm như thế. Thử nói với nó một câu.")}</p></div>
<div class="talk"><div id="log" role="log" aria-live="polite"></div>
<form class="typing" id="own"><label class="hide" for="line">${t("Say something to the island", "Nói gì đó với hòn đảo")}</label><input id="line" type="text" maxlength="80" autocomplete="off" enterkeyhint="send" placeholder="${t("Or write: sunset, snow, a windmill", "Hoặc tự viết: hoàng hôn, tuyết, cối xay gió")}"><button>${t("Say it", "Nói")}</button></form>
<div class="says">${SAY.map((s) => `<button type="button" data-say="${s.id}">${s.words[L]}</button>`).join("")}<button type="button" data-say="undo" id="undo" disabled>${t("It was better before", "Lúc nãy đẹp hơn")}</button></div></div>
<div class="go"><button type="button" class="main" data-walk>${t("Walk around here", "Vào đảo đi dạo")}</button><a class="second" href="${href("start")}">${t("How to get it", "Cách cài đặt")}</a></div>
</section>

<section class="stop" data-stop="pieces"><div class="sheet left">
<h2>${t(`${lists.pieces.length} things that already fit together`, `${lists.pieces.length} món đồ đã khớp sẵn với nhau`)}</h2>
<p>${t("From a crate to a castle. Each one finds its ground, takes the colours of the look you chose, and has the right size beside a player. Put one on the meadow:", "Từ cái thùng gỗ đến cả tòa lâu đài. Món nào cũng tự đứng vững trên mặt đất, tự đổi màu theo phong cách bạn chọn, và đúng cỡ so với người chơi. Đặt thử một món lên bãi cỏ:")}</p>
<div class="keys">${Object.keys(PIECES).map((k) => `<button type="button" data-piece="${k}" aria-pressed="${k === "windmill"}">${PIECE_NAMES[k][L]}</button>`).join("")}</div>
<p id="piece-size" class="fact" role="status">${data.pieces.windmill.words}</p>
<p><a href="${href("world")}">${t("All pieces with picture and size", "Xem tất cả, có hình và kích thước")}</a></p></div></section>

<section class="stop" data-stop="light"><div class="sheet right dial">
<h2>${t(`One place, ${Object.keys(lists.moods).length} kinds of light`, `Một nơi, ${Object.keys(lists.moods).length} kiểu ánh sáng`)}</h2>
<p>${t("Light decides whether a place feels cosy or dangerous. Press a wedge: from outside to inside you see sky, horizon, sea and ground.", "Ánh sáng quyết định một nơi ấm áp hay đáng sợ. Bấm vào một ô: từ ngoài vào trong là trời, chân trời, biển và mặt đất.")}</p>
<div class="round">${wheel(c)}<p role="status"><b id="mood-name">${moodName("golden", lang)}</b><span id="mood-say">${esc(v("looks", "mood golden", lists.moods.golden.say, { raw: true }))}</span></p></div></div></section>

<section class="stop" data-stop="effects"><div class="sheet left">
<h2>${t("Something happens, and one sees and hears it", "Có chuyện xảy ra là thấy ngay, nghe ngay")}</h2>
<p>${t("Press one. It burns on the beach in front of you, and the sound is made in your browser.", "Bấm thử một cái. Hiệu ứng nổ ngay trên bãi biển trước mặt, còn âm thanh được tạo ngay trong trình duyệt.")}</p>
<div class="keys big">${EFFECTS.map((e) => `<button type="button" data-effect="${e}">${esc(v("effects", `${e} name`, effect[e].name, { raw: true }))}</button>`).join("")}</div>
<p id="effect-say" class="fact" role="status">${t("What you see is written here.", "Bấm rồi, mô tả sẽ hiện ở đây.")}</p>
<p class="both"><button type="button" class="plain" id="ears" aria-pressed="true">${t("Sound", "Âm thanh")}</button><a href="${href("effects")}">${t(`All ${lists.effects.length} effects and ${lists.sounds.length} sounds`, `Cả ${lists.effects.length} hiệu ứng và ${lists.sounds.length} âm thanh`)}</a></p></div></section>

<section class="stop" data-stop="newcomer"><div class="sheet right walkers">
<h2>${t("Somebody plays it before you do", "Có người chơi thử trước cả bạn")}</h2>
<p>${t(`Six test players who had never seen this island walked it. This is number ${visit.number}. The line is their real way, the clock runs ${data.visit.pace} times as fast.`, `Sáu người chơi thử chưa từng biết đảo này đã đi một vòng. Đây là người số ${visit.number}. Đường kẻ là lối họ đi thật, đồng hồ chạy nhanh gấp ${data.visit.pace} lần.`)}</p>
<div class="watch"><div class="dial-clock" aria-hidden="true"><i id="clock-hand"></i></div><b id="clock">0:00</b><button type="button" class="plain" id="again">${t("Once more", "Xem lại")}</button></div>
<ol id="visit">${visit.rows.map((r) => `<li class="${r.kind}"><time>${clock(r.time)}</time><span>${rowWords(r)}</span></li>`).join("")}</ol>
<p><a href="${href("players")}">${t("Who the test players are", "Người chơi thử là ai")}</a></p></div></section>

<section class="six" data-lid><h2>${t("Six sentences, six worlds", "Sáu câu nói, sáu thế giới")}</h2>
<p class="under">${t("This is what stands there after the first sentence, untouched. From here on you talk about it.", "Đây là những gì hiện ra sau câu đầu tiên, chưa sửa gì. Từ đây bạn cứ nói tiếp.")}</p>
<div class="six-row"><div class="six-words" role="tablist" aria-label="${t("Six sentences", "Sáu câu nói")}" aria-orientation="vertical">${SIX.map((s, i) => `<button type="button" role="tab" id="six-${s.id}" aria-controls="pic-${s.id}" aria-selected="${i === 0}" tabindex="${i ? -1 : 0}" data-game="${s.id}">${s.words[L]}</button>`).join("")}</div>
<div class="six-pictures">${SIX.map((s, i) => `<figure role="tabpanel" id="pic-${s.id}" aria-labelledby="six-${s.id}"${i ? "" : ' class="on"'}>${pic(`img/six/${s.id}.webp`, s.words[L], { sizes: "(max-width: 900px) 100vw, 72vw" })}</figure>`).join("")}</div></div></section>

<section class="rule" data-lid><div class="rule-picture">${keepPic(c, 7, { sizes: "100vw" })}</div>
<div class="rule-words"><h2>${t("The rule comes before the beauty", "Luật chơi trước, đẹp tính sau")}</h2>
<p>${t("Carry Keep is the first game we make with the kit. You carry the towers on your back, because there are never enough of them. Before anybody drew a house, the rule had to be fun on grey ground, and a player who ignores it had to lose.", "Carry Keep là game đầu tiên tụi mình làm bằng bộ kit. Bạn phải cõng tháp trên lưng chạy đi chạy lại, vì tháp không bao giờ đủ. Trước khi vẽ căn nhà nào, luật chơi phải vui ngay trên nền xám, và ai bỏ qua luật thì phải thua.")}</p>
<dl><div><dt>300 / 300</dt><dd>${t("nights lost by a test player who never carries", "đêm thua, nếu người chơi thử không bao giờ cõng tháp")}</dd></div><div><dt>288 / 300</dt><dd>${t("nights won by one who carries well", "đêm thắng, nếu người chơi thử cõng giỏi")}</dd></div></dl>
<p class="both"><a class="main" href="${href("games/carry-keep")}">${t("Play the rule in your browser", "Chơi thử luật ngay trên trình duyệt")}</a><span>${t("A grey trial, not the finished game.", "Bản thử màu xám, chưa phải game hoàn chỉnh.")}</span></p><p class="from"><a href="${href("about")}#credits">${t("The pictures show pieces by us and by Synty Studios", "Trong hình có đồ của tụi mình và của Synty Studios")}</a></p></div></section>
${facts.screens ? screens(c) : ""}
<section class="stop" data-stop="release"><div class="sheet left">
<h2>${t("Then it goes out to the players", "Rồi game đến tay người chơi")}</h2>
<p>${t("The kit plans the way from the first sentence to the release. The assistant does the work of each day, you say yes or no.", "Bộ kit vạch sẵn đường đi từ câu nói đầu tiên đến ngày phát hành. Trợ lý AI làm việc mỗi ngày, bạn gật hoặc lắc.")}</p>
<ol class="way">${lists.stations.map((s) => `<li>${v("days", `${s.id} title`, s.title)}</li>`).join("")}</ol>
<p>${t("Nothing is published without your clear yes. It never asks for your password, never spends Robux, and it cannot promise that people will like the game.", "Không có gì được phát hành nếu bạn chưa đồng ý rõ ràng. Bộ kit không bao giờ hỏi mật khẩu, không tiêu Robux, và không hứa trước là người ta sẽ thích game của bạn.")}</p>
<p><a href="${href("days")}">${t("The way, day by day", "Lộ trình từng ngày")}</a></p></div></section>

<section class="begin" data-lid><div class="begin-in"><h2>${t("Start this evening", "Bắt đầu ngay tối nay")}</h2>
<div class="begin-row"><div><p>${t("You need Node (the version marked LTS) and one AI assistant. Then this line:", "Bạn cần Node (bản ghi LTS) và một trợ lý AI. Rồi gõ dòng này:")}</p>${copy("npx rbxkit")}<p>${t("Open your assistant and say what you want, for example:", "Mở trợ lý AI lên và nói điều bạn muốn, ví dụ:")}</p>${copy(t("Use RBXKit and make me a cozy fishing game for Roblox. Show me pictures first.", "Dùng RBXKit làm cho mình một game câu cá yên bình trên Roblox. Cho mình xem hình trước."))}</div>
<dl class="costs"><div><dt>${t("The kit", "Bộ kit")}</dt><dd>${t("costs nothing", "không mất tiền")}</dd></div><div><dt>${t("The assistant", "Trợ lý AI")}</dt><dd>${t("free with limits, or from 8 to 20 dollars a month (23 December 2026)", "miễn phí nhưng có giới hạn, hoặc từ 8 đến 20 đô la mỗi tháng (23/12/2026)")}</dd></div><div><dt>Roblox Studio</dt><dd>${t("free, and not needed on the first day", "miễn phí, ngày đầu chưa cần đến")}</dd></div><div><dt>${t("Computer", "Máy tính")}</dt><dd>${t("Windows, macOS or Linux. A phone alone is not enough.", "Windows, macOS hoặc Linux. Chỉ có điện thoại thì chưa đủ.")}</dd></div></dl></div>
<ul class="roads">${next.map(([page, head, words]) => `<li><a href="${href(page)}"><b>${head}</b><span>${words}</span></a></li>`).join("")}</ul></div></section>
</main>
<div id="walk-bar" hidden><button type="button" id="leave" class="main">${t("Back to the page", "Về lại trang")}</button><p><span>${t("Coins", "Xu")}</span> <b id="coins">0 / ${facts.island.coins}</b></p><div id="stick" aria-hidden="true"><i></i></div><button type="button" id="jump" aria-label="${t("Jump", "Nhảy")}"></button></div>
<p id="tell" role="status"></p>
<script type="application/json" id="home-data">${JSON.stringify(data).replace(/</g, "\\u003c")}</script>`, { styles: ["home.css"], scripts: `<script type="module" src="${asset("home.js")}"></script>`, head: `<noscript><style>[data-walk],.talk,.keys,.wheel,.watch,#effect-say,#ears{display:none!important}#visit li{opacity:1}.six-pictures figure{position:static;opacity:1;visibility:visible}.six-pictures{aspect-ratio:auto;max-height:none}</style></noscript>\n<link rel="preload" href="${asset("worlds/island.world")}" as="fetch" crossorigin>\n` });
}

function screens(c) {
  const { t, pic, href, facts } = c;
  return `<section class="glass" data-lid><h2>${t("Screens that belong to the game", "Màn hình đúng chất của game")}</h2><p class="under">${t("The shop of Carry Keep is a workbench, the prize is a shelf of bread. Drawn for a phone first.", "Shop của Carry Keep là một cái bàn thợ, phần thưởng là một kệ bánh mì. Vẽ cho điện thoại trước.")}</p><div class="glass-row">${facts.screens.home.map((s) => pic(s.file, s.say[c.lang], { sizes: "(max-width: 900px) 90vw, 46vw" })).join("")}</div><p><a href="${href("screens")}">${t("All screens", "Tất cả màn hình")}</a></p></section>`;
}
