// Games, World, Screens, Effects, Code: what lies in the kit.
import { esc, slug, wiki } from "../shell.mjs";
import { moodName, SIX, wheel } from "./home.mjs";
import { KEEP, keepPic } from "./_shows.mjs";

const games = {
  id: "games", nav: { en: "Games", vi: "Các game" }, title: { en: "Games made with the kit", vi: "Game làm bằng bộ kit" },
  say: { en: "Carry Keep, the first game in work, playable as a grey trial in your browser. And six worlds, each the result of one sentence.", vi: "Carry Keep, game đầu tiên đang làm, chơi thử được bản màu xám ngay trên trình duyệt. Và sáu thế giới, mỗi cái ra đời từ một câu nói." },
  body(c) {
    const { t, h, pic, href, lang } = c, L = lang === "vi" ? 1 : 0;
    return wiki(c, {
      wide: true, picture: "img/keep/5.webp", alt: t(...KEEP[5]),
      intro: `<p>${t("No game made with RBXKit has been released to the public yet. What you find here is what really exists: one rule you can play, one village in its final look, and six first worlds.", "Chưa có game nào làm bằng RBXKit được phát hành công khai. Ở đây chỉ có những gì có thật: một luật chơi thử được, một ngôi làng đã lên hình hoàn chỉnh, và sáu thế giới đầu tiên.")}</p>`,
      body: `
<article class="feature"><a href="${href("games/carry-keep")}">${keepPic(c, 7, { lazy: false })}</a><div>${h(2, "Carry Keep", "carry-keep")}<p>${t("Night after night potlings come out of the wood to grab the bread. You have towers that shoot nails and soup, but never enough of them. So you carry them on your back to where they are needed, and slam them down.", "Đêm nào lũ potling cũng từ rừng kéo ra cướp bánh mì. Bạn có những cái tháp bắn đinh và bắn súp, nhưng không bao giờ đủ. Vì thế bạn cõng tháp trên lưng chạy đến chỗ đang cần, rồi nện nó xuống đất.")}</p><p><a class="main" href="${href("games/carry-keep")}">${t("Play the rule", "Chơi thử luật")}</a></p></div></article>
${h(2, t("Six sentences, six first worlds", "Sáu câu nói, sáu thế giới đầu tiên"), "six")}
<p>${t("Each picture is what stands there right after the sentence. There are ten coins to collect and a goal to reach, no more. This is where the talk begins.", "Mỗi tấm hình là những gì hiện ra ngay sau câu nói. Trong đó có mười đồng xu để nhặt và một cái đích để đến, chỉ vậy thôi. Từ đây mới bắt đầu trò chuyện.")}</p>
<div class="worlds">${SIX.map((s) => `<figure id="${s.id}" data-find="${esc(s.words[L])}">${pic(`img/six/${s.id}.webp`, s.words[L])}<figcaption>“${s.words[L]}”</figcaption></figure>`).join("")}</div>`,
    });
  },
};

