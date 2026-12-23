// Get started, Your account, Day by day.
import { wiki } from "../shell.mjs";
import { drafts, helper, KEEP, talk } from "./_shows.mjs";

const start = {
  id: "start", nav: { en: "Get started", vi: "Bắt đầu" }, title: { en: "Get started", vi: "Bắt đầu" },
  say: { en: "One command, one sentence, and a first world to look at in the first sitting. What you need, with Roblox Studio and without, which assistant, what it costs.", vi: "Một câu lệnh, một câu nói, và có ngay thế giới đầu tiên để ngắm trong buổi đầu. Cần những gì, có hay không có Roblox Studio, dùng trợ lý AI nào, tốn bao nhiêu." },
  body(c) {
    const { t, h, copy, out, href, pic, lists } = c;
    return wiki(c, {
      picture: "img/head/start.webp", alt: t("A wooden dock on a small island, somebody is fishing, a lighthouse in the back", "Bến gỗ trên hòn đảo nhỏ, có người câu cá, phía sau là ngọn hải đăng"),
      intro: `<p>${t("You need a computer, Node, and one AI assistant. No code, no Roblox account on the first day.", "Bạn cần một máy tính, Node và một trợ lý AI. Không cần biết code, ngày đầu cũng chưa cần tài khoản Roblox.")}</p>`,
      body: `
${h(2, t("Put the kit on your computer", "Đưa bộ kit vào máy"), "install")}
<ol><li>${t(`Install ${out("https://nodejs.org", "Node")}. Take the version marked LTS.`, `Cài ${out("https://nodejs.org", "Node")}. Chọn bản có chữ LTS.`)}</li>
<li>${t("Windows: press the Windows key, type <code>cmd</code>, press Enter. Mac and Linux: open the program Terminal.", "Windows: bấm phím Windows, gõ <code>cmd</code>, bấm Enter. Mac và Linux: mở chương trình Terminal.")}</li>
<li>${t("Type this line and press Enter:", "Gõ dòng này rồi bấm Enter:")}</li></ol>
${copy("npx rbxkit", { say: t("It finds your assistant, says which folders it will write to, and asks once.", "Nó tự tìm trợ lý AI trong máy, nói rõ sẽ ghi vào thư mục nào, và chỉ hỏi một lần.") })}
<p class="note">${t("On Windows the blue PowerShell window often answers with red text about scripts. The black window <code>cmd</code> does not have this problem.", "Trên Windows, cửa sổ PowerShell màu xanh hay báo chữ đỏ về script. Cửa sổ đen <code>cmd</code> thì không bị.")}</p>
${h(2, t("Say what you want", "Nói điều bạn muốn"), "say")}
<p>${t("Open your assistant in an empty folder and say it in your own words. For example:", "Mở trợ lý AI trong một thư mục trống rồi nói theo cách của bạn. Ví dụ:")}</p>
${copy(t("Use RBXKit and make me a cozy fishing game for Roblox. Show me pictures first.", "Dùng RBXKit làm cho mình một game câu cá yên bình trên Roblox. Cho mình xem hình trước."))}
<p>${t("From here on you only talk. The assistant runs every command itself. Press a sentence and see what comes of it:", "Từ đây bạn chỉ cần nói chuyện. Trợ lý AI tự chạy mọi câu lệnh. Bấm vào một câu để xem kết quả:")}</p>
${talk(c)}
<table><thead><tr><th>${t("You say", "Bạn nói")}</th><th>${t("What happens", "Chuyện gì xảy ra")}</th></tr></thead><tbody>
${[["show me", "cho xem", "It makes pictures of the world and shows you the best one.", "Trợ lý AI chụp hình thế giới và đưa bạn tấm đẹp nhất."], ["let me try", "cho chơi thử", "You walk through it in the browser, or press F5 in Studio.", "Bạn đi dạo trong trình duyệt, hoặc bấm F5 trong Studio."], ["make it darker", "tối hơn chút", "Two or three kinds of light side by side. You choose.", "Hai ba kiểu ánh sáng đặt cạnh nhau. Bạn chọn."], ["it was better before", "cái trước đẹp hơn", "The last state comes back. Every state is kept.", "Bản trước quay lại. Bản nào cũng được giữ."], ["what now", "giờ làm gì tiếp", "Exactly one next step.", "Đúng một việc cần làm tiếp."], ["is it finished", "xong chưa", "It checks, lets test players play, and lists what nobody has tried.", "Trợ lý AI kiểm tra, cho người chơi thử vào chơi, rồi liệt kê những gì chưa ai thử."]].map(([en, vi, a, b]) => `<tr><td><b>${t(en, vi)}</b></td><td>${t(a, b)}</td></tr>`).join("\n")}
</tbody></table>
<p>${t("Spelling does not matter, Vietnamese without accents works too. Four things help: what the player does, which game or picture it should feel like, what annoyed you, and “you choose” for the rest.", "Sai chính tả cũng không sao, gõ không dấu vẫn hiểu. Bốn điều giúp trợ lý AI làm tốt hơn: người chơi làm gì, game nên giống cảm giác của game hay bức hình nào, điều gì làm bạn khó chịu, còn lại cứ nói “bạn chọn đi”.")}</p>
${h(2, t("The first ten minutes", "Mười phút đầu tiên"), "ten-minutes")}
<ol>
<li>${t("The assistant asks whether it may load four small free programs, about 20 MB together. They go into the folder <code>.rbxkit</code>, nothing is installed into the system.", "Trợ lý AI hỏi có được tải bốn chương trình nhỏ miễn phí không, tổng cộng khoảng 20 MB. Chúng nằm trong thư mục <code>.rbxkit</code>, không cài gì vào hệ thống.")}</li>
<li>${t("It tells you in one sentence what it understood.", "Nó nói lại bằng một câu là đã hiểu gì.")}</li>
<li>${t("A small world stands there, with ten coins to find. You see the first picture.", "Một thế giới nhỏ hiện ra, có mười đồng xu để tìm. Bạn thấy tấm hình đầu tiên.")}</li>
<li>${t("You say what is wrong with it. It changes, and you look again.", "Bạn chê chỗ nào chưa ổn. Nó sửa, rồi bạn xem lại.")}</li>
</ol>
<p>${t("That is a start, not a game. A small game takes about ten sittings, a normal one about thirty.", "Đó mới là khởi đầu, chưa phải game. Một game nhỏ mất khoảng mười buổi, game vừa khoảng ba mươi buổi.")} <a href="${href("days")}">${t("The way, day by day", "Lộ trình từng ngày")}</a></p>
${h(2, t("With Studio or without", "Có Studio hoặc không"), "studio")}
<div class="scroll"><table><thead><tr><th></th><th>${t("Without Roblox Studio", "Không có Roblox Studio")}</th><th>${t("With Roblox Studio", "Có Roblox Studio")}</th></tr></thead><tbody>
<tr><td><b>${t("Computer", "Máy tính")}</b></td><td>Windows, macOS, Linux</td><td>${t(`Windows 10 or newer, macOS 10.14 or newer (${out("https://create.roblox.com/docs/studio/setup", "page")})`, `Windows 10 trở lên, macOS 10.14 trở lên (${out("https://create.roblox.com/docs/studio/setup", "trang gốc")})`)}</td></tr>
<tr><td><b>${t("Roblox account", "Tài khoản Roblox")}</b></td><td>${t("not needed to begin", "chưa cần khi bắt đầu")}</td><td>${t("needed, free", "cần, miễn phí")}</td></tr>
<tr><td><b>${t("You can", "Làm được")}</b></td><td>${t("plan, make, check, look at pictures, walk in the browser, let test players play", "lên ý tưởng, làm game, kiểm tra, xem hình, đi dạo trong trình duyệt, cho người chơi thử vào chơi")}</td><td>${t("all of that, and play the real game yourself", "tất cả những điều đó, và tự mình chơi game thật")}</td></tr>
<tr><td><b>${t("You cannot", "Chưa làm được")}</b></td><td>${t("feel it in your hand, or see the real light of Roblox", "cảm nhận khi cầm máy chơi, hay thấy ánh sáng thật của Roblox")}</td><td></td></tr></tbody></table></div>
<p>${t("The files are the same, so you can change the road at any time.", "Hai cách dùng chung một bộ file, nên lúc nào đổi cũng được.")} <a href="${href("studio")}">${t("How the assistant connects to Studio", "Trợ lý AI nối với Studio thế nào")}</a></p>
<p>${t("A phone or a tablet alone is not enough: the assistant needs a computer on which it may write files and run programs. Apps that promise Studio on the phone are not from Roblox. Do not sign in there.", "Chỉ có điện thoại hay máy tính bảng thì chưa đủ: trợ lý AI cần một máy tính để ghi file và chạy chương trình. App nào hứa có Studio trên điện thoại đều không phải của Roblox. Đừng đăng nhập vào đó.")}</p>
${h(2, t("Which assistant, and what it costs", "Chọn trợ lý AI nào, tốn bao nhiêu"), "cost")}
<p>${t("RBXKit costs nothing. Roblox Studio and an account are free. The assistant may cost something, and that decides how much you can do in a day. Prices read on 23 December 2026:", "RBXKit không mất tiền. Roblox Studio và tài khoản cũng miễn phí. Trợ lý AI thì có thể tốn tiền, và mức đó quyết định mỗi ngày bạn làm được bao nhiêu. Giá đọc ngày 23/12/2026:")}</p>
<table><thead><tr><th>${t("Assistant", "Trợ lý AI")}</th><th>${t("Free", "Miễn phí")}</th><th>${t("Paid", "Trả phí")}</th></tr></thead><tbody>
<tr><td>${out("https://claude.com/pricing", "Claude Code")}</td><td>${t("no", "không")}</td><td>${t("from 20 dollars a month, 17 when paid by the year", "từ 20 đô la mỗi tháng, 17 nếu trả theo năm")}</td></tr>
<tr><td>${out("https://learn.chatgpt.com/docs/pricing", "Codex")}</td><td>${t("yes, for small tasks", "có, cho việc nhỏ")}</td><td>${t("from 8 dollars a month", "từ 8 đô la mỗi tháng")}</td></tr>
<tr><td>${out("https://antigravity.google/pricing", "Antigravity")}</td><td>${t("yes, with a weekly limit", "có, giới hạn theo tuần")}</td><td>${t("more use", "dùng được nhiều hơn")}</td></tr></tbody></table>
<p>${t("Cursor, GitHub Copilot, Windsurf, OpenCode, Gemini CLI, Kiro and others that read skills work too. With a free plan a whole game takes many days. Put no money into adverts or paid tools before strangers have played the game and liked it.", "Cursor, GitHub Copilot, Windsurf, OpenCode, Gemini CLI, Kiro và các trợ lý khác đọc được skill cũng dùng được. Với gói miễn phí, làm trọn một game mất nhiều ngày. Đừng bỏ tiền vào quảng cáo hay công cụ trả phí khi người lạ chưa chơi và chưa thích game của bạn.")}</p>
${h(3, t("When the limit is reached in the middle", "Đang làm thì hết lượt"), "limit")}
<p>${t("Your files are safe. “Go on” is enough the next day. One thing for each talk saves the most, and so does saying what is wrong and where: “the shop button lies under the jump button” costs a tenth of “make the UI better”.", "File của bạn vẫn an toàn. Hôm sau chỉ cần nói “làm tiếp”. Mỗi lần nói chuyện chỉ làm một việc là tiết kiệm nhất. Nói rõ sai gì, ở đâu cũng vậy: “nút shop nằm dưới nút nhảy” chỉ tốn bằng một phần mười “làm UI đẹp hơn đi”.")}</p>
${h(2, t("Later", "Về sau"), "later")}
${copy("npx rbxkit update\nnpx rbxkit list\nnpx rbxkit uninstall")}
<p>${t("The first line brings the newest version, the second says where the kit is and what you changed, the third takes it away. Your games stay: each lies in its own folder and works on without the kit.", "Dòng đầu lấy bản mới nhất, dòng thứ hai cho biết bộ kit nằm ở đâu và bạn đã đổi gì, dòng thứ ba gỡ bộ kit. Game của bạn vẫn còn: mỗi game nằm trong thư mục riêng và chạy được mà không cần bộ kit.")}</p>
<p class="from">${t(`Version ${lists.kit.version}. No game made with it has been released to the public yet.`, `Phiên bản ${lists.kit.version}. Chưa có game nào làm bằng bộ kit này được phát hành công khai.`)}</p>`,
    });
  },
};

