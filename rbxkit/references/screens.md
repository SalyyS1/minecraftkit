# Screens: windows, buttons, HUD, signs

Everything flat in a game is made with `Kit/Client/UI`. All windows share one order, each style builds it from its own material. The parts keep letters readable, buttons as large as a finger, the thumbs and Roblox's own buttons free, and they work with mouse, finger and controller. `rbx screens` shows and measures all of it without Studio; `rbx check` says when a window is bad.

## A new window in forty-five lines

This is the whole file. Copy it, change the name and the inside, and add `"Screens/Baker"` to `ORDER` in `Client/Main.client.luau`. `UI.choice` brings list, detail, button, money, search, controller and all other days (loading, empty, too expensive, locked, refused).

```lua
-- src/ReplicatedStorage/Client/Screens/Baker.luau
--!strict
-- The window of the baker: three kinds of bread at the left, the chosen one with its price at the right.
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local States = require("@game/ReplicatedStorage/Kit/Client/Interface/States")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")

local BREADS = {
	{ id = "bun", name = "Poppy bun", about = "Runs you 10 s faster.", price = 15, icon = "apple" },
	{ id = "pretzel", name = "Storm pretzel", about = "The wind leaves you alone.", price = 40, icon = "luck" },
	{ id = "loaf", name = "Harbour loaf", about = "Enough for your whole crew.", price = 1500, icon = "people" },
}
local Baker = {}

function Baker.start()
	local window
	local function offer(bread) -- what the card and the button say: price, "216 more", tick, lock, "One moment"
		return UI.offer({ price = bread.price, icon = "coin", have = MyData.get("coins") or 0, waits = States.waits(bread.id), press = function()
			States.wish(bread.id, function() return Messages.buy:askAsync(bread.id) end, window.draw)
		end })
	end
	window = UI.choice({
		name = "Baker", title = "Warm bread", money = { key = "coins", icon = "coin" },
		things = function()
			local list = {}
			for i, bread in BREADS do
				local state, note = offer(bread)
				list[i] = { id = bread.id, name = bread.name, icon = bread.icon, state = state, note = note, bread = bread }
			end
			return list
		end,
		detail = function(thing)
			local _, _, main = offer(thing.bread)
			return { name = thing.name, line = thing.bread.about, thing = thing, main = main }
		end,
		empty = { icon = "clock", text = "The oven is still cold", note = "Come back when the lamp is lit." },
	})
end

return Baker
```

A window opens when the player asks: a button of the HUD with the same name, `UI.open("Baker")` in the function of a prompt, or `key = "B"`. Then `rbx screens Baker`, and look at the picture.

## Which order for which question

| The player asks | Order | With |
|---|---|---|
| What do I choose? shop, bag, pets, towers, levels, looks | things left, the chosen one right, the main button at its foot | `UI.choice` |
| What does he want from me? | panel at the lower edge: face, words, two to four answers, the last one leaves | `Talk.say` |
| How did it go? | left the picture and **one** large number with its sentence, right the players, below Home and Again | `Podium.show` |
| Do I really want that? Bad news? | small window: one picture, one line in large letters, one or two sentences, two buttons | `UI.ask{ title, first, text, yes, no, icon }` |
| How do I make it quieter? | one row for one thing, what moves stands at the right margin | `Settings.start`, own rows: `UI.setting(words, part, value)` |
| What do I have, what now? | plates at the rim, the middle stays free | `UI.hud`, `UI.goal`, `UI.friends` |

**`UI.offer`** knows the five cases and says them the same way in every window: `price`, `icon`, `have` (what the player owns of it), `unit` ("coins", for "216 more coins"), `yours = true` (tick, "Yours"), `locked = "Level 8"` (the condition in two or three words; it stands on the card and on the button), `waits = States.waits(id)` ("One moment"), `verb = "Adopt"`, `press`. It gives back the state and the note for the card and the main button for the side.

**`UI.choice`** gives back a window with `draw()` (after a change; money, saves and wishes do it by themselves), `choose(id)` (shows one of the things, for example from a talk; a second tap of the player on the chosen card never buys, it points at the button or says why not yet) and `say(words)` (a reason in the place of the picture). More fields: `tabs`, `search`, `first = function(things) return id end` (what is chosen when it opens; else the first that is not locked), `head`, `opened`, `closed`, `key`.

`detail` may return: `name`, `line` (one sentence), `rarity`, then **one** of `thing` (shown large), `rows` with `heads` (a comparison: `{ "Reach", "22", "26", "b" }`, b is better), `inside = function(frame)` (anything else); `main` and up to two quiet `more` buttons. A thing may carry `picture`, `model`, `creature = "gull"` (one of the creatures in `references/motion-and-characters.md`, whole and in 3D; the pictures of `rbx screens` leave its place empty), `who` (a face), `count`, `new`, `locked`, `tab`, `rarity`.

