"""mckit ship: INSTALL.md in the project's languages, the lines for server.properties, and one zip with everything.

With --server also a finished server in a folder beside the project: Paper, world, plugins, pack and settings. It starts with a
double click and works at once on that computer.
"""
from __future__ import annotations

import os
import re
import shutil
import uuid
import zipfile
from pathlib import Path

import mc_versions
import mckit_land
import mckit_version
import world_folders
from mckit_project import MARK, MINECRAFT, Project, Stop, command, digest, files_in, say, write_json

CREDIT = "Built with MCKit by SalyVn / Salyyy: https://github.com/SalyyS1/minecraftkit"


def facts(project: Project, state: dict) -> tuple[list[str], list[str], list[str], list[str]]:
    """(tested, not tested) in English and in Vietnamese. Only what really ran on this very build."""
    done, joined = state.get("done", {}), state["joined"]
    yes, no, ja, nein = [], [], [], []
    if done.get("check") == joined:
        c = state.get("check", {})
        yes.append(f"All files were checked: {c.get('error', 0)} errors, {c.get('warning', 0)} warnings.")
        ja.append(f"Đã kiểm tra toàn bộ tệp: {c.get('error', 0)} lỗi, {c.get('warning', 0)} cảnh báo.")
        for s in c.get("skipped", []):
            no.append(f"Not checked: {s}.")
            nein.append("Chưa kiểm tra: " + s.replace("names of vanilla files (give --vanilla client.jar)", "tên tệp gốc của Minecraft").replace("compiling the shaders (no usable OpenGL driver here", "biên dịch hiệu ứng hình ảnh (máy này không có trình điều khiển OpenGL") + ".")
    t = state.get("try", {})
    if t.get("joined") == joined:
        good = [c["what"] for c in t["checks"] if c["ok"]]
        bad = [c["what"] for c in t["checks"] if not c["ok"]]
        if t["checks"]:
            yes.append(f"Started on a real server ({t['server']}, Java {t['java']}): " + "; ".join(good) + ".")
            ja.append(f"Đã chạy trên máy chủ thật ({t['server']}, Java {t['java']}): đạt {len(good)}/{len(t['checks'])} mục.")
            no += [f"FAILED on the test server: {b}" for b in bad]
            nein += [f"KHÔNG ĐẠT trên máy chủ thử: {b}" for b in bad]
        if t.get("players"):
            yes.append(f"{t['players']} player{'s' * (t['players'] > 1)} joined the test server ({t['server']}).")
            ja.append(f"Đã có {t['players']} người chơi vào máy chủ thử ({t['server']}).")
        else:
            no.append("Nobody has walked through it in the game with this build yet: menus, HUD and effects were seen in drawings only.")
            nein.append("Chưa có ai vào game đi thử với bản dựng này: menu, HUD và hiệu ứng mới chỉ xem qua ảnh vẽ.")
    else:
        no.append("This build was not started on a server yet.")
        nein.append("Bản dựng này chưa được chạy trên máy chủ nào.")
    no.append("Behaviour together with your other plugins, packs and players on other game versions (ViaVersion, Bedrock) was not tested.")
    nein.append("Chưa thử cùng các plugin, gói tài nguyên khác của bạn, và với người chơi dùng phiên bản khác (ViaVersion, Bedrock).")
    return yes, no, ja, nein


def for_whom(version: str, sha: str, T) -> str:
    """The first line of the installation: which servers this package is for."""
    if version == MINECRAFT:
        return T(f"For Minecraft Java {version} only. A server of 26.3 or later may refuse to start with these files, and the resource pack may switch off all others. Resource pack SHA-1: `{sha}`", f"Chỉ dành cho Minecraft Java {version}. Máy chủ 26.3 trở lên có thể không khởi động được với các tệp này, và gói tài nguyên có thể làm tắt mọi gói khác. SHA-1 của gói tài nguyên: `{sha}`")
    note = mckit_version.trial(version)
    return T(f"For Minecraft Java {version}. " + (note + " " if note else "") + f"The two packs hold the forms of all versions from {MINECRAFT} on, but the folders of the map and the plugins are for {version}. Resource pack SHA-1: `{sha}`",
             f"Dành cho Minecraft Java {version}. " + (f"Bản {version} mới chỉ để thử: PaperMC vẫn xếp các bản dựng cho phiên bản này vào loại alpha. " if note else "") + f"Hai gói (dữ liệu và tài nguyên) chứa sẵn dạng của mọi phiên bản từ {MINECRAFT} trở đi, còn thư mục bản đồ và plugin là dành cho {version}. SHA-1 của gói tài nguyên: `{sha}`")


