# Screens: windows, buttons, HUD, signs

Everything flat in a game is made with `Kit/Client/UI`. The parts take colours, fonts, corners and motion from the style of the game, keep every button as large as a finger, stay clear of the thumbs and of Roblox's own buttons, and work with mouse, finger and controller. `rbx screens` shows and measures all of it without Studio.

## A new window in thirty-five lines

This is the whole file. Copy it, change the name and the inside, and add `"Screens/Baker"` to `ORDER` in `Client/Main.client.luau`.

```lua
-- src/ReplicatedStorage/Client/Screens/Baker.luau
--!strict
-- The window of the baker: three kinds of bread, one tap buys.
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local States = require("@game/ReplicatedStorage/Kit/Client/Interface/States")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")

local BREADS = {
	{ id = "bun", name = "Poppy bun", about = "Runs you 10 s faster", price = 15, icon = "apple" },
	{ id = "pretzel", name = "Storm pretzel", about = "The wind leaves you alone", price = 40, icon = "luck" },
	{ id = "loaf", name = "Harbour loaf", about = "Enough for your whole crew", price = 120, icon = "people" },
}
local Baker = {}

function Baker.start()
	UI.window({ name = "Baker", title = "Warm bread", icon = "shop", width = 520, height = 300, body = function(body)
		UI.list({ items = BREADS, height = 64, draw = function(bread)
			local buy = UI.button({ text = UI.short(bread.price), icon = "coin", kind = "good", width = 116, press = function()
				States.wish("bread", function() return Messages.buy:askAsync(bread.id) end)
			end })
			buy.AnchorPoint, buy.Position = Vector2.new(1, 0.5), UDim2.new(1, -10, 0.5, 0)
			return UI.card({ name = bread.id, children = {
				UI.box(nil, nil, { Size = UDim2.new(1, -140, 1, 0) }, { UI.row("across", 12), UI.pad(0, 0, 0, 14), UI.icon(bread.icon, 34), UI.box(260, 44, {}, {
					UI.row("down", 2, "start", "center"), UI.text(bread.name, { size = "lead", strong = true }), UI.text(bread.about, { size = "small", color = "soft" }),
				}) }), buy,
			} })
		end }).Parent = body
	end, opened = function() UI.toast(`You have {UI.short(MyData.get("coins") or 0)} coins`, "gain") end })
end

return Baker
```

A window opens when the player asks: a button of the HUD with the same name, `UI.open("Baker")` in the function of a prompt, or `key = "B"`. Then run `rbx screens Baker` and look at the picture.

## What is always on the screen

```lua
UI.hud{
	money = { { key = "coins", icon = "coin", add = function() UI.open("Shop") end } },       -- follows MyData.get("coins") by itself
	buttons = { { name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag" } },   -- at most four; opens the window of that name
	bars = { { name = "Health", icon = "heart", color = "bad", value = 1 } },                   -- UI.meter("Health", 0.4)
	goal = { text = "Catch three fish", icon = "fish", now = 1, of = 3 },                       -- UI.goal{ … } changes it, UI.goal(nil) takes it away
}
UI.dot("Bag", 3)            -- three new things in the bag; only one dot is shown at a time
```

Money, a goal and two to four buttons are enough. What is needed once an hour stands behind one of them.

## Parts

Every part takes one table and gives back the object. What can change later is changed with `UI.set(part, value)`.