// Dated facts of the platform as a list: what, how sure, when read, where it stands.
export function facts(c, ids, { list = false } = {}) {
  const { lists, v, t, out, lang } = c, day = (d) => (lang === "vi" ? d.split("-").reverse().join("/") : d), sure = { official: t("official", "chính thức"), announced: t("said by Roblox staff", "nhân viên Roblox nói"), compare: t("help page, compare it", "trang trợ giúp, hãy tự đối chiếu"), data: t("independent data", "số liệu độc lập"), tried: t("tried by us", "tụi mình đã thử"), reported: t("only reported", "chỉ là lời kể lại") };
  return `<ul class="facts"${list ? ` id="${list}"` : ""}>${ids.map((id) => { const r = lists.rules[id]; if (!r) throw new Error(`There is no rule "${id}" in data/platform-rules.json`); const say = v("rules", id, r.say); return `<li id="${id.replace(/\./g, "-")}" data-kind="${id.split(".")[0]} ${r.sure}"${list ? ` data-find="${c.esc(v("rules", id, r.say, { raw: true }))}"` : ""}><p>${say}</p><p class="from"><b class="sure ${r.sure}">${sure[r.sure]}</b> ${r.page ? `${t("page of", "trang ngày")} ${day(r.page)}, ` : ""}${t("read on", "đọc ngày")} ${day(r.read)}${r.link ? `, ${out(r.link, t("open the page", "mở trang gốc"))}` : ""}</p></li>`; }).join("")}</ul>`;
}
const of = (lists, ...heads) => Object.keys(lists.rules).filter((id) => heads.includes(id.split(".")[0]));