def guide(project: Project, state: dict, vi: bool) -> str:
    ns, parts, sha, version = project.ns, state["parts"], state["facts"]["sha1"], mckit_version.of(project)
    has_map, jars = "map" in parts, sorted(f.name for f in (project.root / project.results / "plugins").glob("*.jar"))
    T = (lambda en, vn: vn) if vi else (lambda en, vn: en)
    yes, no, ja, nein = facts(project, state)
    server = {"paper": "Paper", "purpur": "Purpur", "vanilla": T("the vanilla server", "máy chủ vanilla")}[project.platform]
    console = T("Type it into the server console without the slash, or in the game as operator.", "Gõ trong bảng điều khiển máy chủ (không có dấu /), hoặc trong game nếu bạn là operator.")
    begin = [T(f"Stop the server and make a backup of its whole folder. The server has to be {server} {version}.", f"Tắt máy chủ và sao lưu toàn bộ thư mục. Máy chủ phải là {server} {version}.")]
    if jars:
        begin.append(T(f"Copy everything in `plugins/` into the `plugins/` folder of the server: {', '.join(jars)}, and the folders beside them with their settings.", f"Chép mọi thứ trong `plugins/` vào thư mục `plugins/` của máy chủ: {', '.join(jars)}, cùng các thư mục cài đặt đi kèm (nếu có)."))
    pack = [] if not needs_pack(project) else [T(f"Upload `{ns}-resources.zip` to a place with a direct download link (your web space, or a file of a GitHub release). Opening the link in a browser must download the zip at once. Then open `server.properties` of the server and change these lines as shown in part 1 of `server.properties.txt`, with your link. The lines exist already; replace them, do not add them twice. Without this step everything works, but looks plain.",
             f"Tải `{ns}-resources.zip` lên nơi có đường dẫn tải trực tiếp (web của bạn, hoặc tệp trong GitHub Releases). Mở đường dẫn bằng trình duyệt thì phải tải về ngay. Sau đó mở `server.properties` của máy chủ và sửa các dòng theo phần 1 của `server.properties.txt`, điền đường dẫn của bạn. Các dòng này đã có sẵn: hãy thay thế, đừng thêm lần hai. Bỏ qua bước này thì mọi thứ vẫn chạy, chỉ là giao diện trơn.")]
    join = T("Join" + (", accept the resource pack" if pack else "") + (f" and type `/trigger {ns}.menu`" if "dialog" in parts else "") + ".",
             "Vào game" + (", đồng ý tải gói tài nguyên" if pack else "") + (f" và gõ `/trigger {ns}.menu`" if "dialog" in parts else "") + ".")
    number = lambda items: [f"{i}. {s}" for i, s in enumerate(items, 1)]
    if has_map:
        x, y, z = parts["map"]["result"]["spawn"]
        ways = ["## " + T("Install with the map as a new world (easiest)", "Cài với bản đồ là một thế giới mới (dễ nhất)"), "", T("Your old world stays in its folder and is only no longer loaded.", "Thế giới cũ vẫn nằm nguyên trong thư mục của nó, chỉ là không được nạp nữa."), "",
                *number([*begin, T(f"Copy the folder `map/{ns}_spawn` into the server folder, next to `server.properties`. It already holds the menus.", f"Chép thư mục `map/{ns}_spawn` vào thư mục máy chủ, cạnh tệp `server.properties`. Trong đó đã có sẵn các menu."),
                         T("In `server.properties` change the lines of part 2 of `server.properties.txt`.", "Trong `server.properties`, sửa các dòng theo phần 2 của `server.properties.txt`."), *pack,
                         T(f"Start the server. The first start sets the arrival point ({x} {y} {z}), the time of day and the figures by itself. If that did not happen: `/function {ns}:map/setup`. {console}", f"Bật máy chủ. Lần chạy đầu tự đặt điểm xuất hiện ({x} {y} {z}), giờ trong ngày và các nhân vật. Nếu chưa thấy: `/function {ns}:map/setup`. {console}"), join]), "",
                "## " + T("Or: into the world you have", "Hoặc: đưa vào thế giới đang có"), "",
                *number([*begin, T(f"Copy `{ns}-data.zip` into the folder `datapacks` of your main world (usually `world/datapacks`).", f"Chép `{ns}-data.zip` vào thư mục `datapacks` của thế giới chính (thường là `world/datapacks`)."), *pack,
                         T(f"For the map you need the plugin WorldEdit or FAWE. Put `map/{ns}-spawn.schem` into its folder `schematics`, start the server, stand where players shall arrive and type `//schem load {ns}-spawn.schem`, then `//paste`, then `/function {ns}:map/figures`. The buttons and gates that take players to places keep the coordinates of the new world above, so they do not work here.",
                           f"Để dán bản đồ, cần plugin WorldEdit hoặc FAWE. Đặt `map/{ns}-spawn.schem` vào thư mục `schematics` của plugin, bật máy chủ, đứng tại nơi người chơi sẽ xuất hiện rồi gõ `//schem load {ns}-spawn.schem`, `//paste`, và `/function {ns}:map/figures`. Các nút và cổng dịch chuyển dùng tọa độ của thế giới mới ở trên nên không dùng được ở đây."),
                         join])]
    else:
        ways = ["## " + T("Install", "Cài đặt"), "", *number([*begin, T(f"Copy `{ns}-data.zip` into the folder `datapacks` of your main world (usually `world/datapacks`).", f"Chép `{ns}-data.zip` vào thư mục `datapacks` của thế giới chính (thường là `world/datapacks`)."), *pack, T("Start the server.", "Bật máy chủ."), join])]
    land = has_map and mckit_land.wanted(project)
    if land:
        ways = mckit_land.ways(project, T, begin, pack, join)
    gates = [gate_text(g, T) for g in state["facts"].get("gates", [])]
    lines = [f"# {project.name}: " + T("installation", "hướng dẫn cài đặt"), "", for_whom(version, sha, T), "",
             *ways, "",
             "## " + T("Commands", "Lệnh"), ""]
    if "dialog" in parts:
        lines.append(f"- `/trigger {ns}.menu` " + T("opens the menu, for every player.", "mở menu, người chơi nào cũng dùng được."))
    if "pack" in parts:
        lines.append(f"- `/function {ns}:start/kit` " + T("gives one of everything.", "nhận mỗi món một cái để thử."))
    lines += ["- " + T("All others: `COMMANDS.md`. For plugin authors: `plugin-strings.json`.", "Các lệnh khác: xem `COMMANDS.md`. Dành cho người viết plugin: `plugin-strings.json`."), "",
              "## " + T("Good to know", "Cần biết"), "",
              *(["- " + x for x in mckit_land.good_to_know(project, T)] if land else [("- " + T("**The map is protected by the game mode.** Part 2 of `server.properties.txt` sets `gamemode=adventure`: players can walk, click and fight, but cannot break or place blocks. You build in creative: `/gamemode creative`. Should players dig somewhere, protect the spawn with a plugin such as WorldGuard first and then change that line to `survival`.",
                          "**Bản đồ được bảo vệ bằng chế độ chơi.** Phần 2 của `server.properties.txt` đặt `gamemode=adventure`: người chơi đi lại, bấm và đánh nhau được, nhưng không phá hay đặt khối được. Bạn xây bằng chế độ sáng tạo: `/gamemode creative`. Nếu muốn cho người chơi đào ở nơi khác, hãy bảo vệ khu spawn bằng plugin như WorldGuard trước, rồi mới đổi dòng đó thành `survival`.")),
                 "- " + T("In the new world no monsters and animals appear by themselves; those of the quests and bosses do. Back to normal: `/gamerule spawn_mobs true`.", "Trong thế giới mới, quái và thú không tự xuất hiện; quái của nhiệm vụ và boss vẫn có. Muốn như thường: `/gamerule spawn_mobs true`.")] if has_map else []),
              *(["- " + T("**Gates.** Players step into the light. ", "**Cổng.** Người chơi bước vào vùng sáng là đi. ") + " ".join(gates)] if gates else []),
              "- " + T("The resource pack changes the look of buttons and the Escape menu while a player is on your server. Players without the pack get plain, working menus.", "Gói tài nguyên đổi giao diện nút bấm và menu Esc khi người chơi ở trong máy chủ. Người không tải gói vẫn có menu thường, dùng được."),
              *(["- " + T("**Nobody can join?** Since 26.3 a new server lets in only the players on its list. Type `whitelist off` into the server console, or `whitelist add NAME` for every friend.", "**Không ai vào được?** Từ bản 26.3, máy chủ mới chỉ cho người có tên trong danh sách vào. Gõ `whitelist off` trong bảng điều khiển, hoặc `whitelist add TenNguoiChoi` cho từng người.")] if version != MINECRAFT else []),
              "- " + T("New versions: stop the server, replace the files, start it. `/reload` is not enough, because menus and armour effects load at the start.", "Khi có bản mới: tắt máy chủ, thay tệp, rồi bật lại. Chỉ `/reload` là chưa đủ, vì menu và hiệu ứng giáp được nạp khi khởi động."),
              "- " + T("After every change of the resource pack replace its SHA-1 too, or players keep the old one.", "Mỗi lần thay gói tài nguyên phải thay cả SHA-1, nếu không người chơi vẫn giữ bản cũ."), "",
              "## " + T("Tested", "Đã kiểm thử"), "", *(f"- {x}" for x in (ja if vi else yes) or [T("Nothing yet.", "Chưa có gì.")]), "", "## " + T("Not tested", "Chưa kiểm thử"), "", *(f"- {x}" for x in (nein if vi else no)), "", CREDIT, ""]
    return "\n".join(lines)