| Part | For | Example |
|---|---|---|
| `UI.button` | anything that is pressed; kinds `main good bad gold plain second` | `UI.button{ text = "Buy", icon = "coin", kind = "good", press = fn }`, later `UI.set(b, { text = "Sold", enabled = false, why = "You own it" })` |
| `UI.iconButton`, `UI.badge` | square buttons, a dot or number on them | `UI.iconButton{ icon = "gear", text = "Settings", press = fn }` |
| `UI.hold` | what cannot be taken back | `UI.hold{ text = "Delete", done = fn }` |
| `UI.text` | words; sizes `tiny small text lead head title big huge` | `UI.text("Old Pike", { size = "head", color = "bad", on = "card" })`; with `width` and `height` it shrinks to fit |
| `UI.icon` | over 100 drawn signs | `UI.icon("fish", 30)` |
| `UI.card`, `UI.box`, `UI.row`, `UI.pad` | plates and order | `UI.box(nil, 44, {}, { UI.row("across", 8), a, b })`; nil means as wide as the parent |
| `UI.list`, `UI.grid`, `UI.scroll` | many things; only what is seen exists, 500 are no problem | `UI.grid{ items = fish, cell = Vector2.new(90, 100), draw = fn, empty = "No fish yet" }` |
| `UI.tabs`, `UI.search` | choosing and finding | `UI.tabs{ list = { { name = "rods", text = "Rods" } }, change = fn }` |
| `UI.switch`, `UI.slider` | settings | `UI.slider{ value = 0.6, change = fn }` |
| `UI.bar`, `UI.ring`, `UI.counter`, `UI.timer` | numbers that move | `UI.timer{ ends = serverTime, done = fn }` |
| `UI.hotbar` | up to nine things to hold | `bar.Position = UDim2.new(0, UI.dock(), 1, -8)` puts it between the thumbs |
| `UI.toast`, `UI.banner`, `UI.countdown`, `UI.jump` | short messages | `UI.toast("Basket full", "bad")`, `UI.banner{ title = "Storm!" }`, `UI.jump("+25", part)` |
| `UI.ask`, `UI.askAsync` | one question, the yes is a verb | `UI.ask{ title = "Sell all?", text = "12 fish, 340 coins", yes = "Sell 12", no = "Keep them", done = fn }` |
| `UI.make` | everything else | `UI.make("Frame", { BackgroundColor3 = "card", Size = … }, { child, child })` |

Colours are names of the style: `main second good bad gold paper card line text soft light dark ink`, with a step in percent when needed: `"main-20"`. Sizes are units of a phone lying on its side, about 700 x 340 below the top bar; monitors and televisions scale them up.

## Ready windows

Each is a module in `Kit/Client/Screens`; the first lines of its file hold an example. You fill in tables and functions, the server decides. Each answers questions of a player. A window that answers none is left out.

| Window | The question |
|---|---|
| `Shop` | What can I buy next, and what does it do for me? |
| `Bag` | What do I have, what is it worth, is there still room? |
| `Quests` | What is worth doing now, how far am I, what do I get? |
| `Daily` | What do I get today, what waits tomorrow? |
| `Codes` | Does my code still work, and what did it give me? |
| `Board` (also as a sign in the world) | Who is best, where do I stand, how much is missing? |
| `Trade` | What do I give, what do I get, did the other one change something? |
| `Offers` (passes and products, with chances) | What do I get for my money, for how long, what does it cost? |
| `Vote`, `Podium`, `Spectate` | What do we play next? How did I do, and when does it go on? How is it going without me? |
| `Talk` (a character speaks) | Who speaks to me, what does he want, what can I say? |
| `Settings` | How do I make it quieter, calmer or clearer for me? |
| `World` (names over heads, bars of bosses, prices) | Who is this, how strong is it still, what does that cost? |

`Guide` leads a new player, `Loading` shows what is still on its way, `ChatColours` gives the chat the colours of the game.

## The other days of a window

A window is finished when all of these are answered. The ready ones are; `rbx screens --kit --states` shows them.

| Day | What the player sees |
|---|---|
| The save is on its way | "One moment", after 20 seconds an honest sentence. Never "empty", never 0 coins |
| Nothing there | what is missing and the way to it: `empty = { icon, text, note, button = { text, press } }` |
| Too expensive, locked, owned | the button is off and says why: "340 more to go", "Comes with Level 5" |
| Pressed | "One moment"; a second press does nothing |
| Refused | the reason in words, from the server: `return false, "Your basket is full"` |
| No answer | after 8 seconds: "Look at what you have before you try again." Never "nothing was taken" when nobody knows |
| Full | the number turns red, and one sentence says what to do |
| One thing, fifty things | one stands in the middle; of fifty only what is seen exists |
| Long words | a second line, then smaller letters, then dots and the whole sentence on holding the card |

