// Installation: from an empty computer to the first sentence, and what to do when it does not work.
// The words in the dark boxes are those of npm/lib/words.mjs. When they change there, they change here.
import { npm, START } from "../../scripts/lib/core/start.mjs";
import { esc, wiki } from "../shell.mjs";

const HOME = [
  ["Claude Code", "~/.claude/skills, ~/.claude/commands", "claude"],
  ["Codex, Cursor, GitHub Copilot, Windsurf, Gemini CLI, OpenCode", "~/.agents/skills", "codex, cursor, copilot, windsurf, gemini, opencode"],
  ["Antigravity", "~/.gemini/config/skills", "antigravity"],
  ["Kiro", "~/.kiro/skills", "kiro"],
];

const TROUBLE = [
  ["npx is not recognized", ["Node is missing, or the window was open before Node was installed. Install the LTS version, close the window, open a new one.", "Máy chưa có Node, hoặc cửa sổ đã mở từ trước khi cài Node. Cài bản LTS, đóng cửa sổ này rồi mở cửa sổ mới."]],
  ["running scripts is disabled on this system", ["This is the blue PowerShell window. Open the black window <code>cmd</code> and type the line there.", "Đây là cửa sổ PowerShell màu xanh. Mở cửa sổ <code>cmd</code> màu đen rồi gõ dòng lệnh ở đó."]],
  ["No assistant was found on this computer", ["This is no fault. The kit is put there for Claude Code, Codex, Cursor and Copilot all the same. Install one of them, open it, and go on with step 3.", "Không phải lỗi. Kit vẫn được đặt sẵn cho Claude Code, Codex, Cursor và Copilot. Cài một trong số đó, mở lên rồi làm tiếp bước 3."], "Chưa thấy trợ lý AI nào trên máy này"],
  ["Another program holds a file", ["Close your assistant completely and type the line again.", "Đóng hẳn trợ lý AI rồi gõ lại dòng lệnh."], "Có chương trình khác đang giữ một tệp"],
  ["Files disappeared right after they were written", ["A virus scanner did that. Allow the folder that is named there and type the line again.", "Phần mềm diệt virus đã xóa. Cho phép thư mục được nêu trong thông báo rồi gõ lại dòng lệnh."], "biến mất ngay sau khi được ghi"],
  ["may not be written to", ["On Mac and Linux this often comes from a command that was once started with <code>sudo</code>. The message shows the line that gives the folder back to you. Never start the installation with <code>sudo</code>.", "Trên Mac và Linux, lỗi này thường do trước đây có lệnh chạy bằng <code>sudo</code>. Thông báo ghi sẵn dòng lệnh trả thư mục lại cho bạn. Đừng bao giờ cài bằng <code>sudo</code>."], "Không được phép ghi vào thư mục"],
  ["ETIMEDOUT, ENOTFOUND, ECONNRESET", ["No connection to the internet, or a school or company blocks it. Try another network.", "Mất mạng, hoặc mạng của trường hay công ty đang chặn. Thử mạng khác."]],
];

