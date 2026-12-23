--!strict
-- @part screens/board | who is best: a window with tabs and a wall in the world, the own place always in view | needs ui
--
--   Board.start{ boards = { { name = "coins", text = "Richest", icon = "coin" } },
--       rows = function(board) return { { name = "Mia", userId = 1, value = 91200 }, … } end, me = function(board) return { place = 41, value = 1284 } end }
-- Answers: who is best, where do I stand, and how much is missing to the next place?
--   Board.wall(part, { title = "Best catch today", icon = "fish", rows = { … } })       -- a SurfaceGui on that part; UI.set(wall, rows) renews it
--
-- The list of the server itself (Tab key) comes free with Roblox from a folder "leaderstats"; this window is for more than that.

local Players = game:GetService("Players")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local make = Core.make

local Board = {}

export type Row = { name: string, userId: number?, value: number, text: string? }
export type Plan = {
	title: string?,
	boards: { { name: string, text: string, icon: string } },
	rows: (string) -> { Row }, -- best first; may wait for the server
	me: ((string) -> { place: number?, value: number }?)?,
	press: string?,
}

local MEDAL = { "gold", "#B9C3CC", "#C98A56" }

-- The head of a player, or a plain figure as long as the picture is on its way.
function Board.face(userId: number?, size: number): Frame
	local box = make("Frame", { Name = "Avatar", Size = UDim2.fromOffset(size, size), BackgroundColor3 = "line" }, { Core.corner(if Core.style.shape.small <= 3 then 2 else 0.5) })
	local sign = Basic.icon("person", math.floor(size * 0.72), "soft", "soft")
	sign.AnchorPoint, sign.Position, sign.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.52), box
	if userId and userId > 0 then
		make("ImageLabel", { Name = "Picture", Size = UDim2.fromScale(1, 1), Image = `rbxthumb://type=AvatarHeadShot&id={userId}&w=60&h=60`, ZIndex = 2, Parent = box }, { Core.corner(if Core.style.shape.small <= 3 then 2 else 0.5) })
	end
	return box
end

local function place(number: number, size: number): Frame
	local medal = MEDAL[number]
	local box = Core.box(size, size, { Name = "Rank" })
	if medal then
		make("Frame", { Name = "Medal", Size = UDim2.fromScale(1, 1), BackgroundColor3 = medal, Parent = box }, { Core.corner(0.5), Core.stroke("ink", 2, "Inner", 0.35) })
	end
	Basic.text(tostring(number), { voice = "number", size = math.floor(size * 0.52), color = if medal then "ink" else "soft", align = "center", height = size, raw = true, props = { ZIndex = 2 } }).Parent = box
	return box
end

local function line(row: Row, number: number?, icon: string?, hint: string?): { any }
	local mine = row.userId == Players.LocalPlayer.UserId and row.userId ~= nil
	local value = Core.box(nil, nil, { Name = "Score", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -12, 0, 0), Size = UDim2.new(0, 130, 1, 0) }, {
		Core.list("across", 6, "center", "end"), Basic.text(row.text or Core.short(row.value), { voice = "number", size = "lead", raw = true }),
		if icon then Basic.icon(icon, 20) else nil,
	})
	local who = Core.box(nil, nil, { Position = UDim2.fromOffset(10, 0), Size = UDim2.new(1, -150, 1, 0) }, {
		Core.list("across", 10), if number then place(number, 30) else Core.box(30, 30, { Name = "Rank" }, { Core.list("across", 0, "center", "center"), Basic.icon("minus", 16, "soft", "soft") }), Board.face(row.userId, 32),
		Basic.text(row.name, { name = "PlayerName", size = "text", strong = true, width = if hint then 84 else 180, height = 22, color = if mine then "main" else "text", on = "card", raw = true }),
		if hint then Basic.text(hint, { name = "Hint", size = "small", color = "soft", width = 170, height = 20 }) else nil,
	})
	return { who, value }
end

