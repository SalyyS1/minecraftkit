# Dialog Skins And The ESC Menu

Use this with `mc:dialog` when dialogs should look like the interface of a game instead of vanilla buttons on a blur.
Read [dialogs-and-client-actions.md](dialogs-and-client-actions.md) first for the dialog format, click rules and triggers.
Facts are for Minecraft 1.21.11: read from the client code, then checked in the real client unless a line says otherwise.

## Start here

```
python3 scripts/dialog_kit.py example > menu.json          # small description; or: example station | crypt | teahouse
python3 scripts/dialog_styles.py sheet style.png --style tech --theme tech      # look at a style before you choose it
python3 scripts/dialog_kit.py build menu.json out --preview [--client your-client.jar]
python3 scripts/dialog_validator.py out/datapack --pack out/resourcepack
```

`out/` holds `datapack/`, `resourcepack/`, `paper/` (pages as JSON for plugins) and `preview/` (each page with and without
the pack). Look at every preview, fix every `check:` line, then test in a client. Needs Pillow. Vanilla letters in previews are
approximate without `--client`. From Python: `dialog_kit.build(spec, folder)`; pictures may then be Pillow images.

Do not calculate glyph positions by hand. If the kit cannot do something, extend the kit.

## Which technique

| You want | Use | Limits |
|---|---|---|
| Window, header, frame, map, any large still art | `window`, `image`, `panel` ... The kit draws it as glyphs in the dialog **title** | No clicks, no tooltips |
| Card or picture of any size that can be clicked | `card`, `image`, `hotspot` with `click`, drawn as glyphs in the **body** | Mouse only; Tab does not reach it. Offer a real button for everything important |
| Real button with your own face, reachable with Tab | `buttons` (`style: art`) | Always 20 px high. The face covers the vanilla sprite except its 1 px border, which still lights up on hover |
| A picture and its name as ONE thing to click | a `card` without `click`, the `icon` on it, a `hotspot` over both, and the real button right below: `rows_at` is the lower edge of the card, the buttons are as wide as the cards, and the cards stand 2 px apart like buttons do | The first page of `mckit.py new` is made this way. Never a card AND a button with the same words: players take them for two things |
| All vanilla buttons, sliders, fields restyled | `widgets: THEME` | Changes every screen while the pack is active: options, chat settings, other menus |
| Number, name, balance | `live` | Needs one free text line of its own; with `"font": "pixel"` it can share the line with tabs or a `state` |
| Progress bar, locked/open/done, equipped or not | `bar` with `score`, `state` | One picture per step |
| Talking NPC portrait | `portrait` with a character from `portrait_kit.py` | 64x64; costs 11 px of page height; one vanilla item model file is overridden |
| Your own animated picture | `item` with `frames` | Same, squares of 64 px at most |
| Text that types itself | `typed` | The page needs an `exit` button |
| Waving, shining, burning title letters | `effect` on a text, plus the `text_effects` feature of `core_shader_kit.py` | Without that shader the text is simply coloured |
| Form fields | `inputs` | Vanilla widgets; restyle them with `widgets` |

## Choose a look first

`style` says how things are built, `theme` in which colours. Every style works with every theme, so most settings need no art of your own.
**Start with `"style": "auto"`**: a thick frame of real material that fits the theme, a hanging sign with big letters for the title, big icons,
and buttons that move under the mouse. `pack_frames.py list` names the materials and the settings that use them; the same names work here:
`timber bough scroll ruin iron brass lacquered candy frost bone hull gilt tome reef`. (Here it is `lacquered`, because `lacquer` is an older flat style.)

With a material:

