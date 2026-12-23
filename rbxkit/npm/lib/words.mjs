// What the installer says, in English and in Vietnamese. Plain sentences, because most readers have never used a terminal.

import { spoken } from "../../scripts/lib/core/start.mjs";

// "vi" when the system speaks Vietnamese. The variables come first; Windows has none, there the regional setting counts.
export function languageOf(env = process.env, locale = Intl.DateTimeFormat().resolvedOptions().locale) {
  const text = String(env.LC_ALL || env.LC_MESSAGES || env.LANG || "");
  return /^vi\b|^vi_/i.test(/^(C|POSIX)(\.|$)|^$/i.test(text) ? String(locale) : text) ? "vi" : "en";
}

const files = (n) => `${n} ${n === 1 ? "file" : "files"}`;

const en = {
  found: (names) => `Found: ${names}.`,
  none: "No assistant was found on this computer. RBXKit is prepared for Claude Code, and for Codex, Cursor, Copilot and others that read the folder .agents. Install one of them before or after, for example https://claude.com/claude-code",
  plan: "RBXKit will write here:",
  whole: (n, size) => `${files(n)}, ${size}`,
  part: (n, all) => `${n} of ${files(all)}`,
  nothingElse: "Nothing else on this computer changes, and nothing is sent anywhere.",
  ask: "OK? [Y/n] ",
  no: /^\s*n/i,
  noTerminal: (command) => `Nothing was changed yet. To go ahead: ${command}`,
  stopped: "Nothing was changed.",
  already: (version, names) => `RBXKit ${version} is already here, complete, for ${names}.`,
  done: (version, names) => `Done. RBXKit ${version} is ready for ${names}.`,
  updated: (version, names) => `Done. RBXKit is now ${version} for ${names}.`,
  say: (name) => `Open ${name} (when it is open already, close it and open it again) and say:`,
  sentence: "Use RBXKit and make me a cozy fishing game for Roblox. Show me pictures first.",
  kept: (n, folder) => `You had changed ${files(n)} that ${n === 1 ? "is" : "are"} new in this version. Your ${n === 1 ? "version is" : "versions are"} kept in ${folder}`,
  yours: (n) => `${files(n)} that you changed ${n === 1 ? "stays" : "stay"} as you made ${n === 1 ? "it" : "them"}:`,
  foreign: (path) => `${path} is not from RBXKit. It was left alone, so this part of the kit is missing.`,
  linked: (path, to) => `${path} is a link to ${to}. It was left alone.`,
  newerThere: (path, there, here) => `In ${path} lies RBXKit ${there}. This package is the older ${here}, so nothing was changed there. The newest one: npx rbxkit@latest`,
  noRight: (path, windows) => `The folder ${path} may not be written to, so nothing was changed there.${windows ? " Look at the rights of the folder, or ask whoever manages this computer." : ` This often comes from a command that was once started with sudo. This gives the folder back to you: sudo chown -R "$(whoami)" "${path}"`}`,
  noRoom: (path) => `The disk is full. RBXKit in ${path} is not complete yet. Make room and run the same command again.`,
  held: (path) => `Another program holds a file in ${path}. RBXKit is not complete there yet. Close your assistant and run the same command again.`,
  broken: (path, why) => `RBXKit in ${path} is not complete yet (${why}). Run the same command again.`,
  busy: (path) => `Another window has been working in ${path} for a minute. Wait until it is done, then run the same command again.`,
  waiting: "Another window is installing RBXKit right now. Waiting for it.",
  vanished: (path) => `Files in ${path} disappeared right after they were written. A virus scanner does that. Allow the folder there and run the same command again.`,
  sudo: "Please run this without sudo. With sudo the files would belong to the administrator, and your assistant could not renew them.",
  noFolder: (path) => `There is no folder ${path}.`,
  noAssistant: (word, names) => `RBXKit does not know an assistant called "${word}". Known: ${names}.`,
  nearName: (word, near) => `RBXKit does not know an assistant called "${word}". Did you mean ${near}?`,
  noOption: (word) => `There is no option ${word}.`,
  needsName: "--assistant needs a name, for example --assistant codex",
  tooMany: (word) => `I do not know what to do with "${word}".`,
  notHere: "RBXKit is not installed for any assistant here. This does it: npx rbxkit",
  here: (version) => `RBXKit ${version} (this package). Installed:`,
  forNames: (names) => `for ${names}`,
  older: "older than this package: npx rbxkit update",
  newerList: "newer than this package: npx rbxkit@latest",
  unfinished: "not complete: npx rbxkit update repairs it",
  changedByYou: (n) => `${files(n)} changed by you`,
  alsoHere: (names) => `${names} ${names.includes(",") ? "are" : "is"} here too, without RBXKit. This adds it: npx rbxkit`,
  removed: (n, path) => `${files(n)} removed from ${path}`,
  keptAway: (n, folder) => `${files(n)} that you had changed ${n === 1 ? "is" : "are"} kept in ${folder}`,
  left: (n, path) => `${files(n)} of your own ${n === 1 ? "stays" : "stay"} in ${path}`,
  unlisted: (path) => `${path} looks like RBXKit, but its written list is missing. It was left alone. Delete the folder yourself when you do not need it.`,
  gamesStay: "Your games were not touched.",
  toolsStay: (path) => `The programs that RBXKit loaded stay in ${path}. Delete that folder when you do not need them.`,
  keyStays: (path) => `Your Roblox key stays in ${path}. Delete it there, and in the Creator Hub, when you do not need it.`,
  usage: `RBXKit: an AI assistant builds your Roblox game with you.

  npx rbxkit                       set it up for the assistants on this computer (asks once)
  npx rbxkit update                renew it where it is installed
  npx rbxkit list                  where it is installed, and what you changed
  npx rbxkit uninstall             take it away again, only its own files
      --assistant NAME             only for this one: claude, codex, cursor, gemini, antigravity, windsurf, opencode, copilot, kiro ...
      --project [FOLDER]           only in this folder, not for the whole computer
      --yes                        do not ask
      --dry-run                    only say what would happen

Every other word goes to the kit itself. Your assistant uses these:`,
};