## The rules an own window keeps

The parts above do it by themselves. Whoever leaves them has to do it by hand; `rbx screens` names most slips.

1. **One question, one green button.** Green means "can be done now" and stands once, at the lower right, 57 units high. All others are `kind = "plain"`. Real money is `kind = "robux"`, a loss `kind = "bad"` with `UI.hold`.
2. **A button that is off says why in its own words**: "316 more coins", the lock and "Level 8", "One moment". Never a grey "Buy".
3. **A price stands bare**, sign and number. A plate around it would look like a button.
4. **One sign for "chosen"**, that of the style. No second frame, no glow.
5. **States are words and signs**: tick and "Yours", lock and the way to it ("Win a night with fog"), "New". A colour alone says nothing to one player in twelve. Rarity always with its word.
6. **Four sizes of letters**: `title` (only the title), `lead` (names, numbers, buttons), `text` (sentences), `small` (notes); `big` for the one number of a result. Shorten, never shrink.
7. **Two families of letters**, from the style. No own font.
8. **One margin** (`Core.IN`, 13) and **one gap** (`Core.GAP`, 8). Equal things are equally large; the same piece stands at the same place in every card.
9. **The thing itself is the picture**: model or drawn picture before a sign, two thirds of the height of its card.
10. **At most three lines of text**, 25 to 45 letters each. What is longer becomes a page or goes.
11. **Colours by name** (`"text"`, `"card"`), never a number: then the window fits every style.
12. **Take away until it hurts**: no sign before every line, no frame around a frame, no sentence that praises.

## What is always on the screen

```lua
UI.hud{
	money = { { key = "coins", icon = "coin", word = "coins", add = function() UI.open("Shop") end } }, -- follows MyData.get("coins"); the word goes after two changes
	buttons = { { name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag" } },            -- at most four, words of up to eight letters; opens the window of that name
	bars = { { name = "Health", icon = "heart", color = "bad", value = 1 } },                             -- UI.meter("Health", 0.4)
	goal = { text = "Catch three fish", icon = "fish", now = 1, of = 3 },                                 -- what to do now: six words and a picture. UI.goal{ … }, UI.goal(nil)
}
```

```lua
UI.friends{ { name = "Mia", userId = 1, icon = "hammer", text = "Soup Tower" } } -- up to five at the right edge: face, name, what they carry
UI.fly("coin", workspace.Stall.Counter, "coins", 3)                              -- three coins fly from the stall to the counter; the number comes from the save
UI.dot("Bag", 3)                                                                 -- three new things in the bag; only one dot is shown at a time
```

What is needed once an hour stands behind one of the buttons. Under an open window, a question or a talk the touch buttons and keys of `Controls` rest by themselves.

## Parts

Every part takes one table and gives back the object. What can change later is changed with `UI.set(part, value)`.

| Part | For | Example |
|---|---|---|
| `UI.button` | anything that is pressed; kinds `good plain bad robux` | `UI.button{ text = "Buy", price = { icon = "coin", text = "120" }, press = fn }`, later `UI.set(b, { text = "Sold", enabled = false, why = "You own it" })` |
| `UI.iconButton`, `UI.badge` | square buttons, a dot or number on them | `UI.iconButton{ icon = "gear", text = "Settings", press = fn }` |
| `UI.hold` | what cannot be taken back | `UI.hold{ text = "Delete", done = fn }` |
| `UI.text` | words in the four sizes | `UI.text("Old Pike", { size = "lead", strong = true })`; `wrap = true, lines = 2` for several lines |
| `UI.icon` | over 100 drawn signs | `UI.icon("fish", 30)` |
| `UI.split`, `UI.detail`, `UI.table` | list and detail for a window that `UI.choice` does not fit | `local left, right = UI.split(body)`, `UI.detail(right)({ name = …, main = … })` |
| `UI.card`, `UI.box`, `UI.row`, `UI.pad` | plates and order | `UI.box(nil, 44, {}, { UI.row("across", 8), a, b })`; nil means as wide as the parent |
| `UI.list`, `UI.grid`, `UI.scroll` | many things; only what is seen exists, 500 are no problem | `UI.grid{ items = fish, cell = Vector2.new(90, 100), draw = fn, empty = "No fish yet" }` |
| `UI.tabs`, `UI.search`, `UI.switch`, `UI.slider` | choosing, finding, setting | `UI.slider{ value = 0.6, usual = 0.6, change = fn }` |
| `UI.bar`, `UI.ring`, `UI.counter`, `UI.timer` | numbers that move | `UI.timer{ ends = serverTime, done = fn }` |
| `UI.hotbar` | up to nine things to hold | `bar.Position = UDim2.new(0, UI.dock(), 1, -8)` puts it between the thumbs |
| `UI.toast`, `UI.banner`, `UI.countdown`, `UI.jump` | short messages | `UI.toast("Basket full", "bad")`, `UI.banner{ title = "Storm!" }`, `UI.jump("+25", part)` |
| `UI.make` | everything else | `UI.make("Frame", { BackgroundColor3 = "card", Size = … }, { child, child })` |