- Leaves, horns and lanterns stand up to 12 px outside the window. Give a window `top` 10 or 11 when its height allows, or the screen edge cuts them. Content starts at x 14, y 24.
- `{"type": "icon", "icon": "chest", "size": 24}` is a drawn picture, not the small sign enlarged. `emblem` on the page changes the icon on the sign, null removes it.
- `{"type": "tabs", "x": 20, "y": 56, "w": 200, "tabs": [{"label": "Active", "icon": "scroll"}, {"label": "Done", "click": {"open": "done"}}], "chosen": 0}`: riders; each tab is a page.
- `{"type": "player", "x": 50, "y": 47, "size": 40}` is the head of the player who opened the page, in 3D. The name is then in storage: `{"type": "live", "storage": "NS:ui me", "x": 70, "y": 98}`.
  Its middle can be 80 px from the middle of the window at most, and such a page is live, so it cannot be a tag page.
- `{"type": "title", "text": "Boss", "ramp": "gold", "scale": 2}` writes the letters of the sign anywhere. They know Latin and Vietnamese; other titles fall back to a plain plate.
  The capitals begin 9 px below its `y` and are 10 px high (18 and 20 with `scale` 2); the room above is for accents.
- A short window near the content looks better than an empty one: `size [300, 177], top 30` for a conversation without a line above it.
- With `widgets` in the same theme the buttons of a page are the vanilla sprites themselves, so they react to the mouse and to Tab. A button with its own `ramp` or `theme` gets a face that covers the sprite.

The older flat styles, for a quiet look:

| Setting | Try |
|---|---|
| Fantasy, village, seasons | `"style": "fantasy"` with theme spring summer autumn winter neutral royal jungle desert |
| Space station, laboratory, modern | `"style": "tech"` with `{"base": "tech", "deep": "#2B6A94"}`; `"minimal"` for phones and offices |
| Horror, crypt, dungeon | `"style": "stone"` with undead, infernal, or `{"base": "undead", "accent": "blood"}` |
| Old map, pirate, detective | `"style": "parchment"` with pirate, desert |
| Night city, arcade, magic | `"style": "neon"` with arcane, tech |
| East Asian temple, court, tea house | `"style": "lacquer"` with `{"base": "royal", "deep": "burgundy", "accent": "blood"}` |

- `style` stands at the top level or on a page. Change single parts with an object: `{"base": "tech", "ribbon": "tab", "studs": true}`.
  Parts: `frame`, `card`, `button` (each fantasy tech stone parchment neon minimal lacquer), `ribbon` (swallow flat tab bar none), `bubble` (speech cut
  square outline), `studs` (gems on the corners). An element may have its own `style` too.
- Without `window`, the style decides between a light (`page`) and a dark (`deep`) window. Text, cards and bubbles follow it. A `bar` header lies
  *inside* the window: start your content at y 24.
- Colours, themes and icons of your own go into `extend`, the same block that `pack_kit.py` uses, so both packs can share it:

```json
"extend": {"ramps": {"rust": "#A8512A"}, "themes": {"wasteland": {"base": "desert", "accent": "rust", "emblem": "gear"}},
           "icons": {"wrench": {"rows": ["4...4", "4...3", ".443.", "..3..", "..3..", "..2.."], "ramps": ["silver"]}}}
```

Complete examples without any picture file: `dialog_kit.py example station` (terminal, ship computer, shop, contracts, crew, ESC menu), `crypt` (undead keeper,
relics) and `teahouse` (two languages). In short, a page of each:

```json
{"namespace": "station", "style": "tech", "theme": {"base": "tech", "deep": "#2B6A94"}, "widgets": true, "quiet_chat": true,
 "characters": {"ai": {"kind": "core", "theme": "tech", "background": "bridge"}},
 "pages": {"aria": {"title": "ARIA, ship computer", "size": [300, 199], "elements": [
   {"type": "portrait", "character": "ai", "x": 12, "y": 57, "base": "minecraft:prismarine_crystals"}, {"type": "bubble", "x": 79, "y": 57, "w": 209, "h": 72},
   {"type": "typed", "x": 95, "y": 73, "w": 184, "h": 52, "text": "Hull pressure is stable. How can I help?"}],
   "columns": 1, "buttons": [{"label": "How is the air?", "icon": "oxygen", "width": 276, "click": {"open": "hub"}}], "exit": {"label": "End call", "ramp": "steel", "click": {"close": true}}}}}
```
```json
{"namespace": "crypt", "style": "stone", "theme": "undead", "characters": {"keeper": {"kind": "skeleton", "headwear": "hood", "background": "dungeon"}}}
{"namespace": "tea", "style": "lacquer", "theme": {"base": "royal", "deep": "burgundy", "accent": "blood"},
 "characters": {"host": {"hair": {"style": "bun", "color": "black"}, "clothes": {"style": "kimono", "color": "blood", "trim": "gold"}, "background": "temple"}}}
```