const keep = {
  id: "games/carry-keep", nav: { en: "Carry Keep", vi: "Carry Keep" }, title: { en: "Carry Keep", vi: "Carry Keep" },
  say: { en: "A night defence in which you carry your towers on your back. Play its rule in the browser: a grey trial, with the proof that the rule is needed.", vi: "Game thủ thành ban đêm, bạn phải cõng tháp trên lưng. Chơi thử luật ngay trên trình duyệt: bản thử màu xám, kèm bằng chứng luật này thật sự cần." },
  body(c) {
    const { t, h, pic, href, asset } = c;
    return wiki(c, {
      wide: true, picture: "img/keep/6.webp", alt: t(...KEEP[6]),
      intro: `<p>${t("You never have enough towers. So you carry them.", "Tháp không bao giờ đủ. Vậy thì cõng chúng mà chạy.")}</p>`,
      body: `
<div class="play" id="play"><div class="play-cover">${pic("img/trial.webp", t("The grey trial: a road, a shelf with bread, a tower, small figures", "Bản thử màu xám: con đường, kệ bánh mì, cái tháp và mấy nhân vật nhỏ"), { lazy: false })}<button type="button" class="main" data-play="${asset("play/carry-keep.html")}">${t("Play the grey trial", "Chơi bản thử màu xám")}</button></div></div>
<p class="note">${t("This is a trial, not the finished game. Everything is grey on purpose, because only one question counts here: is it fun to carry? It runs in the browser, on a computer with W A S D, E and the space bar, on a phone with both thumbs.", "Đây là bản thử, chưa phải game hoàn chỉnh. Mọi thứ cố ý để màu xám, vì ở đây chỉ có một câu hỏi: cõng tháp có vui không? Chơi ngay trên trình duyệt: trên máy tính dùng W A S D, E và phím cách, trên điện thoại dùng hai ngón cái.")}</p>
${h(2, t("Does the game need its rule?", "Game có cần đến luật của nó không?"), "proof")}
<p>${t("Test players played 300 nights each. The first one sets the towers down once and never lifts them again, in the best places anybody found. The third carries well.", "Mỗi người chơi thử chơi 300 đêm. Người đầu tiên đặt tháp xuống một lần rồi không nhấc lên nữa, đặt ở những chỗ tốt nhất tìm được. Người thứ ba cõng tháp giỏi.")}</p>
<table class="bars"><thead><tr><th>${t("Test player", "Người chơi thử")}</th><th>${t("Nights won", "Số đêm thắng")}</th><th>${t("It usually ends at", "Thường kết thúc ở")}</th></tr></thead><tbody>
<tr><td>${t("never lifts a tower again", "không bao giờ nhấc tháp lên nữa")}</td><td><i style="--w:0"></i>0 / 300</td><td>${t("lamp 4, every time", "ngọn đèn thứ 4, lần nào cũng vậy")}</td></tr>
<tr><td>${t("carries, but clumsily", "có cõng, nhưng vụng")}</td><td><i style="--w:.0033"></i>1 / 300</td><td>${t("lamp 5", "ngọn đèn thứ 5")}</td></tr>
<tr><td>${t("carries well", "cõng giỏi")}</td><td><i style="--w:.96"></i>288 / 300</td><td>${t("the morning, with bread left", "sáng hôm sau, vẫn còn bánh mì")}</td></tr></tbody></table>
<p>${t("So the rule carries the game. Only after that was sure, the village was drawn.", "Vậy là luật này gánh cả game. Chắc chắn điều đó rồi, ngôi làng mới được vẽ.")}</p>
${h(2, t("The village", "Ngôi làng"), "village")}
<div class="worlds two">${[7, 4, 2, 5].map((n) => keepPic(c, n)).join("")}</div>
<p>${t("These are pictures of the place as it stands today. The figures, the towers and the screens are still in work, and nobody outside of the kit has played it yet.", "Đây là hình chụp ngôi làng như hiện nay. Nhân vật, tháp và màn hình vẫn đang làm, và chưa có ai ngoài nhóm làm bộ kit chơi thử.")}</p>
<p><a href="${href("days")}#rule">${t("Why the rule comes first", "Vì sao luật chơi phải có trước")}</a></p>`,
      scripts: `<script type="module" src="${asset("play.js")}"></script>`,
    });
  },
};