const account = {
  id: "account", nav: { en: "Your account", vi: "Tài khoản" }, title: { en: "Your account", vi: "Tài khoản của bạn" },
  say: { en: "What Roblox asks of an account before a game goes public: age check, two-step login, waiting times, and what is only reported from Vietnam. Every fact with its day and its page.", vi: "Roblox đòi gì ở tài khoản trước khi game được công khai: xác minh tuổi, đăng nhập hai bước, thời gian chờ, và những gì ở Việt Nam mới chỉ là lời kể. Thông tin nào cũng có ngày và trang gốc." },
  body(c) {
    const { t, h, href, lists } = c;
    return wiki(c, {
      picture: "img/head/account.webp", alt: t("Three people talk in front of the houses at the quay", "Ba người nói chuyện trước dãy nhà ở cầu cảng"),
      intro: `<p>${t("You can make and try a game without an account. For the release you need one, and the age check can take weeks. So begin with it on the first day, not on the last.", "Làm và chơi thử game thì chưa cần tài khoản. Muốn phát hành thì phải có, mà xác minh tuổi có thể mất vài tuần. Vậy nên làm việc này từ ngày đầu, đừng để đến ngày cuối.")}</p>`,
      body: `
${h(2, t("What do you need?", "Bạn cần những gì?"), "need")}
${helper(c, facts)}
${h(2, t("In this order", "Theo thứ tự này"), "order")}
<ol>
<li>${t("Make the account yourself on the official page of Roblox. Use your true birthday. A parent helps when you are young.", "Tự tạo tài khoản trên trang chính thức của Roblox. Khai đúng ngày sinh. Nếu bạn còn nhỏ, nhờ bố mẹ giúp.")}</li>
<li>${t("Confirm your e-mail address and turn on two-step login.", "Xác nhận email và bật đăng nhập hai bước.")}</li>
<li>${t("Do the age check in the settings of Roblox. Only there, never on another page and never through somebody in a chat.", "Xác minh tuổi ngay trong phần cài đặt của Roblox. Chỉ ở đó thôi, không làm trên trang khác, không nhờ ai đó trong khung chat.")}</li>
<li>${t("Open the page Publishing permissions in Creator Hub and read what this account may do.", "Mở trang Publishing permissions trong Creator Hub và đọc xem tài khoản này được làm gì.")}</li>
</ol>
<p class="note">${t("The kit never asks for your password, a login cookie or a key in the chat. Whoever does is a thief.", "Bộ kit không bao giờ hỏi mật khẩu, cookie đăng nhập hay API key trong khung chat. Ai hỏi những thứ đó là kẻ trộm.")}</p>
${h(2, t("What the official pages say", "Trang chính thức nói gì"), "official")}
${facts(c, of(lists, "account"))}
${h(2, t("Who may open a game to whom", "Ai được mở game cho ai"), "audience")}
${facts(c, ["release.not-every-region", "release.engaged-player", "release.bar-lowered", "release.checked-always"])}
<p><a href="${href("release")}">${t("The whole way to the release", "Toàn bộ đường đến ngày phát hành")}</a></p>
${h(2, t("From Vietnam", "Nếu bạn ở Việt Nam"), "vietnam")}
<p>${t("Much is unclear here, and some of it is only reported by users. Each line says how sure it is. When something does not open for you, write to Roblox support. We give no advice on how to pretend to live somewhere else: it can cost the account.", "Chuyện này còn nhiều chỗ chưa rõ, có điều mới chỉ là lời kể của người dùng. Dòng nào cũng ghi rõ chắc đến đâu. Nếu có gì không mở được, hãy viết cho bộ phận hỗ trợ của Roblox. Tụi mình không chỉ cách giả vờ sống ở nơi khác: làm vậy có thể mất tài khoản.")}</p>
${facts(c, of(lists, "vietnam"))}
${h(2, t("What nobody could tell us", "Điều chưa ai trả lời được"), "open")}
<ul>${lists.open.map((text, i) => `<li>${c.v("rules", `open ${i + 1}`, text)}</li>`).join("")}</ul>`,
    });
  },
};

