# Project workflow

One folder, one theme, one command line for a whole server look: resource pack, menus, dialogs, HUD, effects, spawn map and plugin. For the assistant that runs it; the user only talks. Works for Minecraft Java 1.21.11 on Paper, Purpur and vanilla.

`M` = `python <minecraftkit-root>/scripts/mckit.py`. Every command takes `--help`. Errors end with "What to do": do that yourself.

## From the first message to the server

1. **Brief.** Theme, name, languages and extras come from the message. "server bán đồ rừng rú cho mấy đứa bạn" is enough: a jungle market, small, Vietnamese. No name given: invent a fitting one. Write in the language of the user: `--languages vi`, or `en,vi` for a mixed community.
2. **New.** `M new "Neon Market" --theme "cyberpunk market" --languages en,vi`. Words choose the setting, the landmark and the stalls (`M themes` lists them: 25 settings from xianxia sect, lantern town and Viking bay to candy island, ghost hospital and Wild West). Vietnamese works with and without accents, and so do colours ("màu hồng", "black and gold").
   **You understand the wish, the list does not.** When `new` stops at words it does not know ("trường học", "a cat cafe"), choose what comes closest yourself and repeat with `--as`: `--theme "sv trường học" --as "royal village red"`. Do the same when it heard the wrong thing. The user never hears about this. Words for the place work with every setting: harbour, mountain, cave, underwater (a glass dome), island; market, village, forest; temple, castle, tower, ruins, pagoda, spire, arena. **Read the lines "heard" and "not in it yet":** what is not in it yet you build yourself in the next round, or you tell the user. Never drop a wish silently. Without a known setting the start is neutral: then set colours and shapes yourself. It builds at once, in about ten seconds.
   Layouts: plaza, street, terraces, ring (round a lake), harbour, canyon, courtyard, islets. Words of the wish choose one, otherwise the setting and the name do. `M plan` draws the plan with its rules, `M plan --options` shows the alternatives, `M plan --use terraces` changes it. For a map the user cares about, show the plan picture before you polish the blocks.
3. **Look.** `M look` draws everything in about twenty seconds. Read `look/sheet.jpg`. Then show the user: `M look --open`, or give them `look/preview.html`. Do this before polishing.
4. **Improve.** Three rounds: name the weakest thing, change it, `M build`, `M look`. Judge silhouettes, contrast, empty ground, text in every language, the plain menus. The starter is the floor, not the result: give weapons, texts, landmark and shop the idea of this server.
5. **Check.** `M check`. Fix what BREAKS, then what to LOOK AT. Exit code 1 means it would fail in the game.
6. **Try.** Get the user's yes to the Minecraft EULA. `M try --smoke --accept-eula` proves that a real server loads it. Then `M try` in the background; when it prints "Ready", tell the user: open Minecraft 1.21.11, Multiplayer, Direct Connection, `localhost`, accept the resource pack. The first player gets operator rights and one of everything. `M try --stop` when they are done.
7. **Ship.** `M ship`. Report what is in the zip and both lists, tested and not tested. "Put it on my server" continues with [hosting](hosting-vps-sftp-ops.md).