const vi = {
  found: (names) => `Đã thấy: ${names}.`,
  none: "Chưa thấy trợ lý AI nào trên máy này. RBXKit vẫn được chuẩn bị sẵn cho Claude Code, và cho Codex, Cursor, Copilot cùng các trợ lý khác đọc thư mục .agents. Bạn cài một trong số đó trước hay sau đều được, ví dụ https://claude.com/claude-code",
  plan: "RBXKit sẽ ghi vào đây:",
  whole: (n, size) => `${n} tệp, ${size}`,
  part: (n, all) => `${n} trong ${all} tệp`,
  nothingElse: "Ngoài ra không có gì trên máy bị thay đổi, và không có gì được gửi đi đâu.",
  ask: "Đồng ý? [Y/n] ",
  no: /^\s*(n|k)/i,
  noTerminal: (command) => `Chưa có gì thay đổi. Để cài luôn: ${command}`,
  stopped: "Chưa có gì thay đổi.",
  already: (version, names) => `RBXKit ${version} đã có sẵn và đầy đủ cho ${names}.`,
  done: (version, names) => `Xong. RBXKit ${version} đã sẵn sàng cho ${names}.`,
  updated: (version, names) => `Xong. RBXKit cho ${names} giờ là bản ${version}.`,
  say: (name) => `Mở ${name} (nếu đang mở thì đóng lại rồi mở lại) và nói:`,
  sentence: "Dùng RBXKit làm cho mình một game câu cá thư giãn trên Roblox. Cho mình xem ảnh trước nhé.",
  kept: (n, folder) => `Bạn từng sửa ${n} tệp mà bản này cũng có thay đổi. Bản của bạn được giữ ở ${folder}`,
  yours: (n) => `${n} tệp bạn đã sửa được giữ nguyên:`,
  foreign: (path) => `${path} không phải của RBXKit nên được để yên. Vì vậy phần này của kit còn thiếu.`,
  linked: (path, to) => `${path} là liên kết tới ${to} nên được để yên.`,
  newerThere: (path, there, here) => `Trong ${path} đang có RBXKit ${there}, mới hơn gói này (${here}), nên không thay đổi gì ở đó. Bản mới nhất: npx rbxkit@latest`,
  noRight: (path, windows) => `Không được phép ghi vào thư mục ${path}, nên ở đó chưa có gì thay đổi.${windows ? " Hãy xem lại quyền của thư mục, hoặc hỏi người quản lý máy này." : ` Thường là do trước đây có lệnh chạy bằng sudo. Lệnh này trả thư mục lại cho bạn: sudo chown -R "$(whoami)" "${path}"`}`,
  noRoom: (path) => `Ổ đĩa đã đầy. RBXKit trong ${path} chưa đủ. Hãy dọn bớt rồi chạy lại đúng lệnh này.`,
  held: (path) => `Có chương trình khác đang giữ một tệp trong ${path}, nên RBXKit ở đó chưa đủ. Hãy đóng trợ lý rồi chạy lại đúng lệnh này.`,
  broken: (path, why) => `RBXKit trong ${path} chưa đủ (${why}). Hãy chạy lại đúng lệnh này.`,
  busy: (path) => `Một cửa sổ khác đã làm việc trong ${path} được một phút. Hãy đợi nó xong rồi chạy lại đúng lệnh này.`,
  waiting: "Một cửa sổ khác đang cài RBXKit. Đang đợi nó xong.",
  vanished: (path) => `Các tệp trong ${path} biến mất ngay sau khi được ghi. Thường là do phần mềm diệt virus. Hãy cho phép thư mục này rồi chạy lại đúng lệnh này.`,
  sudo: "Hãy chạy lệnh này mà không có sudo. Nếu dùng sudo, các tệp sẽ thuộc về quản trị viên và trợ lý của bạn không cập nhật được.",
  noFolder: (path) => `Không có thư mục ${path}.`,
  noAssistant: (word, names) => `RBXKit không biết trợ lý nào tên "${word}". Các tên đã biết: ${names}.`,
  nearName: (word, near) => `RBXKit không biết trợ lý nào tên "${word}". Có phải bạn muốn nói ${near}?`,
  noOption: (word) => `Không có tùy chọn ${word}.`,
  needsName: "--assistant cần một cái tên, ví dụ --assistant codex",
  tooMany: (word) => `Không rõ phải làm gì với "${word}".`,
  notHere: "Ở đây chưa trợ lý nào có RBXKit. Lệnh này sẽ cài: npx rbxkit",
  here: (version) => `RBXKit ${version} (gói này). Đã cài ở:`,
  forNames: (names) => `cho ${names}`,
  older: "cũ hơn gói này: npx rbxkit update",
  newerList: "mới hơn gói này: npx rbxkit@latest",
  unfinished: "chưa đủ: npx rbxkit update sẽ sửa lại",
  changedByYou: (n) => `bạn đã sửa ${n} tệp`,
  alsoHere: (names) => `Máy này còn có ${names} nhưng chưa có RBXKit. Lệnh này sẽ thêm vào: npx rbxkit`,
  removed: (n, path) => `Đã gỡ ${n} tệp khỏi ${path}`,
  keptAway: (n, folder) => `${n} tệp bạn từng sửa được giữ ở ${folder}`,
  left: (n, path) => `${n} tệp của riêng bạn vẫn còn trong ${path}`,
  unlisted: (path) => `${path} trông giống RBXKit nhưng thiếu danh sách ghi lại, nên được để yên. Nếu không cần nữa, bạn tự xóa thư mục đó.`,
  gamesStay: "Các game của bạn không bị đụng tới.",
  toolsStay: (path) => `Những chương trình RBXKit đã tải vẫn còn trong ${path}. Không cần nữa thì bạn xóa thư mục đó.`,
  keyStays: (path) => `Khóa Roblox của bạn vẫn còn ở ${path}. Không cần nữa thì xóa ở đó và cả trong Creator Hub.`,
  usage: `RBXKit: trợ lý AI cùng bạn làm game Roblox.

  npx rbxkit                       cài cho các trợ lý trên máy này (hỏi một lần)
  npx rbxkit update                cập nhật ở những nơi đã cài
  npx rbxkit list                  đã cài ở đâu, bạn đã sửa những gì
  npx rbxkit uninstall             gỡ ra, chỉ gỡ tệp của chính nó
      --assistant TÊN              chỉ cho trợ lý này: claude, codex, cursor, gemini, antigravity, windsurf, opencode, copilot, kiro ...
      --project [THƯ MỤC]          chỉ trong thư mục này, không phải cho cả máy
      --yes                        không hỏi
      --dry-run                    chỉ nói sẽ làm gì

Mọi từ khác được chuyển cho chính bộ kit. Trợ lý của bạn dùng những lệnh này:`,
};

const told = (words) => Object.fromEntries(Object.entries(words).map(([key, say]) => [key, typeof say === "string" ? spoken(say) : typeof say === "function" ? (...given) => { const text = say(...given); return typeof text === "string" ? spoken(text) : text; } : say]));
export const WORDS = { en: told(en), vi: told(vi) };