function Board.start(plan: Plan)
	local chosen = plan.boards[1]
	local list: ScrollingFrame?, foot: Frame? = nil, nil
	local size = Sizes.of("board")
	local cover: (States.Cover?) -> () = function() end
	local function draw()
		local asked, came = chosen, false
		task.delay(0.3, function()
			if not came and asked == chosen then
				cover({ text = "Counting", busy = true })
			end
		end)
		task.spawn(function()
			local ok, rows = pcall(plan.rows, asked.name)
			came = true
			local shown = list
			if asked ~= chosen or not shown then
				return -- the player went on to another tab while we waited
			end
			if not ok or type(rows) ~= "table" then
				warn(`[Board] {asked.name}: {rows}`)
				cover({ icon = "alert", text = "The list did not come", note = "Your own points are safe.", button = { text = "Try again", icon = "refresh", press = draw } })
				return
			end
			cover(if #rows == 0 then { icon = asked.icon, text = "Nobody is on this list yet", note = "The first place is free." } else nil)
			Core.set(shown, rows)
			if foot then
				foot:ClearAllChildren()
				local me = plan.me and plan.me(asked.name)
				if me then
					local above = if me.place and me.place > 1 then rows[me.place - 1] elseif not me.place then rows[#rows] else nil
					local missing = if above then above.value - me.value + 1 else 0
					local card = Basic.card({ name = "You", height = 46, children = line({ name = "You", userId = Players.LocalPlayer.UserId, value = me.value } :: Row, me.place, asked.icon, if missing > 0 then `{Core.short(missing)} to {(above :: Row).name}` elseif me.place == 1 then "Nobody is ahead of you" else nil) })
					Core.stroke("main", 3, "Inner").Parent = card
					card.Parent = foot
				end
			end
		end)
	end
	Windows.window({
		name = "Board", title = plan.title or "Best players", icon = "trophy", key = plan.press, width = size.width, height = size.height, grow = true, opened = draw,
		body = function(body)
			local room = Core.box(nil, nil, { Name = "Rows", Parent = body })
			local top = 0
			if #plan.boards > 1 then
				top = Core.least() + 6
				Basic.tabs({ list = plan.boards :: any, chosen = chosen.name, width = 124, change = function(name)
					for _, board in plan.boards do
						if board.name == name then
							chosen = board
						end
					end
					draw()
				end }).Parent = body
			end
			local low = if plan.me then 54 else 0
			local new = Lists.list({
				items = {}, height = size.row, gap = 6, name = "List",
				draw = function(row: Row, number)
					return Basic.card({ name = `Row{number}`, children = line(row, number, chosen.icon) })
				end,
			})
			room.Position, room.Size = UDim2.fromOffset(0, top), UDim2.new(1, 0, 1, -top - low)
			new.Parent = room
			cover = States.cover(room)
			list = new
			if plan.me then
				foot = Core.box(nil, 48, { Name = "Footer", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = body })
			end
		end,
	})
end

export type Wall = { title: string, icon: string, rows: { Row }, face: Enum.NormalId?, dense: number? }

-- A board that hangs in the world. The part should be about 12 x 9 studs; dense is pixels per stud, 40 is enough for one that people walk past.
function Board.wall(part: BasePart, plan: Wall): SurfaceGui
	local gui: SurfaceGui = make("SurfaceGui", {
		Name = "Board", Face = plan.face or Enum.NormalId.Front, SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud, PixelsPerStud = plan.dense or 40, LightInfluence = 0.6, MaxDistance = 120,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	})
	local ground = make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = gui }, { Core.pad(14, 18), Core.stroke("ink", 6, "Inner") })
	Core.box(nil, 54, { Name = "TitleBar", Parent = ground }, { Core.list("across", 12, "center", "center"), Basic.icon(plan.icon, 40), Basic.text(plan.title, { voice = "title", size = "big" }) })
	local list = Core.box(nil, nil, { Name = "List", Position = UDim2.fromOffset(0, 62), Size = UDim2.new(1, 0, 1, -62), Parent = ground }, { Core.list("down", 6, "start") })
	local function fill(rows: { Row })
		for _, old in list:GetChildren() do
			if old:IsA("GuiObject") then
				old:Destroy()
			end
		end
		for i = 1, math.min(8, #rows) do
			local card = Basic.card({ name = `Row{i}`, height = 44, order = i, children = line(rows[i], i, plan.icon) })
			card.Parent = list
		end
		Core.unscaled(gui)
	end
	fill(plan.rows)
	gui.Adornee = part
	gui.Parent = part
	return Core.settable(gui, fill)
end

return Board