## The geometry that makes art line up

The kit enforces all of this: it lays out every finished page like the client and stops with an error when text would leave its art. When there are
too many button rows and `columns` is not given, it uses more columns. You need the numbers for hand-made skins and to understand an error.
`dialog_validator.py --pack` applies the same checks to pages the kit did not make.

GUI pixels = window size / GUI scale. The smallest GUI at automatic scale is 320x240; 1280x720 at scale 3 is 427x240.

- The title line is at y 11, centred together with the 20x20 warning button that follows 10 px behind it. The title is drawn
  **first** and is **never clipped**, so a glyph in it can be the whole window behind everything else.
- The body starts at **y 63 if the page is short enough**: 172 px, or 144 px with a footer button (`exit`, `notice`,
  `confirmation`). A taller page moves up, by an amount that depends on the window, and leaves the art behind.
- So keep every button inside the page (`multi_action` without `exit`) when you can. A footer button hangs on the lower edge of the
  screen: right below the window at 240 px, far away at 360 px.
- The body clips everything outside the page area and 10 px beside its widest element. Clickable art must be inside.
- Body lines are 9 px apart and each line is centred on its own width. The kit gives every line a total width of 0, so x is
  measured from the middle of the screen, and moves text between lines by shipping fonts with other ascents.
- **The client computes the height of a message by wrapping it again at the width of its widest line.** Lines of width 0 would all
  count as wrapped and push the page down. One line must have the full width; the kit adds it at the end.
- Within one text later characters cover earlier ones, later lines cover earlier lines, and the body covers the title.
- The clickable area of a glyph is its full picture. Width counts to the last pixel with alpha above 0, so a picture that is empty
  except for one pixel of alpha 1 in its last column is an invisible button (`hotspot`).
- Glyphs: 256x256 at most; `ascent` may be negative but not larger than `height`, or the game drops the **whole font**; advance is
  the used width + 1. Give art `shadow_color: 0`, otherwise a dark copy appears 1 px below it.
- A button label is centred and only clipped when its width is more than the button minus 4. A label of width 0 may be any size.
- The first press of Tab goes to the warning button, not to your buttons; Enter there opens the "leave server" screen.
- The warning button (it lets players leave a server) cannot be removed, and must stay recognisable. The title's width decides
  where it lands: the kit puts it on the window corner (`warning`: distance from the right edge, default -8 = outside).

## Description format

Top level: `style`, `extend`, `quiet_chat` (true hides the "Triggered" line of every click, in every world that has a player), `characters`, `namespace`, `languages` (`["en","vi"]`), `language_score` (objective, 1 = first language, 2 = second), `trigger`
(objective, default `<namespace>.ui`), `theme`, `pages`, `widgets`, `escape`, `font` (default `dialog`), `typing_speed` (letters per
step, 3), `typing_sound`, `pack_description`, `data_description`.

Any text is a string or one string per language: `{"en": "Shop", "vi": "Tiệm"}`. Colours are `#RRGGBB` or `ramp:level` such as `petal:1`
(0 dark, 5 light). A theme is a name (`dialog_styles.py list`) or `{"base": "neutral", "accent": "#12CB9F"}` with `frame deep accent page emblem deep_level`.

Letters: `body` is the vanilla font moved to the wanted height; it refers to textures that every client has. `pixel`, used for titles and buttons, covers
Latin with all Vietnamese letters, `thick` is the same with strokes of 2 px; a text with other letters switches to `body` by itself. Chinese, Japanese and
Korean letters cannot be moved: such texts snap to the 9 px line grid, so plan rows 9 or 18 px apart.