| Command | What it does |
|---|---|
| `new NAME --theme WORDS` | `--as "royal village red"` (your choice from the list), `--parts pack,dialog,quests,shader,map,plugin` (default without plugin and quests; the word quests in the theme adds them), `--languages`, `--colors "accent,deep,frame,glow,page"`, `--style`, `--platform`, `--folder` |
| `add PART` | writes a starter for a missing part; existing files stay |
| `status` | what exists, what changed, the next step |
| `build` | only what changed, then joins everything in `release/`; `--all` for everything |
| `plan` | the plan of the map as a picture, with what its rules say; `--options`, `--use LAYOUT` |
| `look` | `--only map` while you work on the map; `--open` for the user |
| `check` | `--vanilla client.jar` also checks names of vanilla files; `--json` lists all |
| `try` | `--smoke`, `--stop`, `--offline` (no Minecraft login), `--port`, `--fresh`, `--memory 800M`, `--paper JAR` |
| `ship` | `INSTALL.md`, `INSTALL.vi.md`, lines for `server.properties`, one zip |
| `undo` | the version before the last change; `--list`, `--to N`; `--only colors`, `--only theme` or `--only PART` brings back one thing and keeps the rest |
| `deploy` | puts it on the user's server: a plan first, then `--yes CODE`; `--rollback` |
| `prepare --java` | numpy, Pillow and Java 21 without administrator rights; `--report` only looks |
| `tool find "words"`, `tool run NAME --json '{}'` | every other tool of the kit that reads, checks or writes a new file |
| `tool change NAME --json '{}'` | tools that change a server, a world or existing files: say what will happen and get a yes first |

## The folder

```
mckit.json            theme, languages, parts, welcome
pack/pack.json        weapons, armour, items, menus, HUD, effects          guide: gui-hud-and-vfx.md
dialog/menu.json      pages of the server menu; the first page is home     guide: dialog-skins.md
quests/quests.json    things to find, buy, bring, defeat                   this page, Quests
shader/effects.json   features of core_shader_kit.py                       guide: core-shader-effects.md
map/spawn.py          def make(theme): builds and returns the map          guide: map-building.md
plugin/               plugin.yml, config.yml, src/main/java                guide: plugin-build-and-shipping.md
extra/                own functions and textures, or finished packs (folder or zip) that belong into the same download
build/ look/ release/ server/ history/   made by the tool; never edit, never keep own files there
```

The files above the line belong to the project and are never overwritten. Only folders with the mark `.made-by-mckit` are cleared.

```json
{
  "name": "Neon Market", "namespace": "neon_market", "minecraft": "1.21.11", "platform": "paper",
  "languages": ["en", "vi"],
  "theme": {
    "name": "cyberpunk market", "base": "tech", "style": "neon", "emblem": "chip",
    "colors": {"frame": "violet", "deep": "ink", "accent": "#E0357F", "page": "silver", "glow": "neon"}
  },
  "parts": ["pack", "dialog", "shader", "map"],
  "welcome": {"title": "Neon Market", "subtitle": {"en": "Welcome", "vi": "Chào mừng"}, "effect": "neon", "overlay": "cinematic"}
}
```

- **colors**: `frame` metal and window frames, `deep` dark bodies and windows, `accent` buttons, gems and cloth, `page` light reading surface, `glow` light, effects and the title. A ramp name (`pack_kit.py kinds`), `"#RRGGBB"`, or six colours from dark to light.
- In every part they are the ramps `theme_frame theme_deep theme_accent theme_page theme_glow`, and `"theme": "project"` is the finished theme. Use these instead of fixed colours, then one change recolours everything. The shader part has the tints `theme_glow` and `theme_accent`. `make(theme)` gets the same five as `#RRGGBB`.
- Leave out `namespace`, `languages`, `style` and `extend` in the parts unless they differ: they come from here.
- `map/spawn.py` may also set `VIEWS` (the pictures of `look`: `map_render.py` views, `"!spawn"` = arriving player), `SKY`, `TINT` (`{"grass": "#59C93C"}`) and `SPAWN_YAW` (180 = players arrive looking north). `m.marks["spawn"]` is required.
- **One place for names.** An item is named once, as `title` in pack.json. Everywhere else write `{item:canopy_spear}`, and `{npc}` (the `npc` of mckit.json) and `{server}`. Renaming is then one edit.
- `"welcome": false` switches the first arrival off. `"plugin_jar": "path.jar"` ships a jar that Gradle built.
- Texts are a string or one string per language: `{"en": "Shop", "vi": "Cửa hàng"}`.

## Quests

