--!strict
-- @part screens/board | who is best: a window with tabs and a wall in the world, the own place always in view | needs ui, layout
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
local Layout = require("../Interface/Layout")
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

local function line(row: Row, number: number?, icon: string?, most: number, own: boolean?, hint: string?): GuiObject
	local me = Players.LocalPlayer.UserId
	return Layout.rank({ name = row.name, value = row.value, text = row.text, userId = row.userId, place = number, mine = own or (row.userId ~= nil and row.userId == me), hint = hint }, most, { high = 44, icon = icon, face = Board.face })
end

function Board.start(plan: Plan)
	local chosen, best = plan.boards[1], 1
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
			best = if rows[1] then rows[1].value else 1
			cover(if #rows == 0 then { icon = asked.icon, text = "Nobody is on this list yet", note = "The first place is free." } else nil)
			Core.set(shown, rows)
			if foot then
				foot:ClearAllChildren()
				local me = plan.me and plan.me(asked.name)
				if me then
					local above = if me.place and me.place > 1 then rows[me.place - 1] elseif not me.place then rows[#rows] else nil
					local missing = if above then above.value - me.value + 1 else 0
					local hint = if missing > 0 then `{Core.short(missing)} more to pass {(above :: Row).name}` elseif me.place == 1 then "Nobody is ahead of you" elseif #rows == 0 then "One more and you are first" else nil
					line({ name = "You", userId = Players.LocalPlayer.UserId, value = me.value } :: Row, me.place, asked.icon, best, true, hint).Parent = foot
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
				top = Core.least() + 4
				Basic.tabs({ list = plan.boards :: any, chosen = chosen.name, width = 132, change = function(name)
					for _, board in plan.boards do
						if board.name == name then
							chosen = board
						end
					end
					draw()
				end }).Parent = body
			end
			local low = if plan.me then 50 else 0
			local new = Lists.list({
				items = {}, height = size.row, gap = 0, name = "List", plan = function(count, _, height)
					return { columns = 1, height = Layout.rows(count, size.row - 4, height, 0, nil, 0) }
				end,
				draw = function(row: Row, number)
					local one = line(row, number, chosen.icon, best)
					if number > 1 then
						Layout.hair(one, 0)
					end
					return one
				end,
			})
			room.Position, room.Size = UDim2.fromOffset(0, top), UDim2.new(1, 0, 1, -top - low)
			new.Parent = room
			cover = States.cover(room)
			list = new
			if plan.me then
				foot = Core.box(nil, 44, { Name = "Footer", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = body })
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
	local ground = make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = gui }, { Core.pad(14, 18), Core.stroke("wood", 8, "Inner") })
	Core.box(nil, 54, { Name = "TitleBar", Parent = ground }, { Core.list("across", 12, "center", "center"), Basic.icon(plan.icon, 40), Basic.text(plan.title, { voice = "title", size = "big" }) })
	local list = Core.box(nil, nil, { Name = "List", Position = UDim2.fromOffset(0, 62), Size = UDim2.new(1, 0, 1, -62), Parent = ground }, { Core.list("down", 0, "start") })
	local function fill(rows: { Row })
		for _, old in list:GetChildren() do
			if old:IsA("GuiObject") then
				old:Destroy()
			end
		end
		for i = 1, math.min(8, #rows) do
			local card = line(rows[i], i, plan.icon, rows[1].value)
			card.LayoutOrder, card.Parent = i, list
		end
		Core.unscaled(gui)
	end
	fill(plan.rows)
	gui.Adornee = part
	gui.Parent = part
	return Core.settable(gui, fill)
end

return Board
