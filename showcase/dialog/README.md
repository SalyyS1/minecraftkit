# Four Seasons Dialogs

A datapack and a resource pack for Minecraft Java 1.21.11 that turn the game's own dialog screens into the interface of an RPG: four people
with talking portraits and typed text, a travel map, a shop, a quest log, daily gifts, a star chart, a season card and a restyled ESC
menu. No plugin, no mod. English and Vietnamese. Each pack works without the other.

Install steps, commands and controls: [PACK-README.md](PACK-README.md) (datapack) and [RESOURCES-README.md](RESOURCES-README.md).

## Build

    python3 build.py --preview       # writes out/*.zip and out/preview/; needs Python 3.10+ and Pillow
    python3 ../../scripts/dialog_validator.py out/four-seasons-dialogs.zip --pack out/four-seasons-dialogs-resources.zip

| File | Content |
|---|---|
| `pages.py` | Every page as one description for `scripts/dialog_kit.py`: positions, texts in both languages, clicks, live values |
| `portraits.py` | The four people, described for `scripts/portrait_kit.py` |
| `scenery.py` | Header landscapes, travel map, 24x24 pictures, the logo |
| `staff.py` | The operators' notice board, a plain vanilla form without a skin |
| `functions/` | The game rules, written by hand: quest, shop, gifts, card, travel |
| `island.py` | The demo garden as fill and setblock commands |
| `build.py` | Joins the generated and the hand-written half |
| `paper-example/` | A small Paper plugin with a skinned free-text form. `skin.py` builds its pages and its resource pack |

## How it works

**The window is a letter.** The client draws the title of a dialog first and never clips it. The title of each page is one huge glyph: frame, paper,
landscape and map. The text and the cards are glyphs in the body on top. `dialog_kit.py` calculates every position.

**Cards of any size.** Vanilla buttons are always 20 pixels high. The cards are pictures inside the text with a click event; the clickable area is the
whole picture. Back, Save and the answers in conversations are real buttons, so the keyboard reaches them.

**Two looks, one dialog.** Each text is a translation that only the resource pack knows, with the plain version as its fallback. The client decides by itself.

**Typed text.** The server shows the page again ten times a second with three more letters. Letters still to come are there in the colour of
the paper, so no line jumps. Escape runs the Goodbye button, which tells the server to stop.

**Portraits** are an item with an animated 64x64 texture, larger than its slot.

**One trigger, many buttons.** Buttons run `/trigger seasons.ui set <number>`. A generated function turns the number into a call such as
`seasons:shop/buy {ware:1,price:15}`. The arguments never leave the server.

**The ESC menu** hides its window in the label of "Back to Game", because that text is drawn after the first button and before all others.

## Security, honestly

- Players can type `/trigger seasons.ui set 12` without opening the shop. That is fine: the server checks petals, quest state, stars, gifts and the
  distance to Mira every time. A dialog is a remote control, not a guard.
- `/trigger` cannot carry words. Free text from normal players needs a plugin (`paper-example/`) or a mod.
- The staff notice board takes free text because operators may run `/data`. The text is stored and copied as data and never passes through a macro.

## Tested

Paper 1.21.11 (build 133) with the 1.21.11 client, simulated mouse and keyboard on the real client.

- The whole quest: right-click Mira, choose answers, find three blossoms, plant the seed at the pond or on the hill, get paid, buy two things, be refused the third without petals.
- Daily gift taken once per Minecraft day, two stars learned, travel by map, every field of the season card saved and shown again.
- All button numbers except travel were also sent by hand, out of order and far from Mira: no petals, stars or quest steps were gained. Bonuses came back after a death.
- Art, text and click areas line up at GUI scale 2, 3 and 4 and in a 1000x760 window, on the pages and in the ESC menu.
- Without the resource pack the same pages showed plain text and were usable; a purchase was made there too.
- English and Vietnamese on every page: English in the client, Vietnamese in the client for the main pages, the ESC menu and four conversations, the rest in previews.
- The operators' notice board wrote quotes and `$(...)` as plain text and was refused without rights; the demo garden and the whole datapack were removed cleanly.
- No errors from either pack in the client and server logs. The validator reports 0 errors for both packs together.
- `paper-example`: a name saved without operator rights, with and without its resource pack.
- The Quick Actions key (G), and the moving title letters together with the `text_effects` shader set of `core_shader_kit.py`.

Not tested: singleplayer, many players at once, Folia, versions other than 1.21.11, Bedrock through Geyser, the narrator.