`M add quests` writes three that work at once: find five things on the map, buy something, defeat something. The build adds the quest page, a line on the HUD, chat messages, rewards and a way in from the menu; dialog/menu.json needs no change. No plugin.

```json
{"quests": [
  {"id": "find", "icon": "gem", "title": {"en": "Lost treasures", "vi": "Kho báu thất lạc"}, "text": {"en": "Find 5: {item:trinket}", "vi": "Tìm 5 món: {item:trinket}"},
   "goal": {"find": "trinket", "count": 5}, "reward": {"coins": 60}},
  {"id": "deal", "title": "First deal", "text": "Buy one thing", "goal": {"buy": 1}, "reward": {"coins": 30}},
  {"id": "bread", "title": "A small favour", "text": "Bring 3 bread", "goal": {"bring": "minecraft:bread", "count": 3}, "reward": {"item": "minecraft:diamond", "count": 2}},
  {"id": "ruin", "title": "Trouble", "text": "Defeat 3 drowned", "goal": {"defeat": "minecraft:drowned", "count": 3, "at": "ruin"}, "reward": {"coins": 90, "item": "pearl_staff"}}]}
```

- `find`, `bring` and reward items are ids of pack.json or `minecraft:` ids. Free, reachable places far apart are chosen by the build; name your own with `"places": ["mark 1", ...]` or `"at": "mark"` (marks of the map).
- The enemies appear when a player with that quest comes near, and the card on the quest page takes players there. The server must not be on peaceful.
- At most nine. State: scores `NS.q_ID` (0 running, 1 finished, 2 paid) and `NS.n_ID`. `/function NS:quest/reset` starts over. Quests that branch, repeat daily or save other data need a plugin: [RPG design](rpg-feature-design.md).

**Figures.** A mannequin of the map whose name is the `npc` of a dialog page (`"npc": "{npc}"`) wears a costume drawn from the portrait and opens that page when it is clicked. More of them: a character and a page in menu.json, `d.npc_spot(m, x, z, "south", "Name")` in the map.

## What the build connects

`NS` is the namespace. One data pack also gets these:

| Function | Purpose |
|---|---|
| `NS:start/menu` | opens the first dialog page; players use `/trigger NS.menu` |
| `NS:start/first` | first arrival: title, menu button in chat, HUD, 250 coins. Once per player |
| `NS:start/kit` | one of everything |
| `NS:map/setup` | arrival point and figures, once per world |
| `NS:map/go/PLACE` | teleports; one for every mark of the map. Use them behind dialog buttons |
| `NS:effect/NAME` | every screen, sky and world effect |
| `NS:shop/buy {item:"trinket",price:25}` | the starter shop, in `extra/`; coins are the score `NS.coins` |

All in `release/COMMANDS.md`. For plugins, `release/plugin-strings.json` has menu titles, glyphs, dialogs and the SHA-1.

## Wishes and where they go

| Wish | Change |
|---|---|
| darker, moodier | darker `deep` and `page` in mckit.json; for the map darker `floor`, `path`, `top` in `LAND`, fewer lamps, `SKY` |
| more colour | stronger `accent`; keep `frame` calm |
| looks like every server | another landmark in `landmark()`, own shapes under `extend` in pack.json, a second voice in the dialogs |
| too empty | `d.detail_report` in the map guide lists the bare places; stalls, trees, props, a second district |
| another weapon, armour, button | one more entry in pack.json; give it a card in the shop page |
| another NPC | `characters` and a page in menu.json, `d.npc_spot` in the map |
| quests | `M add quests` |
| classes, levels, daily tasks, saving other data | a plugin: `M add plugin`, then [RPG design](rpg-feature-design.md) |
| a texture pack they already have | copy it into `extra/` |
| only the map, on a running server | no project needed: [map building](map-building.md) |
| fix a map they built by hand | do not rebuild it: build the new piece alone and paste it |

## Typical first messages

