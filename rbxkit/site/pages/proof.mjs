// Checks, Test players, Studio and cloud, Release, Rules of the platform.
import { esc, slug, wiki } from "../shell.mjs";
import { facts } from "./begin.mjs";
import { calendar, doors, faults, KEEP, way } from "./_shows.mjs";

const CHECK_GROUPS = { Code: "Mã nguồn", Safety: "An toàn", "The place": "File game", Looks: "Vẻ ngoài", Phone: "Điện thoại", "Rules of Roblox": "Luật của Roblox", English: "Tiếng Anh", Cards: "Thẻ thiết kế" };
const checks = {
  id: "checks", nav: { en: "Checks", vi: "Kiểm tra" }, title: { en: "Checks before “done”", vi: "Kiểm tra trước khi nói “xong”" },
  say: { en: "Every message of the check with what it means and how it is repaired: code, safety, place, looks, phone, rules of Roblox, English.", vi: "Từng thông báo khi kiểm tra: nghĩa là gì và sửa thế nào. Mã nguồn, an toàn, file game, vẻ ngoài, điện thoại, luật của Roblox, tiếng Anh." },
  body(c) {
    const { t, h, v, lists, lang, copy } = c, rows = lists.checks.reduce((n, g) => n + g.rows.length, 0), title = (g) => t(g.title, CHECK_GROUPS[g.title] ?? g.title);
    return wiki(c, {
      picture: "img/head/checks.webp", alt: t("The quay early in the morning, barrels and nets are ready", "Cầu cảng lúc sáng sớm, thùng và lưới đã sẵn sàng"),
      intro: `<p>${t(`The assistant may not say “done” before the check says so. It looks for ${rows} kinds of faults in a few seconds, and names file, line and repair.`, `Trợ lý AI không được nói “xong” khi chưa kiểm tra xong. Phần kiểm tra tìm ${rows} loại lỗi trong vài giây, chỉ rõ file, dòng và cách sửa.`)}</p>`,
      body: `
${h(2, t("Find the faults", "Tìm lỗi"), "try")}
<p>${t("Eighteen lines that save the gems of a player. They run, and six things are wrong with them. Press a marked line to read what the check says.", "Mười tám dòng lưu ngọc của người chơi. Chạy được, nhưng sai sáu chỗ. Bấm vào dòng được đánh dấu để đọc thông báo của phần kiểm tra.")}</p>
${faults(c)}
${h(2, t("Four answers", "Bốn câu trả lời"), "answers")}
<table><tbody><tr><td><code>ok</code></td><td>${t("Looked at, nothing found.", "Đã xem, không thấy lỗi.")}</td></tr><tr><td><code>bad</code></td><td>${t("Repair it. The game is not good before.", "Phải sửa. Chưa sửa thì game chưa ổn.")}</td></tr><tr><td><code>look</code></td><td>${t("It may be meant so. Look at it once, then repair it or say why it is right.", "Có thể là cố ý. Xem lại một lần, rồi sửa hoặc nói vì sao như vậy là đúng.")}</td></tr><tr><td><code>skipped</code></td><td>${t("It did not run. Skipped never counts as passed.", "Phần này chưa chạy. Bỏ qua không bao giờ được tính là đạt.")}</td></tr></tbody></table>
<p>${t("What no program can see: whether the game is fun, whether it is beautiful, whether its rule is fair, how fast it runs on a real phone.", "Điều không chương trình nào thấy được: game có vui không, có đẹp không, luật có công bằng không, chạy trên điện thoại thật nhanh đến đâu.")}</p>
${h(2, t("For your own game, also without the kit", "Cho game của bạn, dù không làm bằng bộ kit"), "own")}
<p>${t("You have a game made in Studio? Save it as a file and tell your assistant:", "Bạn đã có game làm trong Studio? Lưu thành file rồi nói với trợ lý AI:")}</p>
${copy(t("Check my game with RBXKit: my-game.rbxl. It is my own.", "Dùng RBXKit kiểm tra game của mình: my-game.rbxl. Đây là game mình tự làm."))}
${h(2, t("Every message and its repair", "Từng thông báo và cách sửa"), "messages")}
<div class="sift" data-list="checks-list"><input type="search" placeholder="${t("a word out of the message", "một từ trong thông báo")}" aria-label="${t("Search the messages", "Tìm thông báo")}"><div class="keys">${lists.checks.map((g) => `<button type="button" data-kind="${slug(g.title)}" aria-pressed="false">${title(g)}</button>`).join("")}</div><p role="status"></p></div>
<div id="checks-list">${lists.checks.map((g) => `<section data-part>${h(3, title(g), slug(g.title))}${g.rows.map((r) => `<details class="one" id="c-${slug(r.id)}" data-kind="${slug(g.title)}" data-find="${esc(r.id)}"><summary><code>${esc(r.id)}</code> ${v("checks", `${r.id} means`, r.means)}</summary><p><b>${t("Repair", "Cách sửa")}</b> ${v("checks", `${r.id} repair`, r.repair)}</p></details>`).join("\n")}</section>`).join("\n")}</div>`,
    });
  },
};