def gate_text(gate: dict, T) -> str:
    """What one gate does, for the installation guide."""
    return {"open": T(f"{gate['label']}: has no target yet and says so to the player.", f"{gate['label']}: chưa có đích, người chơi sẽ được báo là cổng chưa mở."),
            "server": T(f"{gate['label']}: asks, then moves the player to the server `{gate.get('server')}`; this needs a proxy (Velocity or BungeeCord) that knows this name.", f"{gate['label']}: hỏi rồi đưa người chơi sang máy chủ `{gate.get('server')}`; cần proxy (Velocity hoặc BungeeCord) có tên máy chủ này."),
            }.get(gate["kind"], T(f"{gate['label']}: leads to `{gate['target']}`.", f"{gate['label']}: dẫn tới `{gate['target']}`."))


def needs_pack(project: Project) -> bool:
    """A project with a map alone has a pack too, but nothing in it that a player would see."""
    with zipfile.ZipFile(project.root / project.results / f"{project.ns}-resources.zip") as z:
        return any(n.startswith("assets/") and "/lang/" not in n for n in z.namelist())


# ---------------------------------------------------------------- a finished server
PACK_LINK = "http\\://127.0.0.1\\:{port}/pack.zip"

START_SH = """#!/bin/sh
# Starts the server. Stop it by typing  stop  in this window.
# Khoi dong may chu. Muon tat thi go  stop  vao cua so nay.
MEMORY=2G

cd "$(dirname "$0")" || exit 1
good() {{ v=$("$1" -version 2>&1 | sed -n 's/.*version "\\([0-9]*\\).*/\\1/p' | head -n 1); [ "${{v:-0}}" -ge {java} ]; }}
JAVA=
IFS='
'
for j in "$JAVA_HOME/bin/java" "$(command -v java)" $(find "${{XDG_CACHE_HOME:-$HOME/.cache}}/minecraftkit/java" "$HOME/Library/Caches/minecraftkit/java" -path '*/bin/java' 2>/dev/null); do
  if [ -z "$JAVA" ] && [ -x "$j" ] && good "$j"; then JAVA=$j; fi
done
unset IFS
if [ -z "$JAVA" ]; then
  echo "Java {java} is missing. Get it here, install it and start again:  https://adoptium.net/temurin/releases/?version={java}"
  echo "Chua co Java {java}. Tai va cai o dia chi tren, roi chay lai."
  [ -t 0 ] && read -r _
  exit 1
fi
if ! grep -qs '^eula=true' eula.txt; then
  echo "Minecraft servers may only run when you accept the Minecraft EULA: https://aka.ms/MinecraftEULA"
  echo "Ban phai dong y voi dieu khoan cua Minecraft (dia chi tren) thi may chu moi duoc chay."
  printf 'Type yes and press Enter / Go yes roi bam Enter: '
  read -r answer
  case "$answer" in [Yy]*) echo "eula=true" > eula.txt ;; *) exit 1 ;; esac
fi
WEB=
if [ -f pack/pack.zip ] && grep -q '^resource-pack=.*127\\.0\\.0\\.1' server.properties; then
  "$JAVA" -m jdk.httpserver -b 127.0.0.1 -p {port} -d "$PWD/pack" >/dev/null 2>&1 &
  WEB=$!
  trap 'kill "$WEB" 2>/dev/null' EXIT
  trap 'exit 1' INT TERM HUP
fi
"$JAVA" -Xms512M "-Xmx$MEMORY" -jar paper.jar --nogui
[ -t 0 ] && {{ printf 'The server is off. Press Enter. / May chu da tat, bam Enter.'; read -r _; }}
exit 0
"""

