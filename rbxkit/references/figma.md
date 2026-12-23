# Figma, for people who design there anyway

Nobody needs it. Without Figma the assistant writes a window with `UI` as in `references/screens.md`. Read on only when the person says "I have a design in Figma" or wants to try colours there.

**This road was made after the pages of Figma (read on 23 December 2026) and was never tried with the real program.** The tests use files written after those pages. Say so to the person, look at the result with `rbx screens`, and keep the design until the screen is good.

## A design becomes a screen

1. `rbx figma plugin` puts a small plugin into `out/figma/plugin`. In the Figma desktop program: menu, Plugins, Development, Import plugin from manifest, `manifest.json`. It sends nothing anywhere and needs no paid plan, as far as the pages say.
2. The person clicks the frame of the screen, then Plugins, RBXKit bridge, "Save this frame for the kit". One file lands in the download folder.
3. `rbx figma from FILE --name Shop` writes `Client/Screens/Shop.luau`, puts pictures into `assets/screens` and says what could not be carried over.
4. `rbx screens --pictures assets/screens` shows it. Pictures need an upload before players see them; the places stay empty until then.

The frame should be 888 x 350 for a phone lying on its side: these are the units of the kit. Words after a # in the name of a layer say what it does:

| Name in Figma | In the game |
|---|---|
| `Buy #button` | can be pressed; the game gives the call: `Shop.make(parent, { Buy = fn })` |
| `Coins #value=coins` | shows `MyData.get("coins")` and follows it |
| `Goods #scroll` | scrolls |
| `Card #repeat`, `Room #slot` | a pattern the game copies, an empty place the game fills; both lie in `screen.parts` |
| `Fish #picture`, `Note #drop` | exported as one picture; left out |
| `Panel #9=20,20,20,20` | a picture with fixed corners |

A component called `rbxkit/button` becomes `UI.button`. A colour bound to the variable `color/main` stays the colour "main" of the style.

A converted screen is a picture of the good day. The other days are your work: empty, too expensive, refused, loading (`Interface/States`), and small phones.

## What Roblox cannot do

Left out, always named in the report: blur of what lies behind, layer blur, noise, glass, letter spacing, inner shadows of letters, mirrored layers. Nearly right: blend modes, diamond gradients, more than 18 colour stops, dashed outlines, fonts that Roblox does not carry. Vectors, stars and masks become pictures.

## Colours there and back

`rbx figma styles` writes the colours, fonts and measures of the game as variables, the plugin brings them into a file ("Bring the styles of the kit"). Changed values come back with `rbx figma back FILE` into the file `ui.json` in the folder `world`; then `rbx make` and `rbx screens`, which says when words can no longer be read. `rbx undo` takes it back.

## The MCP server of Figma

When the assistant has it (`https://mcp.figma.com/mcp`), its tool `use_figma` can run the script of `rbx figma styles --script`, and it can export a frame with `exportAsync({ format: "JSON_REST_V1" })`, the same file the plugin saves. Free seats may read only about 20 times a month, so the plugin is the usual way.
