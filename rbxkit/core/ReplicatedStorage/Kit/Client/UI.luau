--!strict
-- @part ui | everything flat on the screen: windows, buttons, counters, messages, HUD | needs spr, icons, pictures
--
-- Once, at the start of the client:
--   local UI = require("@game/ReplicatedStorage/Kit/Client/UI")
--   UI.start(require("@game/ReplicatedStorage/Shared/Config/Style"))      -- rbx make writes this table from styles/<id>/ui.json
--   UI.hud{ money = { { key = "coins", icon = "coin" } }, buttons = { { name = "Shop", icon = "shop" } } }
-- An own window:
--   UI.window{ name = "Hello", title = "Hello", body = function(body)
--       UI.button{ text = "Wave", kind = "good", press = function() UI.toast("You waved") end }.Parent = body
--   end }
--   UI.open("Hello")
--
-- This file is the list of all names; what each does stands in Interface/ and Screens/. Ready windows (Shop, Bag, Settings,
-- Quests, Daily, Codes …) are modules in Kit/Client/Screens and are started one by one. references/screens.md explains it.

local Basic = require("./Interface/Basic")
local Core = require("./Interface/Core")
local Hud = require("./Screens/Hud")
local Lists = require("./Interface/Lists")
local Pictures = require("./Pictures")
local Windows = require("./Interface/Windows")

local UI = {
	-- objects, colours, units
	make = Core.make,
	color = Core.color, -- "main", "ink-10", "#FFC21A"
	rarity = Core.rarity, -- "common" to "legend"
	on = Core.on, -- readable colour of words on a ground
	corner = Core.corner,
	stroke = Core.stroke,
	outline = Core.outline,
	shadow = Core.shadow,
	fade = Core.fade,
	pad = Core.pad,
	row = Core.list, -- UI.row("across", 8) or UI.row("down", 8) inside a frame
	box = Core.box,
	layer = Core.layer,
	device = function(): Core.Device
		return Core.device
	end,
	least = Core.least, -- the least height of a button on this device, in units
	dock = Core.dock, -- middle and width of the place at the lower edge that no thumb covers
	legible = Core.legible, -- a colour that can be read on a ground
	onDevice = Core.onDevice,
	short = Core.short, -- 12500 -> "12.5K"
	clock = Core.clock, -- 65 -> "1:05"
	-- motion and later changes
	move = Core.move,
	pop = Core.pop,
	shake = Basic.shake,
	set = Core.set,
	follow = Core.follow, -- UI.follow("coins", function(new, old) … end)
	-- parts
	text = Basic.text,
	icon = Basic.icon,
	button = Basic.button,
	iconButton = Basic.iconButton,
	badge = Basic.badge,
	tip = Basic.tip,
	card = Basic.card,
	bar = Basic.bar,
	counter = Basic.counter,
	timer = Basic.timer,
	ring = Basic.ring,
	jump = Basic.jump,
	switch = Basic.switch,
	slider = Basic.slider,
	search = Basic.search,
	hold = Basic.hold,
	tabs = Basic.tabs,
	hotbar = Basic.hotbar,
	list = Lists.list,
	grid = Lists.grid,
	scroll = Lists.scroll,
	-- windows and messages
	window = Windows.window,
	open = Windows.open,
	close = Windows.close,
	back = Windows.back,
	current = Windows.current,
	windows = Windows.names,
	ask = Windows.ask,
	askAsync = Windows.askAsync,
	toast = Windows.toast,
	banner = Windows.banner,
	countdown = Windows.countdown,
	-- always on the screen
	hud = Hud.show,
	goal = Hud.goal,
	dot = Hud.dot,
	money = Hud.money,
	meter = Hud.meter,
}

function UI.start(style: Core.Style)
	Core.start(style)
	Pictures.icons(style.id)
	Windows.start()
	Hud.start()
end

return UI