START_BAT = """@echo off
rem Starts the server. Stop it by typing  stop  in this window.
rem Khoi dong may chu. Muon tat thi go  stop  vao cua so nay.
setlocal
set MEMORY=2G
chcp 65001 >nul
cd /d "%~dp0"
title {ns}
set "JAVA="
if defined JAVA_HOME call :test "%JAVA_HOME%\\bin\\java.exe"
for /f "delims=" %%J in ('where java 2^>nul') do call :test "%%J"
for /f "delims=" %%J in ('dir /b /s "%LOCALAPPDATA%\\minecraftkit\\java\\java.exe" 2^>nul') do call :test "%%J"
if defined JAVA goto eula
echo Java {java} is missing. Get it on the page that opens now, install it and start again.
echo Chua co Java {java}. Tai va cai tu trang web vua mo, roi chay lai.
start "" "https://adoptium.net/temurin/releases/?version={java}"
pause
exit /b 1

:eula
findstr /b /c:"eula=true" eula.txt >nul 2>nul
if not errorlevel 1 goto run
echo Minecraft servers may only run when you accept the Minecraft EULA: https://aka.ms/MinecraftEULA
echo Ban phai dong y voi dieu khoan cua Minecraft (dia chi tren) thi may chu moi duoc chay.
set "ANSWER="
set /p "ANSWER=Type yes and press Enter / Go yes roi bam Enter: "
if /i not "%ANSWER:~0,1%"=="y" exit /b 1
>eula.txt echo eula=true

:run
findstr /r "^resource-pack=.*127\\.0\\.0\\.1" server.properties >nul 2>nul
if errorlevel 1 goto server
if exist pack\\pack.zip start "{ns} pack" /min /d "%CD%\\pack" "%JAVA%" -m jdk.httpserver -b 127.0.0.1 -p {port}
:server
"%JAVA%" -Xms512M -Xmx%MEMORY% -jar paper.jar --nogui
for /f "tokens=5" %%P in ('netstat -ano -p tcp ^| findstr /r /c:"127\\.0\\.0\\.1:{port} .*0\\.0\\.0\\.0:0 "') do taskkill /f /pid %%P /fi "IMAGENAME eq java.exe" >nul 2>nul
echo The server is off. / May chu da tat.
pause
exit /b 0

:test
if defined JAVA exit /b 0
if not exist "%~1" exit /b 0
set "TOLD="
call :ask "%~1"
if defined TOLD exit /b 0
rem Java cannot run from a folder with accents. It is copied once to a folder without them.
rem Only a whole Java is copied, never the folder of a stray java.exe such as C:\\Windows.
if exist "%~dp1..\\lib\\modules" for %%H in ("%~dp1..") do call :plain "%%~fH"
exit /b 0

:plain
if exist "%ProgramData%\\mckit\\java-{java}\\bin\\java.exe" call :ask "%ProgramData%\\mckit\\java-{java}\\bin\\java.exe"
if defined JAVA exit /b 0
echo Java gets a place without accents, only this time ... / Dang chuan bi Java, chi mot lan nay ...
robocopy "%~1" "%ProgramData%\\mckit\\java-{java}" /MIR /NFL /NDL /NJH /NJS /NP >nul
call :ask "%ProgramData%\\mckit\\java-{java}\\bin\\java.exe"
exit /b 0

:ask
for /f "tokens=2,3" %%A in ('^""%~1" -version 2^>^&1^"') do if "%%A"=="version" for /f "delims=." %%M in ("%%~B") do if %%M GEQ {java} (call :works "%~1") else set "TOLD=yes"
exit /b 0

:works
"%~1" --list-modules >nul 2>nul
if errorlevel 1 exit /b 0
set "TOLD=yes"
set "JAVA=%~1"
exit /b 0
"""