**"The letters are too small" ("chữ hơi nhỏ")**: put `"text_size": "large"` at the top level or on a page. Every text that has room becomes twice as high, the
others and the buttons (always 20 px high) get thick letters; nothing is allowed to touch anything. For one text write `"size": "large"`: capitals 14 px, lines 20 px apart.
There is no size between, because a pixel cannot be cut. Say it to the player too: Options, Video Settings, GUI Scale enlarges everything.

### Page

| Field | Meaning |
|---|---|
| `title`, `size` ([300, 226]), `top` (8), `window` (`page`, `deep`, false), `ribbon` | `top` + height at most 240, width at most 320, 300 leaves room for the warning button |
| `elements` | Drawn in order. x, y are inside the window; screen y = window y + `top` |
| `buttons`, `columns` | Rows at the lower edge of the window. At least one |
| `exit` | Footer button; Escape runs it. Without it Escape just closes |
| `inputs` | Vanilla inputs between body and buttons. `initial_score` opens the form with the saved value |
| `type` | `multi_action` (default), `notice` (`action`), `confirmation` (`yes`, `no`) |
| `margin` (10), `rows_at` | Where the buttons go: distance from the lower edge, or a fixed y |
| `prepare` | Function that runs before the page is filled, for scores you have to compute |
| `tags` | `pause_screen_additions`, `quick_actions`. Only for pages without live content |
| `languages`, `external_title`, `after_action` (`none`), `pause` (false), `warning` | |

### Elements

| Type | Own fields |
|---|---|
| `text` | `text`, `w` (wraps), `align`, `size` (`large`), `font` (`body` = vanilla letters, `pixel` = heading font, `thick`), `color`, `shadow`, `leading`, `effect`, `tint` |
| `card` | `w h`, `look` (`page deep accent chosen locked`), `elements` inside it, `click`, `tooltip` |
| `panel`, `ribbon`, `plate`, `slot`, `icon`, `line`, `bubble` | Ready art in the style of the page; `plate` is a button face, `bubble` has a `tail` (left right none), `panel` and `bubble` a `body` (page deep) |
| `map` | `w h`, `options` of `pack_art.land_map`: `ground water seed marks route dunes` |
| `image` | `image`: PNG path, Pillow image, or `"item:frostfang"`: the item as the pack of the same project draws it (`../pack/pack.json`, another file with the top-level field `items`). Weapons are 32x32, other items 16x16, 3D helmets 24x24 |
| `hotspot` | `w h`, `click`, `tooltip`: invisible, over art that is already there |
| `live` | `x` is the **centre**; `score` (`objective` or `#holder objective`) or `storage`; `prefix`, `suffix` |
| `bar` | `w h ramp ticks`; `value` 0..1 for a still one, or `score`, `max`, `steps` |
| `state` | `score`, `states`: list of `{elements, click, tooltip, plain}`; the score picks one, starting at 0 |
| `typed` | `w`, `text`; one per page. Run `<ns>:ui/skip` to finish at once. Letters still to come take the colour of the bubble; `behind` overrides it |
| `portrait` | `character` (object, or a name from the top-level `characters`), `mood`, `speaking` (true), `animated` (true; false = still picture without cost), `base` |
| `item` | `frames`, `frametime` (ticks, or one number per frame), `base`: the vanilla item players without the pack see |

Previews show example values; `preview` on a `live`, `bar` or `state` chooses the value. Without the pack a bar reads "Oxygen 12 / 100", the real number.
`tooltip` is text, or `{"item": {"id": ..., "components": ...}}` for the real item tooltip.
`plain` replaces the text shown without the pack, `false` hides it. Cards read as one line made of the texts inside them.

### Clicks

