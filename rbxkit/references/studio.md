# With Roblox Studio: from "I have a Windows computer" to playing the own game

Read this when Studio is on the computer, or can be. Without it: `without-studio.md`. Both roads use the same files.

Nothing here was tried by the makers of the kit with a real Studio: they have none. The names of the tools were compared with a list recorded from a running Studio on 20 December 2026, the buttons with the official pages of 18 December. When a screen looks different, the screen is right: ask the person what stands there.

## The road in seven steps

Say one step at a time and wait for the answer.

| | The person | The assistant |
|---|---|---|
| 1 | Windows 10 or newer, or a Mac. 8 GB of memory are good, 3 GB the least (`account.studio-memory`). A phone or a tablet is not enough | `rbx studio` says what is there and names **one** thing that is missing |
| 2 | Opens https://create.roblox.com/docs/studio/setup, presses "Download Studio", starts the file, signs in with the Roblox account. It is free (`account.studio-free`). No account yet: `account.md` | waits |
| 3 | Opens Studio and in it any place, for example Baseplate | `rbx make`, then `rbx studio open` shows the game of this project. No connection yet? Then a double click on the file `out/NAME.rbxl`, or the entry for opening a file in the menu File |
| 4 | Presses F5 (the button is called Test) and runs around. Shift + F5 ends it | asks: What did you see first? What did you want to do? |
| 5 | Unlocks the door for assistants, once (next part) | `rbx studio switch` prints the steps, also with the Vietnamese names |
| 6 | Says yes | `rbx studio connect` tells the assistant where Studio is |
| 7 | | `rbx studio play` plays the game, looks at errors of both sides, takes a picture |

Steps 5 and 6 are comfort. A person who only wants to play is finished after step 4.

## The one switch, in words for a child

"Studio has a door for helpers like me. At first it is locked. You unlock it once, then I can look into the game you have open and try it. You can lock it again with the same switch."

1. In Studio, with a place open, find the window **Assistant** (Trợ lý).
2. Click the three dots **...** in it, then **Manage MCP Servers** (Quản lý máy chủ MCP).
3. Turn on **Enable Studio as MCP server** (Kích hoạt Studio làm máy chủ MCP).
4. Below is **Quick connect** (Kết nối nhanh): turn on the name of the assistant. A green dot means connected.

What to say about it honestly: programs on this computer can then see and change every place this account opens in Studio (`studio.switch`). Studio works with the real saved data of a published game (`studio.live-data`), so tests belong into a second, private game.

## What the kit does with Studio

| Command | What happens |
|---|---|
| `rbx studio` | What is there, what is missing, which places are open, whether the tools have changed |
| `rbx studio connect` | Writes the entry for Claude Code, Codex, Cursor, Gemini CLI, Antigravity, Visual Studio Code or Claude Desktop, after a yes. The old file is kept beside it. `--assistant NAME` chooses |
| `rbx studio open` | Shows `out/NAME.rbxl`. A place of somebody else is never closed without `--close` |
| `rbx studio play 20` | Plays 20 seconds: does a figure stand, does it stay on the ground, errors of server and player's side, a picture |
| `rbx studio picture --views` | Pictures from all marked views; `--from x,y,z --to x,y,z` for one camera; `--player` for what the player sees |
| `rbx studio live` | Changed code appears in the open Studio while you work. `--stop` ends it |
| `rbx studio save "note"` | Like Ctrl+S. It never publishes (`studio.save-never-publishes`) |
| `rbx studio tools` | The live list of tools. It is asked anew each time; the notes in the kit are only a memory |

These commands work as soon as the switch is on, also when the assistant itself is not connected yet.

## One direction only

**The files are the truth.** What is changed in Studio by hand does not come back into the files and is gone after the next `rbx studio open`.
So the assistant changes files, then `rbx make`, then `rbx studio open`. When the person has moved something in Studio and likes it, he says what and where, and the assistant writes it into `./world/make.luau`.

`rbx studio live` sends only code. A change of the world needs `rbx make` and `rbx studio open`.

## Into the Roblox app: a private test game

1. In Studio: File > Publish. A window asks for name, picture, genre and text; `rbx ship page` has them ready. Save. The first save of a new place is always made by the person (`studio.first-save`).
2. A new game is private: only its maker can play it (`release.private-first`).
3. In Creator Hub (https://create.roblox.com/dashboard/creations) point at the game, three dots, Copy URL. This address opens the page of the game with the play button, on the computer and on the phone, signed in with the same account.
4. Friends before the release: File > Invite early testers, up to ten friends of similar age (`release.early-testers`). This needs the age check.

From Vietnam the page of the game did not open on 23 December 2026 (`vietnam.pages-tried`). Then playing in Studio is the way. The bar "Device Simulator" above the picture shows the game in the size of a phone (a beta function in December 2026; when it is missing: File > Beta Features).

## When something does not work

| What the person sees | Usual cause | What to do |
|---|---|---|
| `rbx studio`: "Studio does not answer" | No place is open, or the switch is off | Open any place, then the switch above |
| No button "Manage MCP Servers" | No place is open, or Studio is old | Open Baseplate; press Update in the upper right corner |
| It worked yesterday, today not | Studio has updated itself, or two assistants hold the line | Close the other assistant, start Studio again, wait ten seconds |
| Windows user name with a space or special letters | The start file `mcp.bat` stops there | `rbx studio connect` writes the program itself; after an update of Studio run it again |
| Pictures are black or missing | The window is minimized (`studio.not-minimized`) | Leave it open; it need not be in front |
| "Studio wants the person for this save" | First save, or a question on the screen | File > Save to Roblox by hand |
| Saving is refused | A test is running (`studio.no-save-while-playing`) | `rbx studio stop` |
| Publishing is refused | Team Create is on (`studio.no-publish-in-team-create`) | Close the shared session, then publish |

## Rights

The assistant starts with the level Balanced (`studio.rights-default`): MCP Permissions in the same menu. Leave it there. "Full access" is needed for nothing in this kit.
The server in Studio can send reports about itself to Roblox (`studio.feedback`). The kit does not use that.