def server_folder(project: Project) -> Path:
    """Beside the project, because it lives on: people play in it, while the folders inside a project are made again."""
    return project.root.parent / f"{project.root.name}-server"


def in_use(folder: Path) -> bool:
    """A running server holds a lock on its world."""
    lock = folder / "world" / "session.lock"
    if not lock.is_file():
        return False
    try:
        with lock.open("r+b") as f:
            if os.name == "nt":
                f.read(1)                                               # refused while another program has it locked
            else:
                import fcntl
                fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except OSError:
        return True


def how_to(project: Project, state: dict, link: str | None, vi: bool) -> str:
    T = (lambda en, vn: vn) if vi else (lambda en, vn: en)
    has_map, ns, version = "map" in state["parts"], project.ns, mckit_version.of(project)
    lines = [project.name.upper(), "", T("START", "KHỞI ĐỘNG"),
             T("1. Double-click start.bat (Windows) or start.command (Mac). On Linux: sh start.sh", "1. Bấm đúp vào start.bat (Windows) hoặc start.command (Mac). Trên Linux: sh start.sh"),
             T("2. The first time it asks about the Minecraft EULA: type yes. Then it loads for one or two minutes, and needs the internet once.", "2. Lần đầu, cửa sổ hỏi về điều khoản Minecraft: gõ yes. Sau đó chờ một đến hai phút; lần đầu cần có mạng."),
             T(f"3. When a line with  Done  appears: open Minecraft Java {version}, Multiplayer, Direct Connection, type  localhost", f"3. Khi thấy dòng có chữ  Done : mở Minecraft Java {version}, chọn Multiplayer (Chơi mạng), Direct Connection (Kết nối trực tiếp), gõ  localhost"),
             T("4. Accept the resource pack.", "4. Đồng ý tải gói tài nguyên."),
             T("5. Make yourself the owner: type into the server window  op YourName", "5. Cho mình quyền chủ máy chủ: gõ vào cửa sổ máy chủ  op TenCuaBan"),
             T("Stop it by typing  stop  in that window. Do not just close it.", "Muốn tắt thì gõ  stop  vào cửa sổ đó. Đừng bấm dấu X."), "",
             T("FRIENDS", "BẠN BÈ VÀO CHƠI")]
    if link:
        lines.append(T(f"The resource pack comes from {link}. After a change of the pack, upload the new one and make this folder again.", f"Gói tài nguyên được tải từ {link}. Khi gói thay đổi, tải bản mới lên và tạo lại thư mục này."))
    else:
        lines += [T("So far only you see the full look, because the resource pack comes from this computer. For friends upload  pack/pack.zip  to a place with a direct download link, then let your assistant run:", "Hiện chỉ mình bạn thấy đủ giao diện, vì gói tài nguyên nằm trên máy này. Để bạn bè cũng thấy: tải  pack/pack.zip  lên nơi có đường dẫn tải trực tiếp, rồi nhờ trợ lý chạy:"),
                  "   mckit ship --server --pack-url https://..."]
    lines += [T("In the same house they type the address of this computer, for example 192.168.1.20. From outside your router has to forward port 25565, or you put this whole folder on a rented server.", "Cùng nhà thì gõ địa chỉ của máy này, ví dụ 192.168.1.20. Ở ngoài thì phải mở cổng 25565 trên router, hoặc đưa cả thư mục này lên máy chủ thuê."),
              *([T("Everybody who knows the address can join. Only for friends: type  whitelist on  into the server window, then  whitelist add FriendName  for each of them, yourself too.", "Ai biết địa chỉ đều vào được. Muốn chỉ bạn bè vào: gõ  whitelist on  vào cửa sổ máy chủ, rồi  whitelist add TenBanBe  cho từng người, kể cả bạn.")] if version != MINECRAFT else []), "",
              T("GOOD TO KNOW", "CẦN BIẾT")]
    if has_map and mckit_land.wanted(project):
        lines += mckit_land.good_to_know(project, T)
    elif has_map:
        lines.append(T("Nobody can break the map: new players are in adventure mode. You build with  /gamemode creative . If players shall dig somewhere, protect the spawn with a plugin such as WorldGuard before you change gamemode in server.properties.", "Không ai phá được bản đồ: người chơi ở chế độ phiêu lưu (adventure). Bạn xây bằng  /gamemode creative . Nếu muốn cho đào ở nơi khác, hãy bảo vệ khu spawn bằng plugin như WorldGuard trước khi đổi gamemode trong server.properties."))
    if "dialog" in state["parts"]:
        lines.append(T(f"/trigger {ns}.menu  opens the menu.", f"/trigger {ns}.menu  mở menu."))
    lines += [T("Everything of the server is in this folder. A copy of it is a backup; make one while the server is off.", "Mọi thứ của máy chủ nằm trong thư mục này. Chép cả thư mục là có bản sao lưu; hãy chép khi máy chủ đã tắt."),
              T("More memory: change  MEMORY=2G  at the top of the start file.", "Cần thêm bộ nhớ: sửa  MEMORY=2G  ở đầu tệp start."), "", CREDIT, ""]
    return "\r\n".join(lines)