const FAMILIES = [["homes", { en: "Houses", vi: "Nhà cửa" }], ["castle", { en: "Castle and stone", vi: "Lâu đài, đá" }], ["things", { en: "Things", vi: "Đồ vật" }], ["plants", { en: "Plants and rocks", vi: "Cây và đá" }], ["light", { en: "Lamps", vi: "Đèn" }], ["water", { en: "Water", vi: "Dưới nước" }], ["city", { en: "City", vi: "Thành phố" }], ["space", { en: "Space station", vi: "Trạm vũ trụ" }], ["jump", { en: "To jump and play", vi: "Để nhảy và chơi" }], ["alive", { en: "People and animals", vi: "Người và thú" }], ["far", { en: "Far away", vi: "Ở phía xa" }]];
const world = {
  id: "world", nav: { en: "World", vi: "Thế giới" }, title: { en: "The world kit", vi: "Bộ dựng thế giới" },
  say: { en: "Every piece with picture and size, six looks, thirty kinds of light and the ready arrangements. Turn the pieces in your browser.", vi: "Từng món đồ có hình và kích thước, sáu phong cách, ba mươi kiểu ánh sáng và các khu dựng sẵn. Xoay từng món ngay trên trình duyệt." },
  body(c) {
    const { t, h, v, pic, lists, facts, asset, lang, has } = c, { things, families } = facts, shot = (p) => has(`img/things/${p.id}.webp`), list = [...lists.pieces].sort((a, b) => Number(shot(b)) - Number(shot(a)) || FAMILIES.findIndex(([f]) => f === families[a.id]) - FAMILIES.findIndex(([f]) => f === families[b.id]) || b.size[1] - a.size[1]);
    const nice = (id) => id.replace(/-/g, " ").replace(/^./, (l) => l.toUpperCase());
    return wiki(c, {
      wide: true, picture: "img/six/amber-vale.webp", alt: t("A stone path into a timber village", "Con đường đá dẫn vào ngôi làng gỗ"), scripts: `<script type="module" src="${asset("world.js")}"></script>`,
      intro: `<p>${t(`The assistant puts a place together from ${lists.pieces.length} pieces and ${lists.plans.length} ready arrangements. All of them follow one style, stand on their ground, and are measured: doors fit a body, ways are not too steep, nothing floats.`, `Trợ lý AI ghép một nơi từ ${lists.pieces.length} món đồ và ${lists.plans.length} khu dựng sẵn. Tất cả theo chung một phong cách, đứng vững trên mặt đất và được đo đạc: cửa vừa người, đường không quá dốc, không có gì lơ lửng.`)}</p>`,
      body: `
${h(2, t("Six looks", "Sáu phong cách"), "looks")}
<div class="worlds">${lists.styles.map((s) => { const six = { sunny: "wish-hill", island: "mango-dock", hearth: "amber-vale", lantern: "lantern-hollow", neon: "lucky-fox", orbit: "orbit-garden" }[s.id], colours = Object.values(s.share).flat().map((k) => /\b([0-9A-F]{6})\b/i.exec(s.looks[k] ?? "")?.[1]).filter(Boolean).map((x) => `#${x}`); return `<figure id="style-${s.id}" data-find="${esc(s.name)}">${pic(`img/six/${six}.webp`, s.say)}<figcaption><b>${esc(s.name)}</b> ${v("looks", `style ${s.id}`, s.say)}<span class="dots" aria-hidden="true">${colours.map((x) => `<i style="background:${x}"></i>`).join("")}</span></figcaption></figure>`; }).join("")}</div>
${h(2, t(`${Object.keys(lists.moods).length} kinds of light`, `${Object.keys(lists.moods).length} kiểu ánh sáng`), "light")}
<p>${t("The same island, only the light is different. Sky, sun, fog, clouds and the colour of the shadows change together.", "Cùng một hòn đảo, chỉ khác ánh sáng. Bầu trời, nắng, sương, mây và màu bóng đổ thay đổi cùng nhau.")}</p>
<div class="lights"><div class="round">${wheel(c, { attr: "data-light" })}<p role="status"><b id="light-name">${moodName("golden", lang)}</b><span id="light-say">${v("looks", "mood golden", lists.moods.golden.say, { raw: true })}</span></p></div><div class="light-picture">${Object.keys(lists.moods).filter((m) => has(`img/light/${m}.webp`)).map((m) => `<img ${m === "golden" ? "" : "hidden "}data-of="${m}" ${m === "golden" ? "src" : "data-src"}="${asset(`img/light/${m}.webp`)}" width="800" height="450" alt="${esc(moodName(m, lang))}: ${esc(v("looks", `mood ${m}`, lists.moods[m].say, { raw: true }))}">`).join("")}</div></div>
<details class="one"><summary>${t("All of them as a list", "Xem dạng danh sách")}</summary><table><tbody>${Object.entries(lists.moods).map(([m, x]) => `<tr id="mood-${m}" data-find="${esc(moodName(m, lang))}"><td><b>${esc(moodName(m, lang))}</b><br><code>${m}</code></td><td>${v("looks", `mood ${m}`, x.say)}</td><td class="from">${x.styles.join(", ")}</td></tr>`).join("")}</tbody></table></details>
${h(2, t("All pieces", "Tất cả món đồ"), "pieces")}
<p>${t("Sizes are wide x high x deep in studs. A player is 5 studs high. Press a picture and turn the piece.", "Kích thước là rộng x cao x sâu, tính bằng stud. Người chơi cao 5 stud. Bấm vào hình để xoay món đồ.")}</p>
<div class="sift" data-list="pieces-list"><input type="search" placeholder="${t("lamp, castle, tree", "đèn, lâu đài, cây")}" aria-label="${t("Search the pieces", "Tìm món đồ")}"><div class="keys">${FAMILIES.map(([f, name]) => `<button type="button" data-kind="${f}" aria-pressed="false">${name[lang]}</button>`).join("")}</div><p role="status"></p></div>
<ul class="pieces" id="pieces-list">${list.map((p) => `<li id="piece-${p.id}" data-kind="${families[p.id] ?? "things"}" data-find="${esc(nice(p.id))}">${shot(p) ? `<button type="button" data-turn="${p.id}" aria-label="${t("Turn", "Xoay")}: ${esc(nice(p.id))}">${pic(`img/things/${p.id}.webp`, "")}</button>` : ""}<b>${esc(nice(p.id))}</b><small>${p.size.join(" x ")}</small><p>${v("pieces", p.id, p.say)}</p></li>`).join("\n")}</ul>
${h(2, t("Ready arrangements", "Khu dựng sẵn"), "plans")}
<p>${t("Whole places with houses, ways, a landmark and cameras. A game begins on one of them and grows from there.", "Nguyên một khu có nhà, đường đi, điểm mốc và góc máy. Game bắt đầu từ một khu như thế rồi lớn dần.")}</p>
<table><tbody>${lists.plans.map((p) => `<tr id="plan-${p.id}" data-find="${esc(nice(p.id))}"><td><b>${esc(nice(p.id))}</b><br><small>${p.size.join(" x ")}</small></td><td>${v("pieces", `plan ${p.id}`, p.say)}</td></tr>`).join("")}</tbody></table>
<p class="note">${t("On these pages you see the pieces in own shapes that we made for this site. In a game on Roblox trees, rocks, walls and cars are often meshes that Roblox gives away for games on Roblox; the kit names them by their number and holds no copy of them.", "Trên trang này, các món đồ dùng hình khối tụi mình tự làm cho website. Trong game trên Roblox, cây, đá, tường và xe thường là mesh Roblox tặng để dùng trong game Roblox; bộ kit chỉ gọi chúng bằng số, không giữ bản sao nào.")}</p>
<dialog id="turn" aria-label="${t("The piece, to turn", "Món đồ, xoay được")}"><div class="turn"><canvas width="960" height="640" aria-label="${t("Drag to turn", "Kéo để xoay")}" tabindex="0"></canvas><div><h3></h3><p class="size"></p><p class="words"></p><p class="from">${t("Drag to turn, or use the arrow keys.", "Kéo để xoay, hoặc dùng phím mũi tên.")}</p><form method="dialog"><button class="main">${t("Close", "Đóng")}</button></form></div></div></dialog>
<script type="application/json" id="things">${JSON.stringify({ at: asset("worlds/things/barn.world").replace("barn.world", ""), things, moods: Object.fromEntries(["sea-morning", "storybook", "toy-day", "campfire-evening", "city-sundown", "bright-shop"].map((m) => [m, lists.moods[m]])) }).replace(/</g, "\\u003c")}</script>`,
    });
  },
};

const screens = {
  id: "screens", nav: { en: "Screens", vi: "Màn hình" }, title: { en: "Screens and icons", vi: "Màn hình và icon" },
  say: { en: "The windows a game needs, measured for phone, tablet and monitor: shop, bag, quests, trading, settings and more.", vi: "Những cửa sổ một game cần, đo cho điện thoại, máy tính bảng và màn hình lớn: shop, túi đồ, nhiệm vụ, trao đổi, cài đặt và nhiều thứ khác." },
  body(c) {
    const { t, h, v, lists, facts, pic, lang } = c, windows = lists.parts.filter((p) => p.folder === "Client/Screens"), pictures = facts.screens;
    return wiki(c, {
      wide: Boolean(pictures), picture: "img/six/lucky-fox.webp", alt: t("A night market in neon light", "Chợ đêm dưới ánh đèn neon"),
      intro: `<p>${t("About 65 percent of the players of a normal game sit at an Android phone. So every window is drawn for a small phone first, then for a tablet and a monitor.", "Với một game bình thường, khoảng 65 phần trăm người chơi dùng điện thoại Android. Vì vậy cửa sổ nào cũng được vẽ cho điện thoại nhỏ trước, rồi mới đến máy tính bảng và màn hình lớn.")}${pictures ? ` ${t("Here are the screens of Carry Keep, the first game in work. The words in them are English, as in every game of the kit unless you want something else.", "Dưới đây là màn hình của Carry Keep, game đầu tiên đang làm. Chữ trong game là tiếng Anh, như mọi game của bộ kit, trừ khi bạn muốn khác.")}` : ""}</p>`,
      body: `
${pictures ? pictures.groups.map((g) => `${h(2, g.title[lang], g.id)}<p>${g.say[lang]}</p><div class="shots">${g.pictures.map((p) => `<figure id="${slug(p.file)}">${pic(p.file, p.say[lang])}<figcaption>${p.say[lang]}</figcaption></figure>`).join("")}</div>`).join("\n") : `<p class="note">${t("The look of the screens is being drawn anew right now. So this page shows no pictures: it says what each window does, and what is measured. Your assistant draws them for your game with one command.", "Giao diện màn hình đang được vẽ lại. Vì vậy trang này chưa có hình: nó nói mỗi cửa sổ làm gì và những gì được đo. Trợ lý AI vẽ chúng cho game của bạn bằng một câu lệnh.")}</p>`}
${pictures ? `<p class="note">${t("These screens are drawn for one look, the timber village. They are pictures of the design; nobody has played with them on a real phone yet.", "Bộ màn hình này vẽ cho một phong cách, ngôi làng gỗ. Đây là hình thiết kế, chưa có ai dùng thử trên điện thoại thật.")}</p>` : ""}
${h(2, t(`${windows.length} windows that are ready`, `${windows.length} cửa sổ có sẵn`), "windows")}
<table><tbody>${windows.map((p) => `<tr id="window-${slug(p.id)}" data-find="${esc(p.id)}"><td><b><code>${esc(p.file.split("/").pop().replace(".luau", ""))}</code></b></td><td>${v("parts", p.id, p.say)}</td></tr>`).join("")}</tbody></table>
${h(2, t("What is measured in every window", "Mỗi cửa sổ được đo những gì"), "measured")}
<ul>${[["No word is cut off, also when texts are 40 percent longer, as in German or Russian.", "Không chữ nào bị cắt, kể cả khi chữ dài thêm 40 phần trăm như tiếng Đức hay tiếng Nga."], ["Every button is large enough for a thumb, and none lies under the jump button or the buttons of Roblox.", "Nút nào cũng đủ to cho ngón tay cái, không nút nào nằm dưới nút nhảy hay các nút của Roblox."], ["Words can be read on their ground: light and dark are measured, not guessed.", "Chữ đọc được trên nền: độ sáng tối được đo, không đoán."], ["The other days are drawn too: empty, loading, failed, full, one thing, fifty things, long names.", "Những lúc khác cũng được vẽ: trống, đang tải, lỗi, đầy, chỉ một món, năm mươi món, tên dài."]].map(([en, vi]) => `<li>${t(en, vi)}</li>`).join("")}</ul>
<p>${t("These are the sizes:", "Các cỡ màn hình:")} <code>667 x 375</code>, <code>844 x 390</code>, <code>1024 x 768</code>, <code>1920 x 1080</code>.</p>
${h(2, t("Built from the same parts", "Ghép từ cùng một bộ phận"), "parts")}
<table><tbody>${lists.parts.filter((p) => p.folder === "Client/Interface" || ["client/icons", "client/ui", "icons", "ui"].includes(p.id)).map((p) => `<tr id="part-${slug(p.id)}" data-find="${esc(p.id)}"><td><code>${esc(p.file.split("/").pop().replace(".luau", ""))}</code></td><td>${v("parts", p.id, p.say)}</td></tr>`).join("")}</tbody></table>
<p>${t("What only eyes can judge is whether a window is beautiful. That is why the assistant has to look at the picture before it shows it to you.", "Cửa sổ có đẹp hay không thì chỉ mắt người mới biết. Vì vậy trợ lý AI phải tự nhìn hình trước khi đưa bạn xem.")}</p>`,
    });
  },
};

const GROUPS = { fight: { en: "Fights and magic", vi: "Chiến đấu và phép thuật" }, reward: { en: "Rewards and rounds", vi: "Phần thưởng và ván chơi" }, move: { en: "Moving", vi: "Di chuyển" }, work: { en: "Work and nature", vi: "Làm việc và thiên nhiên" }, place: { en: "Places and weather", vi: "Nơi chốn và thời tiết" } };
const SOUND_GROUPS = { music: { en: "Music", vi: "Nhạc nền" }, ambience: { en: "The sound of a place", vi: "Tiếng của nơi chốn" }, effects: { en: "Effects", vi: "Tiếng hiệu ứng" }, interface: { en: "Buttons and windows", vi: "Nút và cửa sổ" }, voice: { en: "Voice", vi: "Giọng nói" } };
const effects = {
  id: "effects", nav: { en: "Effects and sound", vi: "Hiệu ứng, âm thanh" }, title: { en: "Effects, sounds, motion", vi: "Hiệu ứng, âm thanh, chuyển động" },
  say: { en: "All effects of the kit running in your browser, every sound to listen to, and the motions of figures and pets.", vi: "Mọi hiệu ứng của bộ kit chạy ngay trên trình duyệt, âm thanh nào cũng nghe được, cùng chuyển động của nhân vật và thú cưng." },
  body(c) {
    const { t, h, v, lists, lang, asset, limits = lists.limits } = c;
    const tile = (kind, id, name, words) => `<li id="${kind}-${id}" data-kind="${kind}" data-find="${esc(name)}"><button type="button" data-fx="${kind}/${id}"><canvas width="200" height="125" aria-hidden="true"></canvas><b>${esc(name)}</b></button><p>${words}</p></li>`;
    return wiki(c, {
      wide: true, picture: "img/head/effects.webp", alt: t("The island at night, all lamps lit", "Hòn đảo ban đêm, đèn sáng hết"), scripts: `<script type="module" src="${asset("effects.js")}"></script>`,
      intro: `<p>${t("An action without an answer feels dead. Here is every answer the kit has. Press one: it is drawn in your browser by the same program that draws it for the assistant.", "Hành động mà không có phản hồi thì game thấy chết. Đây là mọi phản hồi mà bộ kit có. Bấm thử: nó được vẽ ngay trong trình duyệt bằng đúng chương trình vẽ cho trợ lý AI.")}</p>`,
      body: `
<div class="fx-stage" id="stage"><div class="fx-screen"><canvas id="film" width="560" height="350" aria-label="${t("The effect, moving", "Hiệu ứng đang chạy")}"></canvas><p id="film-wait" role="status"></p></div><div class="fx-words"><h2 id="fx-name">${esc(v("effects", "explosion name", "Explosion", { raw: true }))}</h2><p id="fx-see"></p><p id="fx-use"></p><div class="keys" id="fx-views"><button type="button" data-day="1" aria-pressed="true">${t("Day", "Ngày")}</button><button type="button" data-day="0" aria-pressed="false">${t("Night", "Đêm")}</button><button type="button" data-view="1" aria-pressed="true">${t("Close", "Gần")}</button><button type="button" data-view="0" aria-pressed="false">${t("As the player sees it", "Như người chơi thấy")}</button></div><button type="button" class="plain" id="fx-ears" aria-pressed="true">${t("Sound", "Âm thanh")}</button></div></div>
${h(2, t(`${lists.effects.length} effects`, `${lists.effects.length} hiệu ứng`), "effects")}
<div id="fx-list">${Object.entries(GROUPS).map(([g, name]) => `<section data-part><h3 id="group-${g}">${name[lang]}</h3><ul class="tiles">${lists.effects.filter((e) => e.group === g).map((e) => tile("effects", e.id, v("effects", `${e.id} name`, e.name, { raw: true }), v("effects", `${e.id} use`, e.use))).join("")}</ul></section>`).join("")}</div>
<p class="note">${t(`Every effect is measured before it comes into the kit: at most ${limits.calls} draw calls, ${limits.particles} particles, and never more than ${limits.flashes} flashes a second. Weak phones get a lighter form, and players can turn effects and shaking down in the settings.`, `Hiệu ứng nào cũng được đo trước khi vào bộ kit: tối đa ${limits.calls} lượt vẽ, ${limits.particles} hạt, và không bao giờ quá ${limits.flashes} lần chớp mỗi giây. Điện thoại yếu dùng bản nhẹ hơn, người chơi có thể giảm hiệu ứng và rung trong phần cài đặt.`)}</p>
${h(2, t(`${lists.sounds.length} sounds`, `${lists.sounds.length} âm thanh`), "sounds")}
<p>${t("These sounds are calculated, not recorded: your browser makes them the moment you press. In a game the kit first takes your own upload, then a free sound from the store of Roblox.", "Những âm thanh này được tính toán ra, không phải thu âm: trình duyệt tạo ra chúng ngay khi bạn bấm. Trong game, bộ kit ưu tiên âm thanh bạn tự tải lên, rồi đến âm thanh miễn phí trong kho của Roblox.")}</p>
<p><button type="button" class="main" id="hush">${t("Silence", "Im lặng")}</button></p>
${Object.entries(SOUND_GROUPS).map(([g, name]) => { const some = lists.sounds.filter((s) => s.group === g); return some.length ? `<section><h3 id="sound-group-${g}">${name[lang]}</h3><ul class="notes">${some.map((s) => `<li id="sound-${s.id}" data-find="${esc(s.id)}"><button type="button" data-sound="${s.id}">${esc(s.id)}</button> <span>${v("effects", `sound ${s.id}`, s.use)}</span></li>`).join("")}</ul></section>` : ""; }).join("")}
${h(2, t(`${lists.motions.length} motions and ${lists.figures.length} pets`, `${lists.motions.length} chuyển động và ${lists.figures.length} thú cưng`), "motions")}
<p>${t("They need no upload and work on every figure.", "Không cần tải gì lên, dùng được cho mọi nhân vật.")}</p>
<ul class="tiles">${lists.motions.map((m) => tile("motions", m.id, m.id.replace(/-/g, " ").replace(/^./, (l) => l.toUpperCase()), v("effects", `motion ${m.id}`, m.use))).join("")}${lists.figures.map((f) => tile("pets", f.id, f.id.replace(/^./, (l) => l.toUpperCase()), "")).join("")}</ul>
<script type="application/json" id="fx-data">${JSON.stringify({ worker: asset("effects-worker.js"), start: "effects/explosion", words: { drawing: t("drawing", "đang vẽ") }, say: Object.fromEntries(lists.effects.map((e) => [e.id, [v("effects", `${e.id} see`, e.see, { raw: true }), v("effects", `${e.id} use`, e.use, { raw: true })]])) }).replace(/</g, "\\u003c")}</script>`,
    });
  },
};

const FOLDERS = [["Server", { en: "On the server", vi: "Trên server" }, { en: "Everything that has a value is decided here: money, things, hits, rounds, saving. Players cannot reach these files.", vi: "Thứ gì có giá trị đều quyết định ở đây: tiền, đồ, đòn đánh, ván chơi, lưu dữ liệu. Người chơi không chạm được vào những file này." }], ["Shared", { en: "For both sides", vi: "Cho cả hai bên" }, { en: "Rules and lists that server and player read alike. They are plain sums, so a test can play them in a moment.", vi: "Luật và danh sách mà server và máy người chơi cùng đọc. Chỉ là phép tính thuần, nên một bài test chơi hết trong nháy mắt." }], ["Client", { en: "On the player's device", vi: "Trên máy người chơi" }, { en: "Camera, sound, effects, motion, input. It shows and asks, it never decides.", vi: "Góc máy, âm thanh, hiệu ứng, chuyển động, điều khiển. Nó chỉ hiển thị và hỏi, không bao giờ quyết định." }], ["Client/Screens", { en: "Windows", vi: "Cửa sổ" }, null], ["Client/Interface", { en: "The parts of windows", vi: "Bộ phận của cửa sổ" }, null], ["Client/Lists", { en: "Lists that the kit writes", vi: "Danh sách do bộ kit ghi ra" }, null]];
const code = {
  id: "code", nav: { en: "The code", vi: "Mã nguồn" }, title: { en: "The code of a game", vi: "Mã nguồn của một game" },
  say: { en: "Every module of the kit: what it does, how it is used, what it gives. How a message travels, and how saving works.", vi: "Từng module của bộ kit: làm gì, dùng thế nào, có những hàm nào. Một tin đi từ người chơi đến server ra sao, và dữ liệu được lưu thế nào." },
  body(c) {
    const { t, h, v, lists, lang, copy, code: at } = c, known = new Set(lists.parts.map((p) => p.id)), sides = { server: "server", client: "client", both: t("both", "cả hai") };
    const part = (p) => `<details class="one module" id="m-${slug(p.id)}" data-kind="${p.side}" data-find="${esc(p.id)}"><summary><code>${esc(p.file.split("/").pop().replace(".luau", ""))}</code> <span>${v("parts", p.id, p.say)}</span></summary>${p.use ? `<pre tabindex="0"><code>${esc(p.use)}</code></pre>` : ""}${p.gives.length ? `<p><b>${t("Functions", "Các hàm")}</b> ${p.gives.map((g) => `<code>${esc(g)}</code>`).join(" ")}</p>` : ""}<p class="from">${p.needs.length ? `${t("needs", "cần")} ${p.needs.map((n) => (known.has(n) ? `<a href="#m-${slug(n)}">${esc(n)}</a>` : esc(n))).join(", ")}. ` : ""}${t(`${p.lines} lines`, `${p.lines} dòng`)}, <a href="${at(p.file)}">${t("read the file", "đọc file")}</a></p></details>`;
    return wiki(c, {
      picture: "img/six/orbit-garden.webp", alt: t("A white room in a space station with a tree in the middle", "Căn phòng trắng trên trạm vũ trụ, giữa phòng có một cái cây"),
      intro: `<p>${t("You do not have to read this. Your assistant does. It is here because a game should not hold code that nobody can look at.", "Bạn không cần đọc trang này. Trợ lý AI của bạn đọc. Nó có ở đây vì trong game không nên có đoạn mã nào mà không ai xem được.")}</p>`,
      body: `
${h(2, t("Who decides?", "Ai quyết định?"), "who")}
<p>${t("Whatever others can see, whatever is saved and whatever has a value is decided on the server. The device of the player sends a wish and shows the answer. So a cheater who can send anything still gets nothing.", "Thứ gì người khác nhìn thấy, thứ gì được lưu, thứ gì có giá trị đều do server quyết định. Máy người chơi chỉ gửi yêu cầu rồi hiển thị câu trả lời. Vì vậy kẻ gian lận gửi gì cũng được, nhưng chẳng lấy được gì.")}</p>
${h(2, t("How a message travels", "Một tin đi như thế nào"), "message")}
<ol class="travel"><li><b>${t("A press", "Một cú bấm")}</b> ${t("The player presses Buy. The device sends only the name of the thing, never the price.", "Người chơi bấm Mua. Máy chỉ gửi tên món đồ, không bao giờ gửi giá.")}</li><li><b>${t("The gate", "Cửa kiểm soát")}</b> ${t("Net knows every message with its kind and its limit. A wrong kind, a number that is none, or the hundredth press in a second stays outside.", "Net biết mọi loại tin, kiểu dữ liệu và giới hạn của nó. Sai kiểu, số không phải số, hay cú bấm thứ một trăm trong một giây đều bị chặn lại.")}</li><li><b>${t("The question", "Câu hỏi")}</b> ${t("The service asks what no list can know: may this player do this now? Are they near the stall, have they the coins?", "Service hỏi điều mà không danh sách nào biết: người này có được làm việc này ngay lúc này không? Có đứng gần quầy không, có đủ xu không?")}</li><li><b>${t("The change", "Thay đổi")}</b> ${t("Taking the coins and giving the thing happen in one step. They cannot be cut apart.", "Trừ xu và trao đồ diễn ra trong một bước. Không thể bị tách đôi.")}</li><li><b>${t("The answer", "Câu trả lời")}</b> ${t("The device gets its new state and plays sound and effect.", "Máy nhận trạng thái mới, rồi phát âm thanh và hiệu ứng.")}</li></ol>
${h(2, t("How saving works", "Lưu dữ liệu thế nào"), "saving")}
<ul><li>${t("One file does the saving, nothing else touches the store. So nothing is lost and nothing is doubled.", "Chỉ một file lo việc lưu, không chỗ nào khác chạm vào kho dữ liệu. Vì vậy không mất gì và không bị nhân đôi.")}</li><li>${t("When a save cannot be read, the player does not start with zero. They are sent away with a friendly sentence, so that nothing is written over their things.", "Khi không đọc được dữ liệu, người chơi không bị đưa về số 0. Họ được mời ra kèm một câu lịch sự, để không gì ghi đè lên đồ của họ.")}</li><li>${t("A new field reaches old saves by itself. A test player with an old save plays before every release.", "Trường mới tự có trong dữ liệu cũ. Trước mỗi lần phát hành, một người chơi thử với dữ liệu cũ sẽ chơi trước.")}</li></ul>
${copy(`local ok, say = PlayerData.update(player, function(data)
	if data.coins < 30 then
		return false, "You need 30 coins."
	end
	data.coins -= 30
	data.rod = "ash"
end)`)}
${h(2, t(`All ${lists.parts.length} modules`, `Tất cả ${lists.parts.length} module`), "modules")}
<div class="sift" data-list="modules-list"><input type="search" placeholder="${t("shop, rounds, camera", "shop, ván chơi, góc máy")}" aria-label="${t("Search the modules", "Tìm module")}"><div class="keys">${Object.entries(sides).map(([k, n]) => `<button type="button" data-kind="${k}" aria-pressed="false">${n}</button>`).join("")}</div><p role="status"></p></div>
<div id="modules-list">${FOLDERS.map(([folder, name, say]) => { const some = lists.parts.filter((p) => p.folder === folder); return some.length ? `<section data-part>${h(3, name[lang], `folder-${slug(folder)}`)}${say ? `<p>${say[lang]}</p>` : ""}${some.map(part).join("\n")}</section>` : ""; }).join("\n")}</div>
${h(2, t("Not in the kit", "Bộ kit chưa có"), "not")}
<p>${t("Vehicles that players drive, endless dug-out worlds, and boats with physics. The assistant says so before it begins and offers the nearest thing that is ready.", "Xe cho người chơi tự lái, thế giới đào bới vô tận, và thuyền có vật lý. Trợ lý AI sẽ nói trước khi bắt đầu và đề nghị thứ gần nhất đã có sẵn.")}</p>
<p>${t("Four libraries of others are inside, each as one readable file: ProfileStore, Trove, Signal and spr.", "Bên trong có bốn thư viện của người khác, mỗi cái là một file đọc được: ProfileStore, Trove, Signal và spr.")} <a href="${c.href("about")}#credits">${t("Credits", "Ghi công")}</a></p>`,
    });
  },
};
export const pages = [games, keep, world, screens, effects, code];