`{"open": page}`, `{"run": "ns:function {args}"}`, `{"close": true}`, `{"url": ...}`, `{"template": "trigger x set $(a)"}` (buttons only),
`{"custom": "ns:id", "inputs": true}` for plugins, or a vanilla action object. `run` and `open` become numbers behind one `/trigger`;
`<ns>:ui/do` maps them back. The arguments live on the server, so a player cannot change a price. But **anyone can send any number at any
time**: each function checks money, distance, quest state and "already claimed" itself.

Open a page with `function <ns>:ui/open {page:"shop"}` as the player. Static pages become registry files (restart the world after changes);
pages with live content are kept in storage and `/reload` refreshes them.

## Players without the pack

Every skinned text is `{"translate": KEY, "fallback": "%2$s", "with": [skinned, plain]}`. Only the resource pack translates KEY (to `%1$s`), so
the client itself picks the version, with no check on the server. KEY contains a hash of the fonts: a player with an outdated pack gets
the plain version instead of wrong glyphs. This also covers someone who declines or loses the pack in the middle of a session.

- Items have no such fallback. The kit overrides one vanilla item (`base`) with a `select` on `custom_model_data`: other stacks of that item keep
  their look, and players without the pack see the vanilla item. Two packs that override the same item conflict, so choose rare ones.
- Asking the server: vanilla functions cannot know the pack status. In Paper use `PlayerResourcePackStatusEvent`, for example to explain
  why menus look plain. `require-resource-pack=true` removes the question but also kicks people who decline.
- Always look at the `-plain` previews: they are a real menu that some players use every day.

## Conversations

Layout that works at 300x199 with `exit`: header art y 14-50, portrait 64x64 at 12,57, `bubble` 209x72 at 79,57, `typed` at 95,73 width 186 (five
lines), answers as `columns: 1` buttons 276 wide. Two answers fit above the footer.

- Typing shows the dialog again every 2 ticks. The part not typed yet is there in the colour of the paper, so nothing moves.
- Re-showing would bring a closed dialog back. That is why the page needs `exit`: Escape runs it and the server stops typing. For the same
  reason a click on such a page always goes through the server, never through `show_dialog`.
- `portrait` speaks, pauses and blinks in a loop of about four seconds. It runs on its own clock, not in step with the text.
- Choose a `mood` per page. Only brows, lids and mouth change, so the person stays the same person.

## NPC portraits

```
python3 scripts/portrait_kit.py example > smith.json
python3 scripts/portrait_kit.py options
python3 scripts/portrait_kit.py sheet smith.json smith.png      # all moods and mouth frames, at 1x and enlarged
```

```json
"characters": {"smith": {"theme": "autumn", "skin": "tan", "face": "square", "eyes": "autumn", "hair": {"style": "wild", "color": "ginger"}, "beard": "full",
  "headwear": "goggles", "clothes": {"style": "apron", "color": "wood", "trim": "autumn"}, "extras": ["freckles"], "emblem": "anvil", "background": "forge"}},
"pages": {"smith/greet": {"elements": [{"type": "portrait", "character": "smith", "mood": "happy", "x": 12, "y": 57, "base": "minecraft:iron_ingot"}]}}
```

| Field | Choices |
|---|---|
| `kind` | human elf dwarf orc undead skeleton robot core (a computer without a body) wolf cat |
| `skin` | pale fair olive tan deep dark orc frost rot; for wolf and cat the fur (`greyfur fur` or any ramp), for robot the metal |
| `face` | oval round square narrow |
| `hair` | long straight bob short wild curly bun braids ponytail bald; `color`: black brown chestnut ginger blond white |
| `beard` | stubble goatee moustache full long |
| `headwear` | flower_crown straw_hat goggles diadem crown wizard_hat hood helmet cap bandana horns bamboo_hat; space_helmet visor headset |
| `clothes` | plain tunic robe apron armour coat scarf suit kimono spacesuit, with `color` and `trim` |
| `extras` | freckles glasses scar eyepatch earrings |
| `background` | garden sea forge snow night forest stone dungeon library temple city space bridge rays plain; `rays`, `plain`, `bridge` and `space` take the colours of the theme |
| `emblem`, `lashes`, `blush`, `frame` | brooch (icon name or null), true/false, ramp, ramp or null |
| `mood` | calm happy worried angry surprised |

