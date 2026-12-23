---
name: rbx-fix
description: "Roblox: something is broken or wrong in a game. Bị lỗi, chữ đỏ, script không chạy, game lag, bấm play bị chết, block bị rời ra, mất tiền. Red text in the Output, a script that does nothing, a character that cannot move, floats, spins or dies at the start, parts that fall apart, a tool that vanishes, coins or data lost after rejoining, lag, low FPS, find all errors and repair them. Studio itself does not open or connect: rbx-studio. Friends cannot join, game unavailable: rbx-release."
---

# Repair

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person hears the cause in one sentence, in their own language.

**The cause first.** Do not change anything before you can say in one sentence why it happens. A guess that helps by accident comes back.

## The way

1. **Get to the game.** A folder with `rbxkit.json`: go on. Otherwise `KIT/references/game-from-studio.md`: in Studio, as a file, or only as a red text. Keep a copy first.
2. **See it.** `rbx check`, then `rbx play --fast`. In a game from Studio `rbx check FILE.rbxl --mine`. What does the person see, when, always or sometimes, alone or with others? One question at most.
3. **Find the line.** The message names file and line. `KIT/references/checks.md` explains each rule; search it by the name of the rule.
4. **Say the cause** to yourself: "X happens because Y". Look for the opposite: what would have to be different if it were wrong?
5. **Repair the smallest thing** that removes the cause. In a game from Studio: `rbx scripts take FILE.rbxl`, change the file, `rbx scripts put FILE.rbxl` writes a copy. In a rule: first a test that shows the fault.
6. `rbx make`, `rbx check`, `rbx play --fast`. Is this fault gone, and is nothing new there?
7. Did it work yesterday? `rbx undo --list` shows what changed since.

## What they say, where to look first

| They say | Usual cause |
|---|---|
| "I lose my coins when I rejoin" / "mất tiền khi vào lại" | loading failed and 0 was saved, or saved only when leaving: `KIT/references/saving.md`, first table |
| "red text" / "chữ đỏ" | the **first** red line is the cause, those after it follow from it. "attempt to index nil": something was not there yet, or has another name |
| "the script does nothing" | it lies where it never runs, it waits for a name that does not exist, or the message has no listener: rows `wiring` and `scripts` of the check |
| "I can't move", WASD dead | the figure is anchored, `WalkSpeed` is 0, a window holds the input, or the camera is set to `Scriptable` and never given back |
| "it falls apart on play" / "bấm play block tách ra" | the parts are neither anchored nor welded. What stands: `Anchored`. What moves: `WeldConstraint` |
| "I die when I press play" / "bấm play là chết" | the start lies in a trap, above nothing or below the height at which Roblox removes figures: `rbx look --only first` |
| "my character floats", "he spins" | wrong `HipHeight` or an invisible part under him; two forces, or a figure that turns itself and is turned by a script |
| "my tool is gone" | it lies in `Backpack`, which is emptied at each death: `StarterPack`, or give it again on `CharacterAdded`. For tomorrow it belongs into the save |
| "stamina does not go down" | two scripts write the same number, or the device changes it and the server puts it back |
| "lag" | on one phone: `rbx check --only phone`, `KIT/references/performance.md`. For everybody: a loop without waiting, a table that only grows |
| "fix everything" / "sửa hết lỗi" | `rbx check`, and repair in this order: errors, safety, saving, then the rest. Say how many there were and how many are left |

What `rbx play` says and which errors only come from a slow computer: `KIT/references/play-tests.md`.

## Rules that hold always

- Never silence an error with `pcall` or `:: any` so that the red text goes away.
- Repair only what was asked. Say in one line what else you saw.
- A live game with players: a copy first, then the private test game, then a yes, then the update.
- Never tell somebody to install a "fixer", an anti-lag model or a program from a stranger.
- After three tries that did not help: stop, take the tries back with `rbx undo`, and say what is known and what is missing.

## Hand over

"It happened because ... I changed ... Test players did ... and it stayed away." Then how the person can see it in three steps, and what was not tried. For lost things: say honestly whether old ones can come back.
