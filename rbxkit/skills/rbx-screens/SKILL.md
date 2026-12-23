---
name: rbx-screens
description: "Roblox interface (GUI, UI, HUD): làm gui, nút bị đè trên điện thoại, menu, bảng, chữ. Make or repair windows, menus, main menu, buttons, icons on screen, bars, shop or inventory window, skill bar, dialogue box, loading screen, layout on phone and tablet; ugly UI or AI-looking UI; the words in the game and its languages (tiếng Anh, tiếng Việt). What the shop sells or saves: rbx-features. Icon and thumbnail of the game page: rbx-release."
---

# Screens and words

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person sees pictures.

A game made in Studio: `KIT/references/game-from-studio.md`. Its windows can be repaired there; the parts of the kit need a project of the kit.

## The way

1. **Look first.** `rbx screens`, then read `out/screens/sheet-phone.jpg`, after that tablet and desktop. The phone decides.
2. Read `KIT/references/screens.md`. It has a new window in forty-five lines (`UI.choice`), the table "which order for which question", the twelve rules, the ready windows, faces, states and the traps. For words `KIT/references/words.md`.
3. Is there a ready one? Shop, bag, quests, daily gift, settings, codes, trade, ranking, vote, talk, result of a round: `rbx parts screens/`.
4. Write it in `Client/Screens/NAME.luau`: `UI.choice` for everything one chooses from, else the parts of `UI`; put the name into `ORDER` of `Main.client.luau`. Colours, fonts, sizes and corners come from the style: never write them by hand.
5. `rbx make`, `rbx screens NAME`. What a game wants to show in the picture (320 coins, a full bag) stands in `tests/screens.luau`.
6. Repair every "bad" that `rbx screens` names. Then three rounds with your eyes at full size: the weakest thing, change, look. Then `rbx screens NAME --long`, as if all words were longer, and `rbx check`: rows `windows`, `screens` and `english`.

## What they say

| They say | Do |
|---|---|
| "the shop button is behind the jump button" / "nút shop bị đè lên nút nhảy" | the HUD of the kit keeps this corner free: buttons belong into `UI.hud`, at most four. In a foreign game: lower right corner free, button to the left edge |
| "ugly", "UI looks AI", "make it pretty" | take things away first: one main thing in each window, one green button, prices without a plate, large numbers, few words. In a foreign game bring its windows into the order of `UI.choice`: things left, the chosen one right. No gradients, no glow around everything. Then `rbx screens --style all` to compare |
| "main menu" | ask what it is for. Most games are better without: the player stands in the world after five seconds, the name on the loading picture |
| "I can't read it" | fewer words, then larger ones |
| "skill bar like in ..." | up to four skills: buttons of `Controls`, each with key, icon and the time until it is ready |
| "the tutorial is too long" | no windows. Three to five steps, each one verb and one arrow: `KIT/references/first-minute.md` |
| "Vietnamese and English" / "viết cả tiếng Việt" | all sentences lie in `Shared/Content`; `KIT/references/words.md`, part "English first, then others" |
| "make it in Figma first", "I have a Figma file" | `KIT/references/figma.md`. Fine as a drawing. The game itself is still built with `UI`, so that it fits every phone |

## Rules that hold always

- Each button is as large as a finger, with a gap to the next one.
- No window opens by itself in the first five minutes. One window at a time, with a way out.
- Names, not kinds: "Marta's Stall", not "Shop".
- What the player owns comes from `MyData`. A window never decides anything.
- Whoever speaks has a face (`Talk.say{ who = … }`), whatever is sold is shown as the thing itself.
- Texts of players: best none. `KIT/references/safety.md`, part "Words of players".

## Hand over

The picture of the phone, then the monitor. When the pictures show no words, say why: the fonts come with Studio. Say that nobody has pressed it with a thumb yet. One question: "Is the price large enough?"