Every colour can also be a ramp of `pack_art.py` or `#RRGGBB`. Making a cast that reads well:

- Give each person another silhouette first (hat, hair, beard), then another main colour. At 64 px that is what players recognise.
- Skin, hair and background need different brightness where they touch: no white hair on a snow scene, no dark hood at night.
- Look at the sheet at 1x, not only enlarged. A mark of one pixel near the mouth is read as a tongue or a tooth.
- Adding a part to the kit: draw on its own `layer`, so it gets an outline. The chin must close above the neck, the neck is about half as wide
  as the head and carries the shadow of the chin, the shoulders slope from it. The tests measure this.

## ESC menu

The pause screen is not a dialog, but a pack changes most of what you see. `escape` in the description writes it. With a material style this is enough:

```json
"style": "auto", "theme": "winter", "widgets": "winter",
"escape": {"theme": "winter", "title": "", "background": ["ink", 0, 140], "logo": "EMBER ISLE", "news": {"en": "Double XP this weekend", "vi": "Nhân đôi XP cuối tuần này"},
  "left": {"icon": "calendar", "title": {"en": "EVENTS", "vi": "SỰ KIỆN"}, "lines": [{"en": "Boss at 20:00", "vi": "Boss lúc 20:00"}]}, "right": {"icon": "scroll", "title": "RULES", "lines": ["Be kind"]}}
```

- Every button gets a big icon (`icons` changes or, with null, removes one) and a short label in English and Vietnamese. `external_icon` on the tagged page does it for the server button.
- `left` and `right` are boards beside the window, whole from a GUI width of 420 px (1280x720 at scale 3). `news` hangs below. All of it is a still picture:
  no player name, no online count, no clicks. Put those on the page behind the server button (`player`, `live`).
- `logo` is written at double size when it fits: up to about 14 letters.

The older form, or the parts one by one:

```json
"widgets": {"base": "neutral", "accent": "night"},
"escape": {"theme": "neutral", "title": "", "background": ["ink", 1, 150],
  "labels": {"back": {"en": "Back to Game"}, "options": {"en": "Options..."}}, "icons": {"back": "right", "options": "anvil"},
  "elements": [{"type": "text", "text": "MERIDIAN", "x": 0, "y": 18, "w": 244, "align": "center", "scale": 2, "color": "gold:4"}]}
```

- `widgets` takes a theme, or `true` for the colours of the style. `style` and `theme` inside `escape` override the ones of the pages.
- Labels come from the language files (`menu.returnToGame`, `gui.advancements`, `gui.stats`, `menu.options`, `menu.playerReporting`, `menu.disconnect`, `menu.game` ...).
  The window is part of a label, and the label follows the language chosen in the player's own game, not the one of your server. So the kit writes the
  labels for all common languages: English players see the first language of the project when it has no `en`, all others see `en` or the first one.
- The window behind the buttons is a glyph in the label of the *first* button: that label is drawn after its own button and before all
  others. It has a hole where the first button is. This stays in place at every GUI size, unlike the title, which is fixed at y 40 while the
  buttons move. Set `title` to `""` and put the name into the window.
- Most buttons show 94 px of text, beside a big icon about 68, the first and the last 200. The kit measures every label with its icon and prints a `check:` line; longer
  ones scroll sideways. The preview folder has `escape-<language>.png`.
- The panel is 244x186 and starts 20 px left of and 58 px above the first button; rows are 24 px apart.
- Language strings use the font `minecraft:default`, so these glyphs live there: the kit uses U+E810 to U+E8FF. Other packs must keep out.
- `background` tints `menu_background` and `inworld_menu_background`. They lie behind every menu, also behind dialogs.
- `quick_actions` (key G) and `pause_screen_additions` lead to your own pages. One tagged page gives one button with its `external_title`, 98 px
  wide: about 15 letters. That button takes the place of "Report Bugs", and "Feedback" becomes a sub-menu.