def other_version(folder: Path, version: str) -> str | None:
    """The project moved to another version since this finished server ran. Going forth the server takes its worlds over for good, so the whole folder is copied first; going back that copy
    takes its place again. Returns a sentence for the user."""
    ran = world_folders.server_version(folder) if (folder / "world").is_dir() else None
    if not ran or ran == version:
        return None
    beside = lambda v: folder.with_name(f"{folder.name}-{v}")
    if mc_versions.order(version) > mc_versions.order(ran):
        copy, number = beside(ran), 1
        while copy.exists():
            number += 1
            copy = folder.with_name(f"{folder.name}-{ran}-{number}")
        size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
        if shutil.disk_usage(folder).free < size * 2 + 2**29:
            raise Stop(f"The finished server ran Minecraft {ran}. Before it goes to {version} its folder has to be copied, and the disk has no room for {size / 2**20:.0f} MB more.", "Ask the user to make room, or to move old copies of the server to another disk. Nothing was changed.")
        shutil.copytree(folder, copy)
        return f"The finished server goes from Minecraft {ran} to {version}. Its world is rebuilt at the next start, which takes half a minute longer. The way back is a copy of the whole folder: {copy}"
    copy = beside(version)
    if not (copy / MARK).is_file():
        raise Stop(f"The finished server ran Minecraft {ran}; a server of {version} cannot open its world, and there is no copy from before ({copy}).", f"Rename {folder} to keep it, then run this again: it makes a new server for {version}.")
    kept, number = beside(ran), 1
    while kept.exists():
        number += 1
        kept = folder.with_name(f"{folder.name}-{ran}-{number}")
    folder.rename(kept)
    copy.rename(folder)
    return f"The server of Minecraft {version} is back as it was before the move. What happened since then under {ran} is kept in {kept}"


