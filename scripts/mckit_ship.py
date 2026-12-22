"""mckit ship: INSTALL.md in the project's languages, the lines for server.properties, and one zip with everything."""
from __future__ import annotations


from mckit_project import MARK, MINECRAFT, Project, Stop, command, files_in, say, write_json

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
            nein.append(f"Chưa kiểm tra: {s}.")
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


def guide(project: Project, state: dict, vi: bool) -> str:
    ns, parts, sha = project.ns, state["parts"], state["facts"]["sha1"]
    has_map, has_jar = "map" in parts, bool(parts.get("plugin", {}).get("result", {}).get("jar"))
    T = (lambda en, vn: vn) if vi else (lambda en, vn: en)
    yes, no, ja, nein = facts(project, state)
    server = {"paper": "Paper", "purpur": "Purpur", "vanilla": T("the vanilla server", "máy chủ vanilla")}[project.platform]
    console = T("Type it into the server console without the slash, or in the game as operator.", "Gõ trong bảng điều khiển máy chủ (không có dấu /), hoặc trong game nếu bạn là operator.")
    begin = [T(f"Stop the server and make a backup of its whole folder. The server has to be {server} {MINECRAFT}.", f"Tắt máy chủ và sao lưu toàn bộ thư mục. Máy chủ phải là {server} {MINECRAFT}.")]
    if has_jar:
        begin.append(T("Copy the jar from `plugins/` into the `plugins/` folder of the server.", "Chép tệp jar trong `plugins/` vào thư mục `plugins/` của máy chủ."))
    pack = T(f"Upload `{ns}-resources.zip` to a place with a direct download link (your web space, or a file of a GitHub release). Opening the link in a browser must download the zip at once. Then open `server.properties` of the server and change these lines as shown in part 1 of `server.properties.txt`, with your link. The lines exist already; replace them, do not add them twice. Without this step everything works, but looks plain.",
             f"Tải `{ns}-resources.zip` lên nơi có đường dẫn tải trực tiếp (web của bạn, hoặc tệp trong GitHub Releases). Mở đường dẫn bằng trình duyệt thì phải tải về ngay. Sau đó mở `server.properties` của máy chủ và sửa các dòng theo phần 1 của `server.properties.txt`, điền đường dẫn của bạn. Các dòng này đã có sẵn: hãy thay thế, đừng thêm lần hai. Bỏ qua bước này thì mọi thứ vẫn chạy, chỉ là giao diện trơn.")
    join = T("Join, accept the resource pack" + (f" and type `/trigger {ns}.menu`" if "dialog" in parts else "") + ".",
             "Vào game, đồng ý tải gói tài nguyên" + (f" và gõ `/trigger {ns}.menu`" if "dialog" in parts else "") + ".")
    number = lambda items: [f"{i}. {s}" for i, s in enumerate(items, 1)]
    if has_map:
        x, y, z = parts["map"]["result"]["spawn"]
        ways = ["## " + T("Install with the map as a new world (easiest)", "Cài với bản đồ là một thế giới mới (dễ nhất)"), "", T("Your old world stays in its folder and is only no longer loaded.", "Thế giới cũ vẫn nằm nguyên trong thư mục của nó, chỉ là không được nạp nữa."), "",
                *number([*begin, T(f"Copy the folder `map/{ns}_spawn` into the server folder, next to `server.properties`. It already holds the menus.", f"Chép thư mục `map/{ns}_spawn` vào thư mục máy chủ, cạnh tệp `server.properties`. Trong đó đã có sẵn các menu."),
                         T("In `server.properties` change the lines of part 2 of `server.properties.txt`.", "Trong `server.properties`, sửa các dòng theo phần 2 của `server.properties.txt`."), pack,
                         T(f"Start the server and run once: `/function {ns}:map/setup`. {console} It sets the arrival point to {x} {y} {z} and places the figures.", f"Bật máy chủ và chạy một lần: `/function {ns}:map/setup`. {console} Lệnh này đặt điểm xuất hiện tại {x} {y} {z} và dựng các nhân vật."), join]), "",
                "## " + T("Or: into the world you have", "Hoặc: đưa vào thế giới đang có"), "",
                *number([*begin, T(f"Copy `{ns}-data.zip` into the folder `datapacks` of your main world (usually `world/datapacks`).", f"Chép `{ns}-data.zip` vào thư mục `datapacks` của thế giới chính (thường là `world/datapacks`)."), pack,
                         T(f"For the map you need the plugin WorldEdit or FAWE. Put `map/{ns}-spawn.schem` into its folder `schematics`, start the server, stand where players shall arrive and type `//schem load {ns}-spawn.schem`, then `//paste`, then `/function {ns}:map/figures`. The buttons that take players to places keep the coordinates of the new world above, so they do not fit here.",
                           f"Để dán bản đồ, cần plugin WorldEdit hoặc FAWE. Đặt `map/{ns}-spawn.schem` vào thư mục `schematics` của plugin, bật máy chủ, đứng tại nơi người chơi sẽ xuất hiện rồi gõ `//schem load {ns}-spawn.schem`, `//paste`, và `/function {ns}:map/figures`. Các nút dịch chuyển tới địa điểm dùng tọa độ của thế giới mới ở trên nên không khớp ở đây."),
                         join])]
    else:
        ways = ["## " + T("Install", "Cài đặt"), "", *number([*begin, T(f"Copy `{ns}-data.zip` into the folder `datapacks` of your main world (usually `world/datapacks`).", f"Chép `{ns}-data.zip` vào thư mục `datapacks` của thế giới chính (thường là `world/datapacks`)."), pack, T("Start the server.", "Bật máy chủ."), join])]
    lines = [f"# {project.name}: " + T("installation", "hướng dẫn cài đặt"), "", T(f"For Minecraft Java {MINECRAFT}. Resource pack SHA-1: `{sha}`", f"Dành cho Minecraft Java {MINECRAFT}. SHA-1 của gói tài nguyên: `{sha}`"), "",
             *ways, "",
             "## " + T("Commands", "Lệnh"), ""]
    if "dialog" in parts:
        lines.append(f"- `/trigger {ns}.menu` " + T("opens the menu, for every player.", "mở menu, người chơi nào cũng dùng được."))
    if "pack" in parts:
        lines.append(f"- `/function {ns}:start/kit` " + T("gives one of everything.", "nhận mỗi món một cái để thử."))
    lines += ["- " + T("All others: `COMMANDS.md`. For plugin authors: `plugin-strings.json`.", "Các lệnh khác: xem `COMMANDS.md`. Dành cho người viết plugin: `plugin-strings.json`."), "",
              "## " + T("Good to know", "Cần biết"), "",
              "- " + T("The resource pack changes the look of buttons and the Escape menu while a player is on your server. Players without the pack get plain, working menus.", "Gói tài nguyên đổi giao diện nút bấm và menu Esc khi người chơi ở trong máy chủ. Người không tải gói vẫn có menu thường, dùng được."),
              "- " + T("New versions: stop the server, replace the files, start it. `/reload` is not enough, because menus and armour effects load at the start.", "Khi có bản mới: tắt máy chủ, thay tệp, rồi bật lại. Chỉ `/reload` là chưa đủ, vì menu và hiệu ứng giáp được nạp khi khởi động."),
              "- " + T("After every change of the resource pack replace its SHA-1 too, or players keep the old one.", "Mỗi lần thay gói tài nguyên phải thay cả SHA-1, nếu không người chơi vẫn giữ bản cũ."), "",
              "## " + T("Tested", "Đã kiểm thử"), "", *(f"- {x}" for x in (ja if vi else yes) or [T("Nothing yet.", "Chưa có gì.")]), "", "## " + T("Not tested", "Chưa kiểm thử"), "", *(f"- {x}" for x in (nein if vi else no)), "", CREDIT, ""]
    return "\n".join(lines)


def ship(project: Project, state: dict, force: bool) -> int:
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
    lines = ["# Part 1: the resource pack. Replace the address with your own download link. Keep the \\ before the colon.", f"resource-pack=https\\://example.com/{ns}-resources.zip", f"resource-pack-sha1={sha}", "require-resource-pack=false"]
    if "map" in state["parts"]:
        lines += ["", "# Part 2: only when the map becomes a new world", f"level-name={ns}_spawn", "level-type=minecraft\\:flat", 'generator-settings={"layers"\\:[{"block"\\:"minecraft\\:air","height"\\:1}],"biome"\\:"minecraft\\:plains"}', "generate-structures=false", "spawn-protection=0"]
    (dist / "server.properties.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    text = guide(project, state, False)
    (dist / "INSTALL.md").write_text(text, encoding="utf-8", newline="\n")
    if "vi" in project.languages:
        (dist / "INSTALL.vi.md").write_text(guide(project, state, True), encoding="utf-8", newline="\n")
    name = f"{ns}-{MINECRAFT}.zip"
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
    say(f"\nNext: install it on the real server, step by step in {dist / 'INSTALL.md'}. Make a backup of that server first.")
    return 0