| Possible | Not possible without a mod |
|---|---|
| New texts, icons, window, button faces, background | Removing, moving or resizing a vanilla button |
| One extra button that opens a dialog | More extra buttons, or a different first screen on Escape |
| Buttons that move under the mouse (animated sprite) | A picture that depends on the player: head, name, coins, ping |
| Making a label empty | Doing so honestly: the button still works. Never hide Disconnect or Player Reporting |

`menu.disconnect` is also the exit on the warning screen that lets a player leave a server whose dialogs annoy them. Keep the plain word there; an
icon is fine, a poetic name is not.

Consequences outside your menu: the sprites and texts apply to all screens while the pack is loaded, including options, confirm screens and
chat settings. `gui.advancements` is also the heading of that screen. A server pack is unloaded when the player leaves; a pack in the
player's own folder stays and changes singleplayer too. The narrator reads labels, so keep the words in them.

## Shader text effects

`{"type": "text", "text": "Legendary", "effect": "shine", "tint": "gold", "strength": 0}` uses the trigger colours of `core_shader_kit.py`. The kit keeps
ordinary text away from trigger colours.

Never build shaders into the dialog folder. Keep every part in its own folder and join them last, into another folder:
`python3 scripts/core_shader_kit.py build FINAL --features text_effects --merge OUT/resourcepack --merge OTHER/resourcepack --zip FINAL.zip`
The order of the parts does not matter, parts without shaders are welcome, and after any rebuild you run the same line again. Language, font, atlas
and sound files are joined; two different versions of any other file stop the build with both names. Data packs are not joined: put each one
into `datapacks/`.

## Paper

`paper/<language>/<page>.json` holds the finished dialog and `live`: for each live element the path of its text in the skinned and plain version.
Set both, turn the JSON texts into components with `GsonComponentSerializer`, and build the dialog with the API. See the Paper section of
the other guide for the code. Give buttons `{"custom": "ns:id", "inputs": true}`. Insert player text only as `text`, never as MiniMessage.

## Pitfalls that happened

| Symptom | Cause |
|---|---|
| Page slides up, clicks miss, scroll bar appears | Hand-made skin: no full-width line, or more than 172 / 144 px of content. With the kit: a live text far wider than planned |
| All letters of one font are boxes | One provider with `ascent` above `height`; the log says "Unable to load font" |
| "Codepoint declared multiple times" | The same character twice in `chars` |
| Purple-black item | `item_model` of your own without the pack; use `base` |
| "Missing texture references" for a flat model | Add a `particle` texture |
| Capital Đ reads as B, 4 as H | Pixel letters too small to be told apart. Read real words in every language at scale 2 |
| White frame around the page after a click | Focus outline of the body after a click on an empty spot. It stays until the next page; vanilla does the same |
| Text on a light card looks bold | A shadow in the same dark colour. Dark text gets no shadow |
| Text covers a price, an icon or the edge of its card | Read the `check:` lines: they name both elements and their pixels, per language, with a six-digit number for every live score |
| Bonuses vanish after death | Attribute modifiers from `/attribute` are lost; apply them again after the respawn |
| A head without a face | `rotation` of the skull turned away; the front is at y 25 to 45, not at 205 |
| Edited static page looks the same | Dialog files load when the world starts |

## Test recipe

1. `dialog_validator.py DATAPACK --pack RESOURCEPACK`: 0 errors, explain each warning.
2. Client with the pack: click every card and button without operator rights; press Escape while text is typing; leave and reopen.
3. GUI scale 2, 3 and 4, and one narrow window such as 1000x760. Art, text and click areas must agree.
4. The same client without the pack: every page readable, every action reachable.
5. Every language on every page. Read headings aloud from the screenshot.
6. Search the client log for "Unable to load font", "Missing" and your namespace.
7. ESC menu: hover the first button, open options, change the language of the game to one you did not write: window and labels must stay.