def make_server(project: Project, state: dict, pack_url: str | None = None, paper: str | None = None) -> Path:
    """Write or renew the finished server. World, settings and plugin files that were changed there stay."""
    import mckit_deploy
    import mckit_try
    folder, ns, sha = server_folder(project), project.ns, state["facts"]["sha1"]
    if folder.is_dir() and any(folder.iterdir()) and not (folder / MARK).is_file():
        raise Stop(f"{folder} exists but was not made by mckit, so nothing in it was changed.", "Rename that folder and run this again.")
    if in_use(folder):
        raise Stop("The finished server is running.", "Type  stop  in its window, then run this again.")
    if pack_url:
        mckit_deploy.check_link(pack_url, sha)
    version, need = mckit_version.of(project), mckit_version.java(mckit_version.of(project))
    java, have = mckit_version.java_tool("java", need)
    if have < need:
        raise Stop(f"A server needs Java {need}.", f"Get it, no administrator rights needed: {command('prepare --java')}")
    jar, _ = mckit_try.paper(paper, java, version)
    if note := other_version(folder, version):
        say(note)
    folder.mkdir(exist_ok=True)
    (folder / MARK).write_text("A finished server made by mckit. mckit renews its pack, plugins and data pack here; the world and your settings stay.\n", encoding="utf-8", newline="\n")
    _, note = mckit_try.install(project, state, folder, False, real=True)
    if note:
        say(note)
    if "map" in state["parts"] and not mckit_land.wanted(project):
        name = f"{ns}-first-start.zip"
        shutil.copyfile(project.root / project.results / "map" / f"{ns}_spawn" / "datapacks" / name, folder / "world" / "datapacks" / name)
    (folder / "pack").mkdir(exist_ok=True)
    shutil.move(folder / "pack.zip", folder / "pack" / "pack.zip")
    shutil.copyfile(jar / "paper.jar", folder / "paper.jar")
    port = 8100 + int(digest(ns)[:6], 16) % 800                         # the same every time, and rarely the same as that of another project
    link = pack_url.replace(":", "\\:") if pack_url else PACK_LINK.format(port=port)
    pack = {"resource-pack": link, "resource-pack-sha1": sha, "resource-pack-id": str(uuid.UUID(sha[:32]))}
    settings = folder / "server.properties"
    if settings.is_file():
        natural = {k: v for k, v in mckit_land.settings().items() if k.startswith("gener") or k == "level-type"} if mckit_land.wanted(project) else {}
        settings.write_text(mckit_deploy.change_lines(settings.read_text(encoding="latin-1"), {**pack, **natural}), encoding="latin-1", newline="\n")
    else:
        world = mckit_try.properties(project, state, 25565, 25575, "", 0, False)
        lines = {k: v for k, v in mckit_deploy.lines_of(world).items() if k not in ("server-ip", "enable-rcon", "rcon.port", "rcon.password", "pause-when-empty-seconds", "sync-chunk-writes", "simulation-distance")}
        lines |= {**pack, "motd": mckit_try.slug_text(project.name), "gamemode": "adventure" if "map" in state["parts"] else "survival", "max-players": "20", "enable-command-block": "false"}
        settings.write_text("".join(f"{k}={v}\n" for k, v in lines.items()), encoding="latin-1", errors="replace", newline="\n")
    accepted = project.root / "server" / "eula.txt"
    if accepted.is_file() and "eula=true" in accepted.read_text() and not (folder / "eula.txt").exists():
        shutil.copyfile(accepted, folder / "eula.txt")                  # the user said yes to it for this project
    for name, text, end in (("start.sh", START_SH, "\n"), ("start.command", START_SH, "\n"), ("start.bat", START_BAT, "\r\n")):
        file = folder / name
        own = re.search(r"^(?:set )?MEMORY=(\d+[GMgm])\s*$", file.read_text(encoding="utf-8", errors="replace"), re.M) if file.is_file() else None
        text = text.format(ns=ns, port=port, java=need).replace("MEMORY=2G", f"MEMORY={own[1] if own else '2G'}", 1)      # the user may have given it more
        file.write_text(text, encoding="ascii", newline=end)
        file.chmod(0o755)
    (folder / "START-HERE.txt").write_text(how_to(project, state, pack_url, False), encoding="utf-8", newline="")
    if "vi" in project.languages:
        (folder / "BAT-DAU.txt").write_text(how_to(project, state, pack_url, True), encoding="utf-8-sig", newline="")
    return folder


