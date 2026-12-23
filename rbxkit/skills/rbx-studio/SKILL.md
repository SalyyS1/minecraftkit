---
name: rbx-studio
description: "Roblox Studio and the connection to the assistant: kết nối Claude với Studio, máy chủ MCP, mở studio không được, API key, cài đặt. Install or open Studio, connect Claude, Codex, Cursor or another AI by MCP, the AI does not show up or cannot connect, Claude Desktop config deleted, Studio is running but not found, connect again for each project, where a window or button is (Toolbox, Explorer, Output, undo), Team Create, saving the place, how to open the finished game, a key for Open Cloud. Errors of the game itself: rbx-fix."
---

# Studio and the connection

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`. You run everything you can; what only the person can press, say one click at a time, and wait.

Read `KIT/references/studio.md` for Windows and Mac, `KIT/references/without-studio.md` for everything else. When a screen looks different from the text, the screen is right: ask what stands there.

## Not needed for a beginning

The kit makes, draws and tests a game without Studio and without a connection. When connecting takes longer than ten minutes, say so and go on without: "I make the game as a file, you open it with a double click."

## Which case?

| They say | Do |
|---|---|
| "connect Claude to Studio" / "kết nối Studio" | `rbx studio`: it names the **one** thing that is missing. Then `rbx studio switch`, then `rbx studio connect` after a yes |
| "it says it can't connect", "Studio is running but not found" | see "No connection" |
| "there is no Quick connect", "no Manage MCP Servers" | a place must be open, and Studio up to date. `rbx studio connect` does the same without that button |
| "do I have to do this every time?" | no. The switch stays. After an update of Studio look at it once |
| "I deleted everything in the config" | nothing is lost in the game. `rbx studio connect --assistant claude-desktop` writes the entry again. Entries of other programs: look for a copy beside the file, else they are added again one by one |
| "what is developer mode, where do I edit it" | the person need not edit anything: `rbx studio connect` writes it and keeps the old file |
| "where is the Toolbox / Output" / "không thấy toolbox" | menu Window in Studio; the Toolbox also on the tab Home, the Output on the tab Script. Nothing there? No place is open |
| "how do I undo in Studio" | Ctrl+Z, also several times. Older versions: the version history of the place. In a project of the kit: `rbx undo` |
| "Studio does not open" / "mở studio không được" | restart the computer, install again from the official page, then the message on the screen, word for word. From Vietnam also `KIT/references/vietnam.md` |
| "several people at once", "Team Create" | `KIT/references/before-you-start.md`, part "Working with others"; who may do what: `KIT/references/safety.md`, part "Helpers and partners" |
| "phone", "iPad" | Studio runs only on Windows and Mac: `KIT/references/before-you-start.md` |
| "give the AI an API key" | two different things. For Studio no key is needed. For the way without Studio: `KIT/references/without-studio.md`, step 2. **Never into the chat** |

## No connection

In this order, one after the other, `rbx studio` after each:

1. Is Studio open **with a place in it**? The start page is not enough.
2. Is the switch on? `rbx studio switch` says where.
3. Only one assistant holds the line: close the others.
4. Close Studio and the assistant completely, first open Studio, then the assistant. Wait ten seconds.
5. Is the assistant a program on this computer? A page in the browser or an app on the phone cannot reach Studio.
6. `rbx studio connect` again: after an update of Studio the path may be another one.

Still nothing: work without the connection (above) and write down what `rbx studio` says.

## When it is connected

- `rbx studio open`, `rbx studio play 20`, `rbx studio picture --views`. The files are the truth: what is moved by hand in Studio does not come back.
- The list of tools changes every few weeks. Take it from `rbx studio tools`, never from memory.
- Before `execute_luau`, deleting or saving: say what happens. The game of a person has no second copy until you have made one.
- Studio works with the real saves of a published game. Tests belong into a private one.

## Hand over

"Studio answers: I see your place NAME", or the one click that is missing. Not a list of ten.
