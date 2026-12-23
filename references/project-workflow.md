# Project workflow

One folder, one theme, one command line for a whole server look: resource pack, menus, dialogs, HUD, effects, spawn map and plugin. For the assistant that runs it; the user only talks. Works for Minecraft Java 26.3 and 1.21.11 on Paper, Purpur and vanilla, and as a trial for 26.4.1: see [Which Minecraft version](#which-minecraft-version).

`M` = `python <minecraftkit-root>/scripts/mckit.py`. Every command takes `--help`. Errors end with "What to do": do that yourself.

## From the first message to the server

1. **Brief.** Theme, name, languages and extras come from the message. "server bán đồ rừng rú cho mấy đứa bạn" is enough: a jungle market, small, Vietnamese. No name given: invent a fitting one. Write in the language of the user: `--languages vi`, or `en,vi` for a mixed community.
2. **New.** `M new "Neon Market" --theme "cyberpunk market" --languages en,vi`. Words choose the setting, the landmark and the stalls (`M themes` lists them: 25 settings from xianxia sect, lantern town and Viking bay to candy island, ghost hospital and Wild West). Vietnamese works with and without accents, and so do colours ("màu hồng", "black and gold"). When `new` stops and says that the wish is one thing (a boss, furniture, wings, a kill effect, a cutscene), open the guide it names and use the finished piece.
   **You understand the wish, the list does not.** When `new` stops at words it does not know ("trường học", "a cat cafe"), choose what comes closest yourself and repeat with `--as`: `--theme "sv trường học" --as "royal village red"`. Do the same when it heard the wrong thing. The user never hears about this. Words for the place work with every setting: harbour, mountain, cave, underwater (a glass dome), island; market, village, forest; temple, castle, tower, ruins, pagoda, spire, arena. **Read the lines "heard" and "not in it yet":** what is not in it yet you build yourself in the next round, or you tell the user. Never drop a wish silently. The size of the map ("nho nhỏ", "bé xíu", "vừa thôi", "a small harbour"), the number of quests ("1 nv") and phones ("chơi bằng đt") are understood wherever they stand in the wish. "Điểm danh", "kỹ năng", "nhạc nền", "daily", "skills" and "music" in the wish are made at once. Without a known setting the start is neutral: then set colours and shapes yourself. It builds at once, in about ten seconds.
   Layouts: plaza, street, terraces, ring (round a lake), harbour, canyon, courtyard, islets, and the small ones yard and cove (with water). Words of the wish choose one, otherwise the setting and the name do. `M plan` draws the plan with its rules, `M plan --options` shows the alternatives with their sizes, the small one always among them, `M plan --use cove` changes it; try several, every map script you had stays as `map/spawn-before.py`, `spawn-before-2.py` and so on. For a map the user cares about, show the plan picture before you polish the blocks.
3. **Look.** `M look` draws everything in about twenty seconds. Read `look/sheet.jpg`. Then show the user: `M look --open`, or give them `look/preview.html`. Do this before polishing.
4. **Improve.** Three rounds before you show it as finished: go through the [craft check](craft-check.md), look at the real picture, name the three weakest spots, repair them, `M build`, `M look`. Judge silhouettes, contrast, empty ground, text in every language, the plain menus. The starter is the floor, not the result: give weapons, texts, landmark and shop the idea of this server.
5. **Check.** `M check`. Fix what BREAKS, then what to LOOK AT. Exit code 1 means it would fail in the game.
6. **Try.** Get the user's yes to the Minecraft EULA. `M try --smoke --accept-eula` starts a real server and lets a pretended newcomer do everything once: arrive, open the menu, jump to a place, buy, follow a quest, talk to the figure, use a gate, die and come back. Then `M try` in the background; when it prints "Ready", tell the user: open Minecraft in the version it names, Multiplayer, Direct Connection, `localhost`, accept the resource pack. The first player gets operator rights and one of everything. `M try --stop` when they are done.
7. **Ship.** `M ship`. Report what is in the zip and both lists, tested and not tested. "Put it on my server" continues with [hosting](hosting-vps-sftp-ops.md).

| Command | What it does |
|---|---|
| `new NAME --theme WORDS` | `--as "royal village red"` (your choice from the list), `--parts pack,dialog,quests,shader,map,plugin` (default without plugin and quests; the word quests in the theme adds them, "one quest" or "2 nhiệm vụ" that many), `--languages`, `--colors "accent,deep,frame,glow,page"`, `--style`, `--platform`, `--folder`; the version: `--minecraft 26.3`, or `--server FOLDER_OR_ADDRESS` of the server it is for |
| `add PART` | writes a starter for a missing part; existing files stay |
| `add daily`, `add skills`, `add scene` | working pages and sounds without a plugin, see below |
| `get NAME` | a finished piece of our website into the project, see the list at the end; `--from FOLDER` without a download |
| `status` | what exists, what changed, the next step |
| `build` | only what changed, then joins everything in `release/`; `--all` for everything |
| `plan` | the plan of the map as a picture, with what its rules say; `--options`, `--use LAYOUT` |
| `look` | `--only map` while you work on the map; `--open` for the user |
| `check` | what breaks, and what a visitor would trip over: buttons that do nothing, purchases that give nothing, raw words such as `null` in texts. `--vanilla client.jar` also checks names of vanilla files; `--json` lists all |
| `version`, `version 26.3` | which Minecraft version the project is for; moves it there, or back |
| `try` | `--smoke`, `--stop`, `--offline` (no Minecraft login), `--port`, `--fresh`, `--memory 800M`, `--paper JAR` |
| `try --guest NAME --fresh-copy` | the server as finished ones are, for somebody who only plays: no operator rights, no test kit, worlds nobody has been in. They are deleted at the end; the test world is not touched |
| `ship` | `INSTALL.md`, `INSTALL.vi.md`, lines for `server.properties`, one zip. `--server`: a finished server that starts with a double click |
| `undo` | the version before the last change; `--list`, `--to N`; `--only colors`, `--only theme` or `--only PART` brings back one thing and keeps the rest |
| `deploy` | puts it on the user's server: a plan first, then `--yes CODE`; `--rollback` |
| `prepare --java` | numpy, Pillow and Java 25 without administrator rights; it runs servers of both versions. `--report` only looks |
| `tool find "words"`, `tool run NAME --json '{}'` | every other tool of the kit that reads, checks or writes a new file |
| `tool change NAME --json '{}'` | tools that change a server, a world or existing files: say what will happen and get a yes first |

## Which Minecraft version

The kit finds it; never ask the user. It is one word in mckit.json: `"minecraft": "26.3"`.

| What you know | The version |
|---|---|
| the wish names one: "sv 26.3", "mc 1.21.11", "bản mới nhất" | that one |
| there is a server: `new ... --server FOLDER`, or `--server play.example.com` | what that server runs, read from its files or from its answer |
| nothing | 26.3: more Paper servers run it than any other version (43 %, bStats, 23 December 2026) |
| the project is older and has no such word | 1.21.11, and it stays so |

| Version | Java | State on 23 December 2026 |
|---|---|---|
| 26.3 | 25 | supported by PaperMC, stable |
| 1.21.11 | 21 or newer | no more repairs from PaperMC since June 2026; good while plugins hold a server there |
| 26.4.1 | 25 | a trial: PaperMC calls its builds alpha. To look at, not for a world people care about |
| 26.1, 26.2 | 25 | the project is made for 26.3; its packs hold these forms too, nobody tried them |
| older than 1.21.11 | | cannot show these menus and items: the server has to be updated first, [how](moving-between-versions.md) |

- The parts are drawn in one form. The last step of the build translates both packs; for 26.x one zip holds the forms of all versions from 1.21.11 to 26.4.1. World folders and plugins belong to one version. `release/INSTALL.md` says which.
- **To another version:** `M version 26.3`. It keeps the present state in the history, builds, and names what is left to do: plugins in `extra/plugins` need the file for that version. `M version 1.21.11` is the way back, `M undo` too. Then `M try --smoke`.
- The test world goes along, and a copy of it stays in `server/old-worlds`: no older server can open a world that 26.x has rebuilt. Going back brings that copy back. A finished server (`ship --server`) is copied as a whole beside itself first.
- **A server people play on:** first the server, `python <minecraftkit-root>/scripts/server_setup.py upgrade FOLDER --to 26.3`, then the project, then `M deploy`. `deploy` stops at a server of another version and names the command that is missing. The order that keeps worlds, and what every message means: [moving to another version](moving-between-versions.md).
- Everything players do is the same in both versions. What the translation cannot do stands in `M check`: on 26.3 the light on worn armour does not wander.

## The folder

```
mckit.json            theme, languages, parts, version, welcome, gates
pack/pack.json        weapons, armour, items, menus, HUD, effects          guide: gui-hud-and-vfx.md
dialog/menu.json      pages of the server menu; the first page is home     guide: dialog-skins.md
quests/quests.json    things to find, buy, bring, defeat                   this page, Quests
shader/effects.json   features of core_shader_kit.py                       guide: core-shader-effects.md
map/spawn.py          def make(theme): builds and returns the map          guide: map-building.md
plugin/               plugin.yml, config.yml, src/main/java                guide: plugin-build-and-shipping.md
extra/                own functions and textures, or finished packs (folder or zip) that belong into the same download;
                      extra/plugins/: finished plugins and their settings folders, for the test server and the package
build/ look/ release/ server/ history/   made by the tool; never edit, never keep own files there
```

The files above the line belong to the project and are never overwritten. Only folders with the mark `.made-by-mckit` are cleared.

```json
{
  "name": "Neon Market", "namespace": "neon_market", "minecraft": "26.3", "platform": "paper",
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
  {"id": "find", "icon": "gem", "title": {"en": "Lost treasures", "vi": "Kho báu thất lạc"}, "text": {"en": "Find 5: {item:old_map}", "vi": "Tìm 5 món: {item:old_map}"},
   "hint": {"en": "Follow the sparks, reward 60 coins", "vi": "Đi theo đốm sáng, thưởng 60 xu"}, "guide": true, "goal": {"find": "old_map", "count": 5}, "reward": {"coins": 60}},
  {"id": "deal", "title": "First deal", "text": "Buy one thing", "goal": {"buy": 1}, "reward": {"coins": 30}},
  {"id": "bread", "title": "A small favour", "text": "Bring 3 bread", "goal": {"bring": "minecraft:bread", "count": 3}, "reward": {"item": "minecraft:diamond", "count": 2}},
  {"id": "ruin", "title": "Trouble", "text": "Defeat 3 drowned", "goal": {"defeat": "minecraft:drowned", "count": 3, "at": "ruin"}, "reward": {"coins": 90, "item": "pearl_staff"}}]}
```

- `find`, `bring` and reward items are ids of pack.json or `minecraft:` ids. Free, reachable places far apart are chosen by the build; name your own with `"places": ["mark 1", ...]` or `"at": "mark"` (marks of the map).
- **Players are shown the way.** A click on a find quest closes the menu, and for twenty seconds sparks fly from the player to the nearest thing he has not found. With `"guide": true` the sparks also come by themselves for four seconds, at the start and every twenty seconds. The card of a fight takes him there. With `"on_click": true` its enemies wait at the loneliest place and come only for who clicked the card; without it they appear when a player with that quest comes near; the server must not be on peaceful.
- **Say it on the screen.** `hint` is the small line below title and progress: where to look and what it brings, at most about 45 letters. Without it players see "0/5" and do not know of what.
- What a quest hides is an item of its own in pack.json, never one the shop sells: who buys it wonders why the quest does not count it.
- At most nine. State: scores `NS.q_ID` (0 running, 1 finished, 2 paid) and `NS.n_ID`. `/function NS:quest/reset` starts over. Quests that branch, repeat daily or save other data need a plugin: [RPG design](rpg-feature-design.md).

**Figures.** A mannequin of the map whose name is the `npc` of a dialog page (`"npc": "{npc}"`) wears a costume drawn from the portrait and opens that page when it is clicked. More of them: a character and a page in menu.json, `d.npc_spot(m, x, z, "south", "Name")` in the map. Several people for one page: `"npc": {"Rosa": "seller", "Finn": "helper"}`, name and key in `characters`.
A new map has a guide, an innkeeper in the tavern and two people behind the stalls who open the shop. Whoever is hit turns round and complains (`npc/NAME/hit`); nobody can be hurt.
**In a world without a map of this project**: stand on the spot, look where the figure shall look, `/function NS:npc/NAME/place`. Again moves it, `npc/NAME/remove` takes it away. NAME is the name in small letters: `aria`, `ong_tu`.

## Pages without a plugin

`M add daily` and `M add skills` write a finished page, its functions and a button on the first page. Both work with coins and quests; without the part pack the gifts are vanilla items and skills cost experience levels. Change the description and build: page and functions follow. A page you redesigned in menu.json is never overwritten; then you keep its texts right yourself.

| File | What you set |
|---|---|
| `extra/daily/daily.json` | seven gifts: `coins`, or `item` with `count` (an id of pack.json or `minecraft:bread`), `icon`, `text` |
| `extra/skills/skills.json` | `pay` (`coins`, `levels`), `price` per level, up to twelve skills: `attribute`, `step`, `how` |

- `attribute` is any player attribute of the game: `max_health`, `movement_speed`, `attack_damage`, `armor`, `block_break_speed`, `safe_fall_distance`, `luck`, `scale`. `how`: `add_value` adds the step, `add_multiplied_base` adds a share (0.08 = 8 percent). Skills stay after death.
- **The day.** Data packs do not know the date. Without a plugin a new day begins after every 24 hours the server ran, which fits a server that is always on. The starter of `M add plugin` writes the real date, then it changes at midnight. In your own plugin, every minute: `board.getObjective("NS.day").getScore("#date").setScore((int) LocalDate.now().toEpochDay())`.
- Test: `/function NS:daily/next_day` allows the next gift, `NS:daily/reset` and `NS:skills/reset` start over.
- Skills that are cast, trees with branches and classes need a plugin. The chests `skills`, `daily`, `shop` and `profile` in pack.json are pictures for such a plugin: alone they do nothing on a click, and players can take the items out. Offer the user the dialog pages, not the chests.

## Music, sounds and things at places

`M add scene` (also `add music`) starts with music, sounds at places of the map and a button "Music" that switches it off per player. Everything stands in `extra/scene/scene.json`:

```json
{"music": {"tracks": ["market.ogg", "cat"], "volume": 0.35, "pause": 20},
 "sounds": [{"at": "inn", "sound": "minecraft:block.campfire.crackle", "every": 4, "hear": 14}],
 "things": [{"at": "shop", "move": [2, 0, 1], "look": 180, "run": "xmas:set/fireplace"},
            {"at": "inn", "look": 90, "run": "baker:play/npc_baker/knead", "keep": "baker.root"}]}
```

- `at` is a mark of the map or `[x, y, z]` as F3 shows it, `move` shifts it, `look` is the direction (0 south, 90 west, 180 north, 270 east).
- **music**: own tracks lie as `.ogg` beside the file; the length is read from them. The discs of the game work by name (`cat`, `far`, `wait`, `relic`, `mellohi` ...). Only use music the user may use. The game's own music is silent as long as our pack is active. How loud it is: `volume` here, and the slider Music of each player.
- **things** run a function once at a place, when the first player comes near: furniture, a figure, blocks. With `keep`, the tag of an entity, it runs again whenever that entity is missing: for clips that a restart ends.
- A character that moves: `M get five-npcs`, then `python <minecraftkit-root>/scripts/clip_pack.py pack extra models/npc_baker.bbmodel --namespace baker` writes both packs into `extra/`; the tag is `baker.root`.
- `/function NS:scene/report` names the things that did not appear (often the place is blocked), `NS:scene/again` places all once more.
- Details of sounds.json: [resource packs](resource-and-data-packs.md), section 9. Sounds that follow the hour: [living sky](living-sky.md).

## Gates to other places

Every starter map has two gates with a sign and a field of light. They work as soon as they have a target; until then a player who steps in is told that the gate is not open yet. `new`, `check` and `ship` name the gates that still wait. **Ask the user where they lead, or offer places that exist.** The name is the text on the sign, as `new` prints it; capitals and accents do not matter.

```json
"gates": {"Survival": "the_nether 0 80 0", "Arena": "landmark"}
```

| Target | Example | What happens |
|---|---|---|
| place of this map | `"landmark"`, `"shop"`, `"spawn"` | the mark, or the nearest free ground beside it |
| another gate | `"Arena"` | three steps in front of that gate, with the back to it |
| coordinates | `"100 64 -20"`, `"100 64 -20 90"` or `[100, 64, -20]` | the fourth number is the direction: 0 south, 90 west, 180 north, -90 east |
| another dimension or world | `"the_nether 0 80 0"`, `"my_worlds:mine 0 64 0"` | `nether` and `end` work too; the world has to exist on the server |
| another server | `"server:survival"` | a window asks first, then the player sends `/server survival` with that click |

- **A server needs a proxy** (Velocity or BungeeCord) that knows this name and lets players use `/server`. A data pack cannot move a player to another server by itself, hence the click. Without such a proxy the game calls the command unrecognized and asks whether to run it. Without the click: a portal plugin at that gate, and no target here.
- **Arrival.** Places and coordinates on this map are checked while building; a spot in a wall, in lava or in a gate is moved to free ground, and `check` says so. In other worlds the ground is checked when the player steps in: first at these coordinates, then within 12 blocks, then within 48, at that height or below it. So he may arrive some steps away, and not at the same spot every time; for one exact spot build a floor there. Water, lava and fire do not count. Without such ground the player stays and is told why. The void around the map has no ground.
- **Nobody is sent straight back.** Whoever used a gate has the tag `NS.gate` until he stands outside of all gates.
- Four times a second the server looks into the light of each gate, nothing more. Spectators are left out. Without the block behind the gate nothing happens, so the data pack is harmless in a world without this map.
- Functions: one per gate, `NS:gate/survival`; also good behind a dialog button. More gates: `d.portal_gate(m, x, z, "south", label="Mine")` in map/spawn.py. A gate of your own building: `m.marks["portal/Mine"] = (x, y, z)` on the tile the player steps on.
- Test: walk through every gate once, there and back.

## What the build connects

`NS` is the namespace. One data pack also gets these:

| Function | Purpose |
|---|---|
| `NS:start/menu` | opens the first dialog page; players use `/trigger NS.menu` |
| `NS:start/first` | first arrival: title, menu button in chat, HUD, 250 coins. Once per player |
| `NS:start/kit` | one of everything |
| `NS:map/setup` | arrival point and figures, once per world |
| `NS:map/go/PLACE` | teleports; one for every mark of the map. Use them behind dialog buttons |
| `NS:gate/LABEL` | what one gate does: teleport, question or message |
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
| another NPC | `characters` and a page in menu.json, `d.npc_spot` in the map; in another world `/function NS:npc/NAME/place` |
| quests | `M add quests` |
| a gift every day, check-in | `M add daily` |
| skills, stronger players | `M add skills` |
| music, a crackling fire, bells | `M add scene` |
| furniture, a baker, something that belongs to a place | `M get christmas-furniture`, then `things` in scene.json |
| gates that lead somewhere, a portal to the survival world | `"gates"` in mckit.json, see Gates to other places |
| land to survive in, with Nether and End ("sv sinh tồn", "SMP") | `"land": true` in mckit.json; `new` writes it by itself when the wish names survival, see [survival land](survival-land.md). Plugins for ranks, claims and homes: [a server from zero](server-from-zero.md) |
| a minimap, clothes for players | `"minimap": true`, `"wardrobe": true` in mckit.json |
| always night, always noon | `TIME = "night"` in map/spawn.py, or `"time": "night"` in mckit.json |
| a boss | `M get BossStage`, then [bosses](boss-craft.md) |
| classes, spells, quests that repeat, saving other data | a plugin: `M add plugin`, then [RPG design](rpg-feature-design.md) |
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
| "my menus are ugly, i have paper 1.21.4" | say in one sentence that this look needs 1.21.11 or newer and offer to make the pictures now and the update with a backup later; go on with the pictures |
| "sv mình lên 26.3 rồi, menu hỏng hết", "we updated and nothing works" | `M version 26.3`, `M try --smoke`, then `M deploy`; a pack without a project: `scripts/pack_port.py` |
| "chữ hơi nhỏ", "the letters are too small" | `"text_size": "large"` at the top level of dialog/menu.json, build, look; the player can also raise GUI Scale in the options |
| "đổi sang tông cam", "make it orange" | an accent such as `#E8641B` in the colours of mckit.json, or the ramp `pumpkin`; build, look |
| "sv minh bi loi r, vao ko dc" and a log | no project: read the log, `tool find "server log error"`, name the cause in one sentence, repair it when you can reach the server, otherwise give the one step they must do |

## On the user's server

A server folder on this computer: `M deploy --folder PATH`, with `--keep-world` for a world people play on; the server must be stopped. No key needed, tried on a real server. A project with a survival land goes to a server with `ship --server` instead.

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
| Failed to connect, "Outdated client" or "Outdated server" | the server is still starting, or the game has another version: it must be the one `M version` names |
| Failed to load registries, the server ends by itself | packs of another version: `M version`, then build and copy the files again |
| "You are not whitelisted" on a new server of 26.x | since 26.3 a new server lets only listed players in: `whitelist off`, or `whitelist add NAME` |
| A change is not visible in the game | stop and start `try`; menus and armour effects load at the start |
| The user wants the old version | `undo`; only the colours: `undo --only colors`; one part: `undo --only map`; further back: `undo --list` and `--to` |
| "look --open" says that no window could be opened | send the picture `look/sheet.jpg` instead |

After a map change the test world is new; the old one stays in `server/old-worlds`.

## Finished pieces you can use at once

Made with this kit, free to use on servers. `M get christmas-furniture` downloads one, compares its SHA-1 and puts every file in its place. By hand: https://salyys1.github.io/minecraftkit/downloads/ and the file name.

| File | What it is | In a project | SHA-1 |
|---|---|---|---|
| `christmas-furniture.zip` | twelve pieces to sit on, light and open: tree, fireplace, sleigh, chair, train, lamp, table | joins; `xmas:set/fireplace` in `things` | `3839dc71bae0dde288a5aafdb4a3553bbcbbc986` |
| `kill-effects.zip` | five scenes when a player kills a player: shark, gate to hell, lotus, black hole, sword from the sky | joins; players choose with `/trigger kill_effect` | `4b7d2dd4a8f201a03236c90ff013e1cb1d133a71` |
| `sky.zip` | nine skies with a whole day each, sunrise, clouds, stars, weather | joins; `/function sky:menu` for operators | `1c8c9aa2059f86230ae94617601d7cdfc73b13ba` |
| `moc-font.zip` | pixel letters with all Vietnamese accents | joins; `font: "moc:bold"` in texts | `09c712872962debe7c59a700b7842f820d1a6694` |
| `five-npcs.zip` | baker bear, fishing cat, lantern rabbit, drumming toad, sleepy guard, each with four clips | Blockbench files in models/; `clip_pack.py` makes packs of them without a plugin | `cbddf7d43ec3b13a80c22f364b80ffcb5256c7ee` |
| `five-animated-models.zip` | dragon, alchemist at work, sword, triple bow, film lantern | Blockbench files in models/ | `9c70daf545040ca2923b3fac99ec24719f3da991` |
| `BossStage-1.1.0.jar` | plugin with five boss fights and a slime king as mini boss, arena, phases and rewards | extra/plugins; also needs BetterModel, see [bosses](boss-craft.md) | `80afc7ffe7160e4fe7ca1d5500306e035c653c1f` |
| `wild.zip` | shrine, tower and trader camp that generate in new land and tell one story | for a survival world: one of its two data packs into `datapacks` | `8e6e0cfb2fd447a049e997c56fb7a9966e134474` |
| `mythic-bosses.zip` | five bosses with a second form, marks on the ground, loot | for servers that own MythicMobs Premium and ModelEngine | `f940529a5c342ac8e21bab2877b03a47acd346de` |
| `pixel-interface.zip` | three complete interfaces: wood, crypt, space station | instead of our own menus, for a server without a project | `45a21e3be593055678995dbf04c9747327b5177e` |
| `server-effects.zip` | screen, sky, text and world effects with a menu to try them | not needed: the part shader has them | `1d30d355db446e5dd59d490ba3202de700a58c59` |
| `minimap-waypoints.zip` | minimap and waypoints of the four season islands | not needed: `"minimap": true` | `8d3ed081f37d4ba3659eebf58344afc36b063510` |
| `wardrobe.zip` | clothes, hair and skin tones in a menu with a turning figure | not needed: `"wardrobe": true` | `6a5d2cb6502fa4e598f9a5b41d20cdb2964fcd3e` |
| `four-seasons-spawns.zip` | four spawn islands: spring, summer, autumn, winter | own worlds; copy as the README says | `c1648d1f5b35e520a845752cb7b1139da70602cf` |
| `khaz-tharn.zip` | dwarven hall under a mountain | own world; copy as the README says | `472a795b3aa691f8014afbcaea21e95dd96f8bca` |

Look at a piece in the test server before you promise it. Change colours and names where they do not fit the setting: a finished piece in a strange style looks pasted.

## Limits

- Pictures are drawn offline: map textures are average colours, the hand and moving letters are missing. The game decides.
- Everything players see needs the resource pack; without it menus work in plain vanilla style. Chests from `NS:menu/...` are pictures: without a plugin nothing happens on a click and items can be taken out.
- The menu buttons and gates for places use the coordinates of the installed world files, not of a pasted schematic.
- 26.3 and 1.21.11, 26.4.1 as a trial. Folia, Fabric, NeoForge and Bedrock have no project build: use the single guides.