Colours are names of the style: `text soft light` for words, `paper card line` for grounds, `main` the accent, `good bad gold robux new off edge` with their fixed meaning; a step in percent when needed: `"main-20"`. Sizes are units of a phone lying on its side, about 710 x 340 below the top bar; larger glass scales them up, windows a little more than the HUD.

## Ready windows

Each is a module in `Kit/Client/Screens`; the first lines of its file hold an example. You fill in tables and functions, the server decides. Each answers a question of a player. A window that answers none is left out.

| Window | The question |
|---|---|
| `Shop` | What can I buy next, and what does it do for me? `keeper = { name, who }` answers with his face when the server says no |
| `Bag` | What do I have, what is it worth, is there still room? Also for looks: `worn`, `new`, `locked = "Win ten nights"` |
| `Quests` | What is worth doing now, how far am I, what do I get? |
| `Daily` | What do I get today, what waits tomorrow? |
| `Codes` | Does my code still work, and what did it give me? |
| `Board` (also as a sign in the world) | Who is best, where do I stand, how much is missing? |
| `Trade` | What do I give, what do I get, did the other one change something? |
| `Offers` (passes and products, with chances) | What do I get for my money, for how long, what does it cost? |
| `Vote`, `Podium`, `Spectate` | What do we play next? How did I do, what did I get? How is it going without me? `Podium` takes `titles` ("Best throw", with a face) in place of the three steps |
| `Talk` (a character speaks) | Who speaks to me, what does he want, what can I say? |
| `Settings` | How do I make it quieter, calmer or clearer for me? |
| `World` (names over heads, bars of bosses, prices) | Who is this, how strong is it still, what does that cost? |

**Faces.** `Talk.say{ who = model, mood = "happy" }` and every `who` show the figure itself through a small camera, no upload: `Portrait`, six moods (`calm happy sad angry surprised shy`). Who stands in the village comes from `People`: `references/motion-and-characters.md`.

`Guide` leads a new player, `Loading` shows what is still on its way, `ChatColours` gives the chat the colours of the game.

## The other days of a window

A window is finished when all of these are answered. The ready ones and `UI.choice` do; `rbx screens --kit --states` shows them.

| Day | What the player sees |
|---|---|
| The save is on its way | "One moment", after 20 seconds an honest sentence. Never "empty", never 0 coins |
| Nothing there | what is missing and the way to it: `empty = { icon, text, note, button = { text, press } }` |
| Too expensive, locked, owned | the note on the card and the button say it: "340 more", the lock with its condition, a tick |
| Pressed | "One moment"; a second press does nothing |
| Refused | the reason in words, from the server: `return false, "Your basket is full"` |
| No answer | after 8 seconds: "Look at what you have before you try again." Never "nothing was taken" when nobody knows |
| Full | "Full: 20 of 20", and one sentence says what to do |
| One thing, fifty things | one stands large in the middle; of fifty a part of the next row shows that more follow |
| Long words | a second line, then dots, and the whole of it at the side |

In a window without `UI.choice`, `Interface/States` does it:

```lua
local cover = States.cover(body)
local function draw()
	if not States.saved(cover, draw) then return end                                          -- the save is not here yet: it says so and calls draw() again
	cover(if #fish == 0 then { icon = "fish", text = "No fish yet", note = "The perch bite at the dock." } else nil)
end
States.wish("sell", function() return Messages.sell:askAsync() end, draw)                     -- draw() when the waiting begins and when it ends
```

`buy`, `claim`, `take` and the actions of `Bag` go through it by themselves: return `true`, or `false` and a reason. A message without an answer (`send`) works too; then only the save shows what happened. An answer needs `answer = true` in `Messages`.

## Manners that are built in