Read past the spelling, fill the gaps, do not ask back what you can choose.

| They write | You do |
|---|---|
| "make me a cool spwan with lava and a castel" | `new "Lava Keep" --theme "lava castle"`, look, improve, show. Nothing to ask |
| "lam cho minh server kieu rung ram co den co, co shop ban do nha" | `new` with `--theme "đền rừng rậm" --languages vi`; the shop is in the starter: give it their goods. Answer in Vietnamese |
| "i want a plugin where u get coins for killing mobs and a shop, i cant code" | `new "Mob Coins" --theme "their server" --parts plugin,pack,dialog`: compiles without Gradle, has coins and a shop. Write the kill reward in the plugin, `try`, let them kill a mob |
| "my menus are ugly, i have paper 1.21.4" | say in one sentence that this look needs 1.21.11 and offer to make the pictures now and the update with a backup later; go on with the pictures |
| "sv minh bi loi r, vao ko dc" and a log | no project: read the log, `tool find "server log error"`, name the cause in one sentence, repair it when you can reach the server, otherwise give the one step they must do |

## On the user's server

`deploy` works with Pterodactyl and Pelican panels (one key) and with SFTP. It was tested against a pretend panel only, never against a real one: say so, and let it make its backup.

1. Ask one thing: the web address where they manage the server. `M deploy --panel https://...` (or `--sftp name@host:2022`).
2. `M deploy --key` makes a private file outside the project and prints three lines for the user. The key never goes into the chat, the project or a command. If the user pasted it into the chat anyway: put it into the file, and advise them to make a new one afterwards.
3. `M deploy` looks at the server and prints the plan. Nothing is changed. Tell the user in plain words what will happen and how long players are offline. After a clear yes: `M deploy --yes CODE` with the code of that plan.
4. It stops the server, makes the panel's backup when the host allows one, moves every file it replaces into `mckit-before-...`, uploads the spawn world as a folder of its own, changes only the needed lines of server.properties, starts, reads the log, and puts everything back by itself when the server does not accept it. The old world stays.
5. The next time the world stays as the players left it and only the data pack is renewed; `--new-map` replaces it, `--keep-world` never touches worlds. `M deploy --rollback` goes back.

The resource pack needs a web address: a web space, or a release of the user's own GitHub repository (`gh release create`, with their yes). Then `M deploy --pack-url LINK`; the file behind it is compared with the build.

## When it goes wrong

| Message or symptom | What to do |
|---|---|
| Two parts contain the same file | rename the item or function in one; the message names both |
| Two tints share their first digits | change that colour by 16 in one channel |
| The plugin is not compiled | `prepare --java`, then `try` once; Paper brings the API |
| Port 25565 is in use | another server runs: `--port 25566`, the user joins `localhost:25566` |
| Not enough memory | close programs, or `--memory 800M` |
| Menus look plain in the game | the player declined the resource pack: Edit the server entry, Server Resource Packs: Enabled |
| The game asks for a login | the user has no account online: `--offline`, for this test server only |
| Failed to connect | the server is still starting, or another Minecraft version: it must be 1.21.11 |
| A change is not visible in the game | stop and start `try`; menus and armour effects load at the start |
| The user wants the old version | `undo`; only the colours: `undo --only colors`; one part: `undo --only map`; further back: `undo --list` and `--to` |
| "look --open" says that no window could be opened | send the picture `look/sheet.jpg` instead |

After a map change the test world is new; the old one stays in `server/old-worlds`.

## Limits

- Pictures are drawn offline: map textures are average colours, the hand and moving letters are missing. The game decides.
- Everything players see needs the resource pack; without it menus work in plain vanilla style. Chests from `NS:menu/...` do not lock their items without a plugin.
- The menu buttons for places use the coordinates of the installed world files, not of a pasted schematic.
- 1.21.11 only. Folia, Fabric, NeoForge and Bedrock have no project build: use the single guides.