def ship(project: Project, state: dict, force: bool, server: bool = False, pack_url: str | None = None, paper: str | None = None) -> int:
    import mckit_build
    import mckit_check
    found, skipped = mckit_check.findings(project, state)
    count = {k: sum(f["level"] == k for f in found) for k in mckit_check.ORDER}
    if count["error"] and not force:
        first = next(f for f in found if f["level"] == "error")
        raise Stop(f"{count['error']} thing{'s' * (count['error'] > 1)} would break in the game, first: {first['problem']}", f"See all with {command('check')}. Packing it anyway: {command('ship --force')}")
    state = project.state()
    state.setdefault("done", {})["check"] = state["joined"]
    state["check"] = {**count, "skipped": skipped}
    dist, ns, sha = project.root / project.results, project.ns, state["facts"]["sha1"]
    lines = [] if not needs_pack(project) else ["# Part 1: the resource pack. Replace the address with your own download link. Keep the \\ before the colon.", f"resource-pack=https\\://example.com/{ns}-resources.zip", f"resource-pack-sha1={sha}", "require-resource-pack=false"]
    if "map" in state["parts"] and mckit_land.wanted(project):
        lines += ["", *mckit_land.properties_text(project)]
    elif "map" in state["parts"]:
        lines += ["", "# Part 2: only when the map becomes a new world", f"level-name={ns}_spawn", "level-type=minecraft\\:flat", 'generator-settings={"layers"\\:[{"block"\\:"minecraft\\:air","height"\\:1}],"biome"\\:"minecraft\\:plains"}', "generate-structures=false", "spawn-protection=0", "# adventure: players cannot break or place blocks, so the map stays whole", "gamemode=adventure"]
    (dist / "server.properties.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    text = guide(project, state, False)
    (dist / "INSTALL.md").write_text(text, encoding="utf-8", newline="\n")
    if "vi" in project.languages:
        (dist / "INSTALL.vi.md").write_text(guide(project, state, True), encoding="utf-8", newline="\n")
    name = f"{ns}-{mckit_version.of(project)}.zip"
    (dist / name).unlink(missing_ok=True)
    files = {f"{ns}/{f.relative_to(dist).as_posix()}": f.read_bytes() for f in files_in(dist) if f.name not in (MARK, name)}
    mckit_build.write_zip(dist / name, files)
    state.setdefault("done", {})["ship"] = state["joined"]
    write_json(project.root / "build" / "state.json", state)
    yes, no, _, _ = facts(project, state)
    say(f"Package: {dist / name}   {(dist / name).stat().st_size / 1024:.0f} KB")
    for f in sorted(files):
        if "/region/" not in f:
            say(f"  {f.split('/', 1)[1]}")
    say("\nTested:\n" + "\n".join(f"  {x}" for x in yes) + "\nNot tested:\n" + "\n".join(f"  {x}" for x in no))
    if gates := mckit_build.gate_line(state):
        say(f"\n{gates}")
    if "map" in state["parts"]:
        say("\nThe map is protected by gamemode=adventure: players cannot break it. Tell the user; you build with /gamemode creative.")
        if mckit_land.wanted(project):
            say("The gate Survival leads into a real survival land with monsters, Nether and End. /trigger " + ns + ".spawn leads back. References: references/survival-land.md")
        elif mckit_land.named(project.theme.get("name", ""), project.name):
            say('The wish names survival, but this project has no survival land: only the spawn. Write "land": true in mckit.json and run this again.')
    if server or pack_url:
        folder = make_server(project, state, pack_url, paper)
        say(f"\nFinished server: {folder}\n  start.bat (Windows), start.command (Mac) or start.sh starts it, then join localhost. The user reads START-HERE.txt" + (" or BAT-DAU.txt" if "vi" in project.languages else "") + ".")
        if not pack_url:
            say(f"  The full look is for this computer so far. For friends: upload pack/pack.zip, then {command('ship --server --pack-url https://...')}")
        return 0
    say(f"\nNext: a finished server that starts with a double click: {command('ship --server')}\nOr install it on the server they have, step by step in {dist / 'INSTALL.md'}. Make a backup of that server first.")
    return 0