const days = {
  id: "days", nav: { en: "Day by day", vi: "Lộ trình" }, title: { en: "From the idea to the release", vi: "Từ ý tưởng đến ngày phát hành" },
  say: { en: "Seven stations and thirty sittings: what the assistant does, what you do, and when it goes on.", vi: "Bảy chặng và ba mươi buổi: trợ lý AI làm gì, bạn làm gì, và khi nào thì đi tiếp." },
  body(c) {
    const { t, h, v, lists, href } = c, now = (id) => lists.days.filter((d) => d.station === id);
    return wiki(c, {
      picture: "img/keep/2.webp", alt: t(...KEEP[2]),
      intro: `<p>${t("You meet three moments: which picture, play it, is this your game. Everything between them is the work of the assistant. Here is all of it, for those who want to know.", "Bạn chỉ cần có mặt ở ba thời điểm: chọn hình nào, chơi thử, và đây có phải game của bạn không. Mọi việc ở giữa là của trợ lý AI. Ai tò mò thì đây là toàn bộ.")}</p>`,
      body: `
${h(2, t("Is the rule needed?", "Luật chơi có thật sự cần không?"), "rule")}
<p>${t("This question stands above all others. Before a house is drawn, you play the one action on grey ground. One test player keeps the rule of the game, another ignores it. If the second gets nearly as far, the rule is only decoration, and the game goes back to the start.", "Câu hỏi này quan trọng hơn mọi câu khác. Trước khi vẽ căn nhà nào, bạn chơi đúng một hành động trên nền xám. Một người chơi thử làm theo luật, một người mặc kệ luật. Nếu người thứ hai đi xa gần bằng người thứ nhất thì luật chỉ để cho đẹp, và game phải quay lại từ đầu.")} <a href="${href("games/carry-keep")}">${t("See how that looks in Carry Keep", "Xem chuyện đó diễn ra trong Carry Keep")}</a></p>
<p>${t("Three questions lead to a rule:", "Ba câu hỏi dẫn đến luật chơi:")}</p>
<ol><li>${t("What may the player not do, or what do they not have?", "Người chơi không được làm gì, hoặc không có gì?")}</li><li>${t("What happens when they fail?", "Thua thì chuyện gì xảy ra?")}</li><li>${t("What does a friend do that they cannot do alone?", "Bạn bè làm được gì mà một mình thì không?")}</li></ol>
${h(2, t("Seven stations", "Bảy chặng"), "stations")}
<div class="line">${lists.stations.map((s) => `<section id="${s.id}"><h3>${v("days", `${s.id} title`, s.title)}</h3><p>${v("days", `${s.id} assistant`, s.assistant)}</p><p class="you"><b>${t("You", "Bạn")}</b> ${v("days", `${s.id} person`, s.person)}</p><p class="gate"><b>${t("It goes on when", "Đi tiếp khi")}</b> ${v("days", `${s.id} gate`, s.gate)}</p>
${now(s.id).length ? `<details class="one"><summary>${t(`Sittings ${now(s.id)[0].day} to ${now(s.id).at(-1).day}`, `Buổi ${now(s.id)[0].day} đến ${now(s.id).at(-1).day}`)}</summary><ol class="sittings" start="${now(s.id)[0].day}">${now(s.id).map((d) => `<li id="day-${d.day}" value="${d.day}"><b>${v("days", `day ${d.day} title`, d.title)}</b><span>${v("days", `day ${d.day} assistant`, d.assistant)}</span><span class="you"><b>${t("You", "Bạn")}</b> ${v("days", `day ${d.day} person`, d.person)}</span><span class="gate"><b>${t("On when", "Tiếp khi")}</b> ${v("days", `day ${d.day} gate`, d.gate)}</span>${d.seen?.length ? `<span class="from">${t("Seen in films:", "Thấy trong video:")} ${d.seen.map((l, i) => c.out(l, String(i + 1))).join(" ")}</span>` : ""}</li>`).join("")}</ol></details>` : ""}</section>`).join("\n")}</div>
${h(2, t("The weakest thing first", "Sửa chỗ yếu nhất trước"), "drafts")}
<p>${t("At the station “the corner” one small place gets its final quality. For Carry Keep three drafts were drawn. Then the best of each went into a fourth.", "Ở chặng “góc nhỏ”, một góc của game được làm đến chất lượng cuối cùng. Với Carry Keep, có ba bản nháp. Sau đó những gì hay nhất của từng bản được gộp vào bản thứ tư.")}</p>
${drafts(c)}
${h(2, t("Which kinds of games", "Những thể loại game"), "kinds")}
<p>${t(`The kit knows what players do in ${lists.kinds.length} kinds of games. It does not have a finished starter for each: every game begins with a small collecting game and is turned into its kind step by step.`, `Bộ kit biết người chơi làm gì trong ${lists.kinds.length} thể loại game. Không phải loại nào cũng có sẵn game mẫu: game nào cũng bắt đầu từ một game nhặt xu nhỏ rồi được biến dần thành thể loại của nó.`)}</p>
<div class="sift" data-list="kinds-list"><input type="search" placeholder="${t("fishing, horror, pets", "câu cá, kinh dị, thú cưng")}" aria-label="${t("Search the kinds", "Tìm thể loại")}"><p role="status"></p></div>
<table id="kinds-list"><tbody>${lists.kinds.map((k) => `<tr id="kind-${k.id}" data-find="${c.esc(v("kinds", `${k.id} title`, k.title, { raw: true }))}"><td><b>${v("kinds", `${k.id} title`, k.title)}</b></td><td>${v("kinds", `${k.id} loop`, k.loop)}</td><td class="from">${{ small: t("about 10 sittings", "khoảng 10 buổi"), normal: t("about 30 sittings", "khoảng 30 buổi"), large: t("more than 30 sittings", "hơn 30 buổi") }[k.size] ?? ""}</td></tr>`).join("\n")}</tbody></table>`,
    });
  },
};
export const pages = [start, account, days];