- Nothing opens by itself in the first five minutes. A window that tries stays closed, its button gets a dot, the output says why. Votes and results of a round say so: `UI.open("Vote", "round")`.
- One window at a time. The cross, a tap beside it and B on a controller close it. On a phone the HUD makes room.
- `Offers` never opens itself, takes prices from Roblox, shows chances beside the button and hides luck where the law forbids it.
- Whoever has less motion switched on in his system sees no springs and no flying coins, only the last picture.

## Look at it

`rbx screens` draws the HUD and every window of the game on a small phone, a tablet and a monitor and names what is wrong, with the place. Open the sheets at full size. "bad" has to go; `rbx check` counts it, too (row `windows`). Numbers find what is cut off, too small, uneven, doubled or cannot be read; these questions need eyes:

1. Does the eye know in one second what is most important?
2. Would these words fit a sign in this world? See `references/words.md`.
3. Is anything on it that nobody needs at this moment? Take it away.
4. `rbx screens --long`: does it survive German?
5. Could this picture be in any game? Then the things in it are signs and not yet the things of this one.

States that do not come up by themselves (a full bag, a boss at half health) go into `tests/screens.luau`:

```lua
return {
	data = { coins = 320, fish = { perch = 4 } },                             -- the save the pictures use
	show = {                                                                  -- one more picture each, as if the player had just pressed something
		full = function(UI) UI.toast("Your basket is full", "bad") end,
		dear = function(UI) UI.open("Baker") require("@game/ReplicatedStorage/Client/Screens/Baker").window.choose("loaf") end,
	},
}
```

For the last line the module keeps its window: `Baker.window = window` after `UI.choice`. Sentences of a game with more than one or two windows stand in `Shared/Content/Texts` (`references/words.md`).

## Another look

The file `ui.json` in the folder `world` holds colours, fonts, corners, motion and names of sounds; `rbx make` turns it into `Shared/Config/Style.luau`. Six looks come with the kit: `rbx styles`. For a look of your own keep `shape.skin` (toy, wood, beam, note, slant, panel) and change the colours to those of the world: paper and card from its lightest stone, ink from its darkest wood, `main` from the one thing that stands out. The meanings stay: `good` green, `bad` red, `gold` gold, `robux` violet-pink, `off` the ground a little darker; the check of the style says when one of them slips. `grow` of a font is the height of its line for letters of size 1 (`data/letters.json`). Fonts must come with Roblox.

What a window looks like stands in `Interface/Skins`, what stands where in `Interface/Windows` and `Interface/Layout`. A new skin is one file with the functions that `Interface/Skin` lists; it never moves the title, the cross or the main button. Few measures belong to a single window: `Interface/Sizes`, changed with `"sizes": { "quests": { "row": 70 } }`.

A window without a frame, for a screen that is itself a thing of the world: `UI.window{ name = "Radio", title = "Radio", bare = true, body = fn }`. It gets the whole free screen, draws its own way out (`UI.close("Radio")`) and is drawn anew when the size changes. `Interface/Drawn` helps: `Drawn.board` keeps the proportions, `Drawn.thing` shows a picture, a model or a sign, `Drawn.press` makes anything a button.

An own sign: `Icons.add("anchor", "ring 12 5 3 2 a | line 12 8 12 21 2.4 a | arc 12 12 9 2.4 100 260 a")`. The shapes are explained at the top of `Icons.luau`; `rbx screens --kit icons` shows all.

Nothing has to be uploaded. Drawn icons in colour, 64 for each style, and timber for `hearth` (`hearth/beam`, `hearth/shelf`, `hearth/name`) wait for their upload; as soon as their numbers stand in `data/pictures.json` or in `Pictures.use{ … }` they appear by themselves. Pictures of your own take the place of the signs: `Icons.use({ fish = { image = "rbxassetid://123" } })` in `Main.client.luau`, before `UI.start`, or `picture = "rbxassetid://123"` on the thing. In the shop and in the bag the thing itself should be a picture or a model. `rbx screens --pictures FOLDER` shows them before the upload.

## Traps of Roblox

- `TextSize` is the height of the line, not of the letter: 13 can be letters of 10. `UI.text` counts letters.
- `MaxTextSize` counts in pixels and ignores `UIScale`: text that fits on a phone stays tiny on a monitor. `UI.text` with width and height takes care of it.
- `ScreenInsets = None` puts words under the notch and the menu button. The layers of the kit are safe; `UI.layer("Hud")` gives one.
- A frame with `AutomaticSize` that holds a child as wide as itself collapses to nothing. Give one of the two a width.
- The price of a pass differs from player to player. Never write it into a text.
- `UI.jump`, toasts and typed words of players: text that others will see must go through the filter on the server first.

A design from Figma can become a screen: `references/figma.md`.