In own windows `Interface/States` does it:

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
- `Offers` never opens itself, takes prices from Roblox, shows chances before the purchase and hides luck where the law forbids it.
- Buttons are at least 44 points high under a finger. A button that is off says why.
- Whoever has less motion switched on in his system sees no springs.

## Look at it

`rbx screens` draws the HUD and every window of the game on a small phone, a tablet and a monitor and names what is wrong. Open the sheets. Numbers find what is cut off or cannot be read; these questions need eyes:

1. Does the eye know in one second what is most important? One thing is largest, one button is coloured.
2. Would these words fit a sign in this world? See `references/words.md`.
3. Is there air around the words, and are the same distances the same everywhere?
4. Is anything on it that nobody needs at this moment? Take it away.
5. `rbx screens --long`: does it survive German?
6. Is the way in and out clear, and does every no say what to do next?

States that do not come up by themselves (a full bag, a boss at half health) go into `tests/screens.luau`:

```lua
return {
	data = { coins = 320, fish = { perch = 4 } },                             -- the save the pictures use
	show = { full = function(UI) UI.toast("Your basket is full", "bad") end }, -- one more picture each
}
```

## Another look

The file `ui.json` in the folder `world` holds colours, fonts, corners, motion and names of sounds; `rbx make` turns it into `Shared/Config/Style.luau`. Six looks come with the kit: `rbx styles`. For a look of your own keep `shape.skin` (toy, wood, banner, note, slant, panel) and change the colours to those of the world: paper and card from its lightest stone, ink from its darkest wood, main from the one thing that stands out. `rbx screens` says when words can no longer be read on them. Fonts must come with Roblox; the check knows all families.

Measures of the ready windows stand in one file, `Interface/Sizes`. A style changes single numbers in its `ui.json`: `"sizes": { "shop": { "picture": 96, "cell": 156 } }`.

A window without a frame, for a screen that is itself a thing of the world: `UI.window{ name = "Radio", title = "Radio", bare = true, body = fn }`. It gets the whole free screen, draws its own way out (`UI.close("Radio")`) and is drawn anew when the size changes. `Interface/Drawn` helps: `Drawn.board` keeps the proportions, `Drawn.thing` shows a picture, a model or a sign, `Drawn.press` makes anything a button.

An own sign: `Icons.add("anchor", "ring 12 5 3 2 a | line 12 8 12 21 2.4 a | arc 12 12 9 2.4 100 260 a")`. The shapes are explained at the top of `Icons.luau`; `rbx screens --kit icons` shows all.

Drawn icons in colour, 64 for each style, are ours and wait for their upload. As soon as their number stands in `data/pictures.json` they appear by themselves; `check`, `cross`, `plus`, `up` and `next` stay plain signs, because a coloured picture vanishes on a coloured button.

Pictures of your own, once they are uploaded, take the place of the drawn signs everywhere: `Icons.use({ fish = { image = "rbxassetid://123" } })` in `Main.client.luau`, before `UI.start`. In the shop and in the bag the thing itself should be a picture: the most played games show a rendered fish, not a sign for fish. Buttons of the HUD, arrows and settings stay drawn.

## Traps of Roblox

- `MaxTextSize` counts in pixels and ignores `UIScale`: text that fits on a phone stays tiny on a monitor. `UI.text` with width and height takes care of it.
- `ScreenInsets = None` puts words under the notch and the menu button. The layers of the kit are safe; `UI.layer("Hud")` gives one.
- A frame with `AutomaticSize` that holds a child as wide as itself collapses to nothing. Give one of the two a width.
- The price of a pass differs from player to player. Never write it into a text.
- `UI.jump`, toasts and typed words of players: text that others will see must go through the filter on the server first.

A design from Figma can become a screen: `references/figma.md`.