const players = {
  id: "players", nav: { en: "Test players", vi: "Người chơi thử" }, title: { en: "Test players", vi: "Người chơi thử" },
  say: { en: "Who plays your game before other people do, what a real report looks like, and what test players cannot tell you.", vi: "Ai chơi game của bạn trước mọi người, một báo cáo thật trông thế nào, và điều gì người chơi thử không nói được cho bạn." },
  body(c) {
    const { t, h, v, lists, facts: f, href } = c, visit = f.visit, clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`, gap = visit.rows.find((r) => r.kind === "gap"), device = { phone: t("on a phone", "chơi trên điện thoại"), desktop: t("on a computer", "chơi trên máy tính") };
    return wiki(c, {
      picture: "img/head/players.webp", alt: t("Three people stand on the quay between the stalls", "Ba người đứng trên cầu cảng giữa mấy quầy hàng"),
      intro: `<p>${t("They are programs, not people. They really walk, press, buy and leave in a running game, with a clock beside them. They find what is broken or unclear. They do not know what is fun: for that you need friends.", "Họ là chương trình, không phải người. Họ thật sự đi lại, bấm nút, mua đồ rồi rời game, bên cạnh có đồng hồ. Họ tìm ra chỗ hỏng và chỗ khó hiểu. Họ không biết thế nào là vui: việc đó phải nhờ bạn bè.")}</p>`,
      body: `
${h(2, t("Who they are", "Họ là ai"), "who")}
<ul class="cast">${lists.players.map((p) => `<li id="player-${p.id}" data-find="${esc(p.name)}"><h3>${esc(p.name)}${p.age && p.id !== "newcomer" ? `, ${p.age}` : ""}</h3><p class="from">${v("days", `player ${p.id} title`, p.title)}, ${device[p.device] ?? ""}</p><p>${v("days", `player ${p.id} who`, p.who)}</p></li>`).join("")}</ul>
<p>${t("Besides them, thirty come at once, and one leaves and comes back with an old save.", "Ngoài ra còn có ba mươi người vào cùng lúc, và một người rời game rồi quay lại với dữ liệu cũ.")}</p>
${h(2, t("A real report", "Một báo cáo thật"), "report")}
<p>${t(`On 23 December 2026 six newcomers walked the island of the start page. This is number ${visit.number}, seen from above. The line is the way, the dots are where they stopped.`, `Ngày 23/12/2026, sáu người chơi mới đã đi quanh hòn đảo ở trang đầu. Đây là người số ${visit.number}, nhìn từ trên xuống. Đường kẻ là lối đi, chấm tròn là chỗ họ dừng.`)}</p>
${way(c, visit)}
<table><tbody>${visit.rows.map((r) => `<tr${r.kind === "gap" ? ' class="fault"' : ""}><td><b>${clock(r.time)}</b></td><td>${({ start: t("They stand on the dock.", "Đứng trên bến."), coin: t(`Coin number ${r.n}.`, `Đồng xu thứ ${r.n}.`), gap: t(`Nothing new until ${clock(r.to ?? 0)}: ${Math.round(r.seconds ?? 0)} seconds.`, `Không có gì mới cho đến ${clock(r.to ?? 0)}: ${Math.round(r.seconds ?? 0)} giây.`), end: t("The visit ends.", "Lượt chơi kết thúc.") })[r.kind]}</td></tr>`).join("")}</tbody></table>
<p>${t(`More than 60 seconds without anything new is a fault. Here it is ${Math.round(gap?.seconds ?? 0)}. A second fault from the same day: the mark for the lighthouse points to a place one of the six could not reach. In a real game both are repaired before you see it. We leave them here so that you see what such a report finds.`, `Quá 60 giây không có gì mới là lỗi. Ở đây là ${Math.round(gap?.seconds ?? 0)} giây. Lỗi thứ hai cùng ngày: dấu chỉ hải đăng dẫn đến một chỗ mà một trong sáu người không tới được. Trong game thật, cả hai lỗi sẽ được sửa trước khi bạn thấy. Tụi mình để nguyên ở đây để bạn biết báo cáo tìm ra những gì.`)}</p>
${h(2, t("The first minutes, by the clock", "Những phút đầu, theo đồng hồ"), "clock")}
<table><thead><tr><th>${t("Until", "Trước")}</th><th>${t("Good", "Tốt")}</th><th>${t("When not", "Nếu không")}</th></tr></thead><tbody>
<tr><td>${t("second 10", "giây 10")}</td><td>${t("the newcomer moves towards something", "người chơi mới đi về phía thứ gì đó")}</td><td>${t("turn the start, add one arrow", "xoay lại chỗ xuất phát, thêm một mũi tên")}</td></tr>
<tr><td>${t("second 30", "giây 30")}</td><td>${t("the first reward", "phần thưởng đầu tiên")}</td><td>${t("move it nearer", "đặt nó lại gần hơn")}</td></tr>
<tr><td>${t("minute 1", "phút 1")}</td><td>${t("the first choice or purchase", "lựa chọn hoặc món mua đầu tiên")}</td><td>${t("make it cheaper", "giảm giá xuống")}</td></tr>
<tr><td>${t("always", "luôn luôn")}</td><td>${t("something new within 60 seconds", "cứ 60 giây lại có gì đó mới")}</td><td>${t("something small in between, a second goal in view", "thêm thứ nho nhỏ ở giữa, một mục tiêu thứ hai trong tầm mắt")}</td></tr></tbody></table>
${h(2, t("The cheater", "Kẻ gian lận"), "cheater")}
<p>${t("Zed does not play. He sends every message of the game with every value: prices of minus one, things he does not own, a hundred presses in a second. When he gets anything by it, the game is not finished.", "Zed không chơi. Zed gửi mọi loại tin của game với đủ thứ giá trị: giá âm một, món đồ không phải của mình, một trăm cú bấm trong một giây. Nếu Zed kiếm được gì từ đó thì game chưa xong.")}</p>
${h(2, t("Only people can say this", "Chỉ con người mới nói được"), "people")}
<ul><li>${t("whether it is fun", "game có vui không")}</li><li>${t("how it feels in the hand, and how it sounds", "cầm máy chơi thấy thế nào, nghe ra sao")}</li><li>${t("how it runs on a real phone", "chạy trên điện thoại thật thế nào")}</li><li>${t("a purchase with real Robux", "mua thật bằng Robux")}</li></ul>
<p>${t("So before a release one person plays it beside you, and you do not help.", "Vì vậy trước khi phát hành, phải có một người ngồi chơi cạnh bạn, và bạn không được nhắc.")} <a href="${href("release")}">${t("Release", "Phát hành")}</a></p>`,
    });
  },
};

const EFFECT = { reads: ["only reads", "chỉ đọc"], computer: ["writes a file on your computer", "ghi file trên máy bạn"], window: ["changes the window", "đổi cửa sổ"], plays: ["starts or stops playing", "bắt đầu hoặc dừng chơi thử"], place: ["changes the place", "sửa file game"], careful: ["can destroy work", "có thể làm mất công sức"], account: ["lands on your account", "đưa vào tài khoản của bạn"], rights: ["changes rights", "đổi quyền"], outside: ["sends text to Roblox", "gửi chữ đến Roblox"] };
const studio = {
  id: "studio", nav: { en: "Studio and cloud", vi: "Studio và cloud" }, title: { en: "Studio and cloud", vi: "Studio và cloud" },
  say: { en: "How the assistant connects to Roblox Studio, what each tool may do, and the road without Studio with a key.", vi: "Trợ lý AI nối với Roblox Studio thế nào, từng công cụ được làm gì, và cách đi không cần Studio bằng API key." },
  body(c) {
    const { t, h, v, lists, out } = c, L = c.lang === "vi" ? 1 : 0;
    return wiki(c, {
      picture: "img/head/studio.webp", alt: t("The noodle stall on the jetty at night", "Quầy mì trên cầu tàu ban đêm"),
      intro: `<p>${t("With Studio you play the real game. Without it a key sends the game to Roblox. Both roads use the same files.", "Có Studio thì bạn chơi được game thật. Không có Studio thì dùng API key để gửi game lên Roblox. Hai cách dùng chung một bộ file.")}</p>`,
      body: `
${h(2, t("With Studio: one switch", "Có Studio: một công tắc"), "switch")}
<p>${t("Studio has a door for assistants. At first it is locked. You unlock it once and can lock it again with the same switch.", "Studio có một cánh cửa dành cho trợ lý AI. Lúc đầu nó khóa. Bạn mở một lần, và khóa lại cũng bằng công tắc đó.")}</p>
<ol><li>${t("In Studio, with a place open, find the window <b>Assistant</b>.", "Trong Studio, khi đang mở một place, tìm cửa sổ <b>Assistant</b> (Trợ lý).")}</li><li>${t("Click the three dots in it, then <b>Manage MCP Servers</b>.", "Bấm dấu ba chấm, rồi chọn <b>Manage MCP Servers</b> (Quản lý máy chủ MCP).")}</li><li>${t("Turn on <b>Enable Studio as MCP server</b>.", "Bật <b>Enable Studio as MCP server</b> (Kích hoạt Studio làm máy chủ MCP).")}</li><li>${t("Under <b>Quick connect</b> turn on the name of your assistant. A green dot means connected.", "Ở mục <b>Quick connect</b> (Kết nối nhanh), bật tên trợ lý AI của bạn. Chấm xanh nghĩa là đã nối.")}</li></ol>
<p class="note">${t("Programs on this computer can then see and change every place that your account opens in Studio. Studio works with the real saved data of a published game. So tests belong into a second, private game.", "Từ lúc đó, chương trình trên máy này có thể xem và sửa mọi place mà tài khoản của bạn mở trong Studio. Studio dùng dữ liệu thật của game đã phát hành. Vì vậy hãy thử nghiệm trong một game riêng tư thứ hai.")}</p>
<p>${t("The makers of the kit had no real Studio to try this with. The names of the buttons come from the official pages and from a recorded list. When your screen looks different, your screen is right.", "Nhóm làm bộ kit chưa có Studio thật để thử phần này. Tên các nút lấy từ trang chính thức và một danh sách ghi lại. Nếu màn hình của bạn khác, hãy tin màn hình của bạn.")}</p>
${h(2, t("The files are the truth", "File trên máy mới là bản gốc"), "truth")}
<p>${t("What you move in Studio by hand does not come back into the files. If you like it, say what and where, and the assistant writes it down. Live work sends only code; a change of the world needs a new make.", "Thứ bạn kéo bằng tay trong Studio không tự quay về file. Nếu ưng, hãy nói món gì, ở đâu, trợ lý AI sẽ ghi lại. Chế độ trực tiếp chỉ gửi code; muốn đổi thế giới thì phải dựng lại.")}</p>
${h(2, t(`The ${lists.studio.length} tools of Studio`, `${lists.studio.length} công cụ của Studio`), "tools")}
<p>${t(`Recorded on ${lists.studioState}. They belong to Roblox and can change; the assistant asks for the live list each time.`, `Ghi lại ngày ${lists.studioState.split("-").reverse().join("/")}. Đây là công cụ của Roblox và có thể thay đổi; trợ lý AI luôn hỏi danh sách hiện tại.`)}</p>
<div class="sift" data-list="tools-list"><input type="search" placeholder="script, play, asset" aria-label="${t("Search the tools", "Tìm công cụ")}"><div class="keys">${Object.entries(EFFECT).filter(([k]) => lists.studio.some((s) => s.effect === k)).map(([k, w]) => `<button type="button" data-kind="${k}" aria-pressed="false">${w[L]}</button>`).join("")}</div><p role="status"></p></div>
<table id="tools-list"><tbody>${lists.studio.map((s) => `<tr id="tool-${slug(s.name)}" data-kind="${s.effect}" data-find="${esc(s.name)}"><td><code>${esc(s.name)}</code></td><td>${v("studio", s.name, s.does)}</td><td class="from">${(EFFECT[s.effect] ?? [s.effect, s.effect])[L]}</td></tr>`).join("\n")}</tbody></table>
${h(2, t("Without Studio: a key", "Không có Studio: dùng API key"), "key")}
<p>${t("A key is a kind of password for programs. It can only do what was ticked when it was made, and only for the one game you choose.", "API key là một loại mật khẩu cho chương trình. Nó chỉ làm được những gì đã tích chọn lúc tạo, và chỉ cho đúng một game bạn chọn.")}</p>
<ol><li>${t("The assistant opens the form with the right boxes ticked. You read them.", "Trợ lý AI mở biểu mẫu với các ô cần thiết đã tích sẵn. Bạn đọc lại.")}</li><li>${t("You choose only your private test game.", "Bạn chỉ chọn game thử riêng tư của mình.")}</li><li>${t("You copy the key into the file that lies open, save it and say “done”. Never into the chat.", "Bạn chép key vào file đang mở sẵn, lưu lại rồi nói “xong”. Đừng bao giờ dán vào khung chat.")}</li></ol>
<p>${t("Then the real engine of Roblox can load the place and say whether it accepts the code. It cannot say whether the game is fun: in the cloud nothing falls, and there is no player.", "Sau đó engine thật của Roblox nạp game và cho biết có chấp nhận code không. Nó không nói được game có vui không: trên cloud không có gì rơi, cũng không có người chơi.")}</p>
${h(2, t("The small programs", "Các chương trình nhỏ"), "programs")}
<p>${t("The kit loads them from their own pages after you said yes, and compares the checksums. The last three are asked for one by one.", "Bộ kit tải chúng từ trang gốc sau khi bạn đồng ý, và so mã kiểm tra. Ba cái cuối sẽ hỏi riêng từng cái.")}</p>
<table><tbody>${lists.tools.map((x) => `<tr id="program-${x.id}" data-find="${esc(x.title)}"><td><b>${x.home ? out(x.home, esc(x.title)) : esc(x.title)}</b> <small>${esc(x.version)}</small></td><td>${v("studio", `tool ${x.id}`, x.does)}</td><td class="from">${esc(x.licence)}</td></tr>`).join("")}</tbody></table>`,
    });
  },
};

const release = {
  id: "release", nav: { en: "Release", vi: "Phát hành" }, title: { en: "Release, store page, and after", vi: "Phát hành, trang giới thiệu, và sau đó" },
  say: { en: "The way from a finished game to its first players: private test, one friend, the page, the question about content, the first weeks.", vi: "Từ game đã xong đến những người chơi đầu tiên: thử riêng tư, một người bạn, trang giới thiệu, câu hỏi về nội dung, những tuần đầu." },
  body(c) {
    const { t, h, href } = c;
    return wiki(c, {
      picture: "img/head/release.webp", alt: t("The lighthouse at dusk, its light goes round", "Ngọn hải đăng lúc chạng vạng, đèn đang quay"),
      intro: `<p>${t("The assistant saves, checks and prepares every text. You make the age check, answer the question about content, and open the game. The kit has no command that opens a game and none that spends Robux.", "Trợ lý AI lưu, kiểm tra và chuẩn bị mọi đoạn chữ. Bạn xác minh tuổi, trả lời câu hỏi về nội dung và mở game. Bộ kit không có lệnh nào mở game, cũng không có lệnh nào tiêu Robux.")}</p>`,
      body: `
${h(2, t("Four words that are mixed up", "Bốn từ hay bị lẫn"), "words")}
<table><thead><tr><th>${t("Word", "Từ")}</th><th>${t("What it means", "Nghĩa là")}</th><th>${t("Who can play", "Ai chơi được")}</th></tr></thead><tbody>
<tr><td><b>${t("save", "lưu (save)")}</b></td><td>${t("A version lies on Roblox.", "Một phiên bản nằm trên Roblox.")}</td><td>${t("nobody", "không ai")}</td></tr>
<tr><td><b>${t("publish", "xuất bản (publish)")}</b></td><td>${t("A version can be played.", "Một phiên bản chơi được.")}</td><td>${t("as long as the game is private: you, editors, invited testers", "khi game còn riêng tư: bạn, người có quyền sửa, người được mời thử")}</td></tr>
<tr><td><b>${t("release", "phát hành (release)")}</b></td><td>${t("You let others in.", "Bạn mở cửa cho người khác.")}</td><td>${t("age-checked players of 16 and older, and trusted friends", "người chơi từ 16 tuổi đã xác minh tuổi, và bạn bè tin cậy")}</td></tr>
<tr><td><b>${t("all ages", "mọi lứa tuổi (all ages)")}</b></td><td>${t("A second gate, later.", "Cánh cửa thứ hai, để sau.")}</td><td>${t("also players below 16", "cả người chơi dưới 16 tuổi")}</td></tr></tbody></table>
${h(2, t("Who gets in?", "Ai vào được?"), "doors")}
${doors(c)}
<p class="from">${t("The page of Roblox also names trusted friends: they may play from the release on.", "Trang của Roblox còn nhắc đến bạn bè tin cậy: họ được chơi ngay từ lúc phát hành.")}</p>
${h(2, t("The way, in the order that saves work", "Thứ tự làm để đỡ tốn công"), "way")}
<ol>
<li>${t(`The account, on the first day. The age check can take weeks. <a href="${href("account")}">Your account</a>`, `Tài khoản, ngay ngày đầu. Xác minh tuổi có thể mất vài tuần. <a href="${href("account")}">Tài khoản của bạn</a>`)}</li>
<li>${t("A private test game. You play it on your own phone. Leave, come back: is everything there?", "Một game thử riêng tư. Bạn chơi trên điện thoại của mình. Thoát ra, vào lại: còn đủ mọi thứ không?")}</li>
<li>${t("One friend beside you, and you stay silent. Repair the three places where the hand stops.", "Một người bạn ngồi cạnh, còn bạn im lặng. Sửa ba chỗ mà tay họ khựng lại.")}</li>
<li>${t("The page: name, text, icon, pictures.", "Trang giới thiệu: tên, chữ, icon, hình.")}</li>
<li>${t("Ten questions about safety. They come from the reasons for which games disappeared in 2026.", "Mười câu hỏi về an toàn, rút ra từ lý do nhiều game biến mất trong năm 2026.")}</li>
<li>${t("The last gate: it checks, plays, keeps a copy, shows what changes, and waits for one yes that belongs to exactly this file.", "Cửa cuối: kiểm tra, chơi thử, giữ một bản sao, cho xem những gì thay đổi, rồi chờ một câu đồng ý cho đúng file này.")}</li>
<li>${t("You open the game and answer the question about content, for the strongest thing a player can meet.", "Bạn mở game và trả lời câu hỏi về nội dung, tính theo thứ mạnh nhất mà người chơi có thể gặp.")}</li>
<li>${t("For the first two days keep it out of the recommendations. So friends meet the first faults, not the home page. This is our advice, not a rule.", "Hai ngày đầu đừng cho game vào mục đề xuất. Như vậy bạn bè gặp lỗi đầu tiên, chứ không phải trang chủ. Đây là lời khuyên của tụi mình, không phải luật.")}</li>
<li>${t("In the first hour play it once yourself: buy the cheapest thing, leave, come back.", "Trong giờ đầu tiên, tự chơi một lượt: mua món rẻ nhất, thoát ra, vào lại.")}</li></ol>
${h(2, t("The store page", "Trang giới thiệu game"), "store-page")}
<p>${t("One question stands behind everything: would somebody who saw only this be disappointed after one minute? A true, plain page beats a loud one.", "Đằng sau mọi thứ là một câu hỏi: ai chỉ xem trang này rồi vào chơi, sau một phút có thất vọng không? Trang thật và giản dị tốt hơn trang ồn ào.")}</p>
<ul><li>${t("<b>Name:</b> two to four words that say what one does or where one is. Easy to say to a friend. No names of other games, no promises of Robux.", "<b>Tên:</b> hai đến bốn từ, nói người chơi làm gì hoặc đang ở đâu. Dễ đọc cho bạn bè nghe. Không dùng tên game khác, không hứa Robux.")}</li><li>${t("<b>Text:</b> the first sentence says what one does. Only the first 160 characters are shown in search and on phones.", "<b>Chữ:</b> câu đầu nói người chơi làm gì. Trong kết quả tìm kiếm và trên điện thoại chỉ hiện 160 ký tự đầu.")}</li><li>${t("<b>Icon:</b> one face, large, with the thing of the game, on a calm ground.", "<b>Icon:</b> một khuôn mặt, thật to, cầm món đồ của game, trên nền êm.")}</li><li>${t("<b>Pictures:</b> the place, the action, the reward, playing together. The kit takes them out of the game itself.", "<b>Hình:</b> nơi chốn, hành động, phần thưởng, chơi cùng nhau. Bộ kit chụp thẳng từ trong game.")}</li></ul>
${facts(c, Object.keys(c.lists.rules).filter((id) => ["page.text-characters", "page.text-first", "page.pictures-most", "page.name-no-repeat", "page.no-gifts"].includes(id)))}
${h(2, t("The first weeks", "Những tuần đầu"), "after")}
<table><tbody><tr><td><b>${t("Day 1 and 2", "Ngày 1 và 2")}</b></td><td>${t("You are in the game, greet people, ask two questions. The assistant reads the errors and repairs.", "Bạn ở trong game, chào mọi người, hỏi hai câu. Trợ lý AI đọc lỗi rồi sửa.")}</td></tr><tr><td><b>${t("Day 3", "Ngày 3")}</b></td><td>${t("Let the home page in when 20 strangers played without a bad fault.", "Cho game lên trang chủ khi đã có 20 người lạ chơi mà không gặp lỗi nặng.")}</td></tr><tr><td><b>${t("Day 7", "Ngày 7")}</b></td><td>${t("Read the numbers for the first time. Below 100 new players it is too early, and the kit says so.", "Đọc số liệu lần đầu. Dưới 100 người chơi mới thì còn quá sớm, bộ kit sẽ nói thẳng như vậy.")}</td></tr><tr><td><b>${t("Day 14", "Ngày 14")}</b></td><td>${t("One change, written down. Two changes at once teach nothing.", "Một thay đổi, ghi lại. Đổi hai thứ cùng lúc thì chẳng học được gì.")}</td></tr></tbody></table>
<p>${t("In an open report about the most played games 10.3 percent come back the next day in the middle game. These are winners. Do not measure your first game with the old rule that 20 percent is good.", "Trong một báo cáo mở về những game đông người nhất, game ở giữa bảng có 10,3 phần trăm người chơi quay lại hôm sau. Đó đã là những game thắng cuộc. Đừng đo game đầu tay của bạn bằng câu cũ “20 phần trăm mới là tốt”.")} <a href="${href("rules#about-numbers")}">${t("The numbers with their pages", "Các con số kèm trang gốc")}</a></p>
${h(2, t("When a game disappears", "Khi game biến mất"), "gone")}
<ol><li>${t("Do not make a new account and do not upload the same game again.", "Đừng lập tài khoản mới, đừng tải lại y nguyên game đó.")}</li><li>${t("Read the reason word for word and look for exactly this thing in the game.", "Đọc lý do từng chữ một, rồi tìm đúng thứ đó trong game.")}</li><li>${t("Take it out in the files. A copy of every version lies on your computer.", "Bỏ nó ra khỏi file. Bản sao của mọi phiên bản đều nằm trên máy bạn.")}</li><li>${t("Write the appeal in full sentences: what the feature does and what was changed.", "Viết đơn khiếu nại bằng câu đầy đủ: tính năng đó làm gì và đã đổi những gì.")}</li></ol>`,
    });
  },
};

const HEADS = { account: ["Account", "Tài khoản"], release: ["Release", "Phát hành"], rating: ["Age rating", "Phân loại độ tuổi"], page: ["Store page", "Trang giới thiệu"], found: ["Being found", "Để được tìm thấy"], numbers: ["Numbers", "Con số"], money: ["Money", "Tiền"], shop: ["Shop", "Shop"], chance: ["Chance", "May rủi"], badge: ["Badges", "Badge"], store: ["Store", "Kho đồ"], group: ["Groups", "Group"], ai: ["Made with AI", "Làm bằng AI"], upload: ["Uploads", "Tải lên"], cloud: ["Cloud", "Cloud"], key: ["Keys", "API key"], studio: ["Studio", "Studio"], data: ["Saving", "Lưu dữ liệu"], memory: ["Memory", "Bộ nhớ"], speed: ["Speed", "Tốc độ"], net: ["Messages", "Truyền tin"], text: ["Text of players", "Chữ người chơi viết"], services: ["Services", "Dịch vụ"], date: ["Dates to come", "Ngày sắp tới"], vietnam: ["Vietnam", "Việt Nam"] };
const rules = {
  id: "rules", nav: { en: "Rules of Roblox", vi: "Luật của Roblox" }, title: { en: "Rules and limits of Roblox", vi: "Luật và giới hạn của Roblox" },
  say: { en: "Every dated fact the kit relies on: fees, ages, limits, dates to come. Each with how sure it is and a link to its page.", vi: "Mọi thông tin có ghi ngày mà bộ kit dựa vào: phí, tuổi, giới hạn, ngày sắp tới. Mỗi dòng ghi rõ chắc đến đâu và có đường dẫn đến trang gốc." },
  body(c) {
    const { t, h, v, lists, lang } = c, L = lang === "vi" ? 1 : 0, heads = [...new Set(Object.keys(lists.rules).map((id) => id.split(".")[0]))].sort((a, b) => Object.keys(HEADS).indexOf(a) - Object.keys(HEADS).indexOf(b)), day = lang === "vi" ? lists.rulesRead.split("-").reverse().join("/") : lists.rulesRead;
    return wiki(c, {
      picture: "img/keep/3.webp", alt: t(...KEEP[3]),
      intro: `<p>${t(`${Object.keys(lists.rules).length} facts, read on ${day}. Rules change. The page of Roblox counts, not this one: open the link before you rely on a line.`, `${Object.keys(lists.rules).length} thông tin, đọc ngày ${day}. Luật có thể đổi. Trang của Roblox mới tính, không phải trang này: hãy mở đường dẫn trước khi tin vào một dòng.`)}</p>`,
      body: `
${h(2, t("How sure is it?", "Chắc đến đâu?"), "sure")}
<table><tbody>${Object.entries(lists.sure).map(([k, text]) => `<tr><td><b class="sure ${k}">${{ official: t("official", "chính thức"), announced: t("said by Roblox staff", "nhân viên Roblox nói"), compare: t("help page, compare it", "trang trợ giúp, hãy tự đối chiếu"), data: t("independent data", "số liệu độc lập"), tried: t("tried by us", "tụi mình đã thử"), reported: t("only reported", "chỉ là lời kể lại") }[k]}</b></td><td>${v("rules", `sure ${k}`, text)}</td></tr>`).join("")}</tbody></table>
${h(2, t("Dates that change something", "Những ngày sẽ có thay đổi"), "dates")}
${calendar(c)}
${h(2, t("All facts", "Tất cả thông tin"), "facts")}
<div class="sift" data-list="rules-list"><input type="search" placeholder="${t("age, fee, pictures", "tuổi, phí, hình")}" aria-label="${t("Search the facts", "Tìm thông tin")}"><div class="keys">${heads.map((k) => `<button type="button" data-kind="${k}" aria-pressed="false">${(HEADS[k] ?? [k, k])[L]}</button>`).join("")}</div><p role="status"></p></div>
<div id="rules-list">${heads.map((k) => `<section data-part>${h(3, (HEADS[k] ?? [k, k])[L], `about-${k}`)}${facts(c, Object.keys(lists.rules).filter((id) => id.split(".")[0] === k), { list: `facts-${k}` })}</section>`).join("\n")}</div>
${h(2, t("Not clear today", "Hôm nay vẫn chưa rõ"), "open")}
<ul>${lists.open.map((text, i) => `<li>${v("rules", `open ${i + 1}`, text)}</li>`).join("")}</ul>`,
    });
  },
};
export const pages = [checks, players, studio, release, rules];