const install = {
  id: "install", nav: { en: "Installation", vi: "Cài đặt" }, title: { en: "Install RBXKit", vi: "Cài RBXKit" },
  say: { en: "Three steps on Windows, macOS and Linux: Node, one line, one sentence. What you see on the screen, for which assistants it works, how to renew it and take it away, and what to do when it fails.", vi: "Ba bước cho Windows, macOS và Linux: cài Node, gõ một dòng, nói một câu. Màn hình sẽ hiện gì, dùng được với trợ lý AI nào, cập nhật và gỡ ra sao, và làm gì khi bị lỗi." },
  body(c) {
    const { t, h, copy, out, href, pic, lang } = c, L = lang === "vi" ? 1 : 0;
    const screen = (text) => `<pre tabindex="0" class="window"><code>${esc(text)}</code></pre>`;
    return wiki(c, {
      picture: "img/head/start.webp", alt: t("A wooden dock on a small island, somebody is fishing, a lighthouse in the back", "Bến gỗ trên hòn đảo nhỏ, có người câu cá, phía sau là ngọn hải đăng"),
      intro: `<p>${t("Three steps: Node, one line, one sentence. You need no code and no Roblox account for it.", "Ba bước: cài Node, gõ một dòng, nói một câu. Không cần biết code, cũng chưa cần tài khoản Roblox.")}</p>`,
      body: `
${h(2, t("What you need", "Cần có gì"), "need")}
<ul><li>${t("A computer with Windows, macOS or Linux. A phone or tablet alone is not enough.", "Máy tính chạy Windows, macOS hoặc Linux. Chỉ có điện thoại hay máy tính bảng thì chưa đủ.")}</li>
<li>${t(`One AI assistant that works on this computer, for example ${out("https://claude.com/claude-code", "Claude Code")} or ${out("https://openai.com/codex/", "Codex")}.`, `Một trợ lý AI chạy trên máy này, ví dụ ${out("https://claude.com/claude-code", "Claude Code")} hoặc ${out("https://openai.com/codex/", "Codex")}.`)} <a href="${href("start", "cost")}">${t("Which one, and what it costs", "Chọn cái nào, tốn bao nhiêu")}</a></li>
<li>${t("About 10 MB of room for each assistant, and the internet for a moment.", "Khoảng 10 MB trống cho mỗi trợ lý, và có mạng trong chốc lát.")}</li></ul>

${h(2, t("Step 1: Node", "Bước 1: cài Node"), "node")}
<p>${t(`Open ${out("https://nodejs.org", "nodejs.org")}, load the version marked LTS and install it. You can press Next everywhere.`, `Mở ${out("https://nodejs.org", "nodejs.org")}, tải bản có chữ LTS rồi cài. Cứ bấm Next đến hết là được.`)}</p>
<p>${t("Then open a window for commands:", "Sau đó mở cửa sổ gõ lệnh:")}</p>
<ul><li><b>Windows</b>: ${t("press the Windows key, type <code>cmd</code>, press Enter. A black window opens.", "bấm phím Windows, gõ <code>cmd</code>, bấm Enter. Một cửa sổ màu đen hiện ra.")}</li>
<li><b>macOS</b>: ${t("press Cmd and space, type <code>Terminal</code>, press Enter.", "bấm Cmd và phím cách, gõ <code>Terminal</code>, bấm Enter.")}</li>
<li><b>Linux</b>: ${t("open the program Terminal.", "mở chương trình Terminal.")}</li></ul>
<p>${t("Type this to see whether Node is there. A number of 18 or higher is right:", "Gõ dòng này để xem Node đã có chưa. Hiện số từ 18 trở lên là được:")}</p>
${copy("node -v")}

${h(2, t("Step 2: one line", "Bước 2: gõ một dòng"), "line")}
<p>${t("Copy this line into the window and press Enter:", "Chép dòng này vào cửa sổ rồi bấm Enter:")}</p>
${copy(START)}
<p>${t("In the black window of Windows a right click pastes. After a few seconds you see something like this:", "Trong cửa sổ đen của Windows, bấm chuột phải là dán. Sau vài giây bạn sẽ thấy gần giống thế này:")}</p>
${screen(t("Found: Claude Code.\n\nRBXKit will write here:\n  ~/.claude/skills     614 files, 9.2 MB   for Claude Code\n  ~/.claude/commands   5 files, 3 kB       for Claude Code\nNothing else on this computer changes, and nothing is sent anywhere.\nOK? [Y/n]", "Đã thấy: Claude Code.\n\nRBXKit sẽ ghi vào đây:\n  ~/.claude/skills     614 tệp, 9.2 MB   cho Claude Code\n  ~/.claude/commands   5 tệp, 3 kB       cho Claude Code\nNgoài ra không có gì trên máy bị thay đổi, và không có gì được gửi đi đâu.\nĐồng ý? [Y/n]"))}
<p>${t("Press Enter to agree. It is done when “Done. RBXKit is ready” stands there.", "Bấm Enter để đồng ý. Khi hiện chữ “Xong. RBXKit đã sẵn sàng” là cài xong.")}</p>
${npm ? "" : `<p class="note">${t("The line is long because the package still comes from this website. A short one follows as soon as it is in the npm registry.", "Dòng lệnh dài vì gói cài đang nằm trên chính trang này. Khi gói có trên npm, dòng lệnh sẽ ngắn lại.")}</p>`}

${h(2, t("Step 3: one sentence", "Bước 3: nói một câu"), "sentence")}
<p>${t("Close your assistant when it is open, and open it again in an empty folder. Then say:", "Nếu trợ lý AI đang mở thì đóng lại, rồi mở lại trong một thư mục trống. Sau đó nói:")}</p>
${copy(t("Use RBXKit and make me a cozy fishing game for Roblox. Show me pictures first.", "Dùng RBXKit làm cho mình một game câu cá yên bình trên Roblox. Cho mình xem hình trước."))}
<p>${t("It answers with what it understood, and asks whether it may load four small free programs, about 20 MB. After that you only talk.", "Nó nói lại điều đã hiểu, rồi hỏi có được tải bốn chương trình nhỏ miễn phí không, khoảng 20 MB. Từ đó bạn chỉ cần nói chuyện.")} <a href="${href("start", "ten-minutes")}">${t("The first ten minutes", "Mười phút đầu tiên")}</a></p>

${h(2, t("For which assistants", "Dùng được với trợ lý AI nào"), "assistants")}
<p>${t("The installation finds by itself what is on your computer. This is where it writes:", "Trình cài tự tìm trợ lý đang có trong máy. Nó ghi vào đây:")}</p>
<table class="stack"><thead><tr><th>${t("Assistant", "Trợ lý AI")}</th><th>${t("Folder", "Thư mục")}</th></tr></thead><tbody>${HOME.map(([who, where]) => `<tr><td><b>${who}</b></td><td>${where.split(", ").map((one) => `<code>${one}</code>`).join("<br>")}</td></tr>`).join("")}</tbody></table>
<p>${t("Others that read the folder <code>.agents/skills</code> find the kit there too. Only for one of them, or only in the folder in which you are:", "Trợ lý khác biết đọc thư mục <code>.agents/skills</code> cũng tìm thấy kit ở đó. Muốn cài cho riêng một trợ lý, hoặc chỉ trong thư mục đang mở:")}</p>
${copy(`${START} --assistant claude\n${START} --project`)}

${h(2, t("Look, renew, take away", "Xem lại, cập nhật, gỡ ra"), "later")}
<p>${t("Where is the kit, and what did I change in it?", "Kit đang nằm ở đâu, mình đã sửa gì trong đó?")}</p>
${copy(`${START} list`)}
<p>${npm ? t("The newest version:", "Lên bản mới nhất:") : t("The newest version: copy the line of step 2 from this page again. What you changed is kept.", "Lên bản mới nhất: quay lại trang này, chép lại dòng ở bước 2. Những gì bạn đã sửa vẫn được giữ.")}</p>
${npm ? copy(`${START} update`) : ""}
<p>${t("Take it away. Only the files of the kit go, your games stay:", "Gỡ kit ra. Chỉ gỡ tệp của kit, game của bạn vẫn còn:")}</p>
${copy(`${START} uninstall`)}

${h(2, t("When it does not work", "Khi bị lỗi"), "trouble")}
<table class="stack"><thead><tr><th>${t("The window says", "Cửa sổ báo")}</th><th>${t("Do this", "Làm thế này")}</th></tr></thead><tbody>${TROUBLE.map(([said, todo, own]) => `<tr><td><code>${(L && own) || said}</code></td><td>${todo[L]}</td></tr>`).join("")}
<tr><td>${t("Installed, but the assistant does not know RBXKit", "Đã cài mà trợ lý AI không biết RBXKit")}</td><td>${t("Close it completely, open it again, and begin with “Use RBXKit”.", "Đóng hẳn trợ lý, mở lại, rồi bắt đầu bằng câu “Dùng RBXKit”.")}</td></tr></tbody></table>
<p>${t(`Something else? Copy the whole text of the window and give it to your assistant, or write to us on ${out("https://github.com/SalyyS1/minecraftkit/issues", "GitHub")}. Look that no password stands in it.`, `Lỗi khác? Chép toàn bộ chữ trong cửa sổ rồi đưa cho trợ lý AI, hoặc báo trên ${out("https://github.com/SalyyS1/minecraftkit/issues", "GitHub")}. Nhớ xem trong đó không có mật khẩu.`)}</p>
<p class="from">${t(`Version ${c.lists.kit.version}, tried on Windows, macOS and Linux with Node 18 and the current one. `, `Phiên bản ${c.lists.kit.version}, đã thử trên Windows, macOS và Linux với Node 18 và bản hiện tại. `)}${npm ? "" : `<a href="${START.split(" ").at(-1)}.sha256">SHA-256</a>`}</p>`,
    });
  },
};

export const pages = [install];
