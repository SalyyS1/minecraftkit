--!strict
-- @part screens/talk | the words of a character at the lower edge: his face, one page at a time, up to four answers | needs ui, layout
--
--   Talk.say{ name = "Marta", who = marta, mood = "happy", words = "The perch are back! Will you bring me three?", answers = {
--       { text = "I will", press = function() Messages.takeQuest:send("perch") end },
--       { text = "Not today" },
--   } }
--   Talk.stop()        Talk.skip()       -- shows the whole page at once, as a tap does
-- who: the model of the character or the name of a creature. Then his face is in the window, in one of six moods (Portrait.moods).
-- words: one text or a list of pages. What is longer than three lines is cut at the end of a sentence; the answers come with the last page.
--
-- Answers: who speaks to me, what does he want, and what can I say?
-- One answer is the main one (the first, or the one with kind = "good"); the last one leaves and carries the cross. 35 letters a second; a tap
-- shows the whole page. While somebody speaks the HUD makes room and the touch buttons rest. Walking away (12 studs from `from`) ends it.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Sizes = require("../Interface/Sizes")
local Skins = require("../Interface/Skin")

local make = Core.make

local Talk = {}

export type Answer = { text: string, icon: string?, kind: string?, press: (() -> ())? }
export type Line = {
	name: string,
	words: any, -- a text, or a list of pages
	who: any?, -- the character: his model, or the name of a creature of the kit
	mood: string?, -- calm, happy, sad, angry, surprised, shy
	icon: string?, -- a sign for the character, when there is no face and no picture
	image: string?,
	answers: { Answer }?,
	from: Vector3?, -- where the character stands
	next: (() -> ())?, -- after the last tap
	color: any?,
}

local current: Frame? = nil
local finish: () -> () = function() end

function Talk.stop()
	if current then
		current:Destroy()
		current = nil
		Core.busy("talk", false)
		Core.layer("Hud").Enabled = true
		Core.layer("Bar").Enabled = true
	end
end

function Talk.skip()
	finish()
end

-- Pages of at most `most` lines, cut where a sentence ends; a single sentence that is longer stays whole and gets one line more.
local function pagesOf(words: any, width: number, most: number): { string }
	if type(words) == "table" then
		return words
	end
	local pages, page = {}, ""
	for sentence in string.gmatch(`{words} `, "(.-[%.!%?…]+)%s+") do
		local longer = if page == "" then sentence else `{page} {sentence}`
		if page ~= "" and Layout.linesOf(longer, width, "lead", 9, 0.52) > most then
			table.insert(pages, page)
			page = sentence
		else
			page = longer
		end
	end
	local used = #table.concat(pages, " ") + #page + (if #pages > 0 and page ~= "" then 1 else 0)
	local rest = string.gsub(string.sub(words, used + 1), "^%s+", "")
	if rest ~= "" then -- the end without a full stop
		page = if page == "" then rest else `{page} {rest}`
	end
	table.insert(pages, page)
	return pages
end
Talk.pages = pagesOf

function Talk.say(line: Line)
	Talk.stop()
	local size = Sizes.of("talk")
	local layer = Core.layer("Windows")
	local answers = line.answers or {}
	local from = line.from or (if typeof(line.who) == "Instance" then (line.who :: Model):GetPivot().Position else nil)
	local room = Core.device.room
	local width, high = math.min(817, room.X - 30), math.min(size.height, room.Y - 40)
	local tight = width < 700
	local face = if tight then 124 else size.face
	local many = math.min(4, #answers)
	local answer = if many > 0 then math.min(size.answers, math.floor(width * 0.36)) else 0
	local left = Core.IN + face + 18

	local frame: Frame = make("Frame", { Name = "Dialogue", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, if Core.device.small then -9 else -22), Size = UDim2.fromOffset(width, high), ZIndex = 4, SelectionGroup = true, Parent = layer })
	current = frame
	Core.busy("talk", true)
	Core.layer("Hud").Enabled = false
	Core.layer("Bar").Enabled = false
	Skins.now().panel(frame)
	local page = make("TextButton", { Name = "Continue", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 2, Selectable = false, Parent = frame })

	-- the face stands a little above the panel: he is the subject, and nothing else breaks its edge
	local seat = Core.box(face, high, { Name = "Portrait", Position = UDim2.fromOffset(Core.IN, -Core.IN), ZIndex = 5, BackgroundColor3 = line.color or "portrait", BackgroundTransparency = 0, ClipsDescendants = false, Parent = frame })
	Skins.now().face(seat)
	if line.image then
		make("ImageLabel", { Name = "Picture", Size = UDim2.fromScale(1, 1), Image = line.image, ScaleType = Enum.ScaleType.Crop, Parent = seat }, { Core.corner(Core.style.shape.small) })
	else
		local shown = Layout.picture(seat, { id = "who", name = "", who = line.who, icon = line.icon or "person", mood = line.mood }, 0, math.floor((high - 30 - face) / 2), face)
		if line.who == nil then
			shown.ZIndex = 1
		end
	end
	local plate = make("Frame", { Name = "NamePlate", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -9), Size = UDim2.new(1, -18, 0, 30), ZIndex = 6, Parent = seat })
	local on = Skins.now().name(plate)
	local who = Basic.text(line.name, { name = "Speaker", size = "text", strong = true, color = on.text, outline = on.outline, align = "center" })
	who.AutomaticSize, who.TextTruncate, who.Position, who.Size, who.ZIndex, who.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(6, 0), UDim2.new(1, -12, 1, 0), 3, plate

	local wide = width - left - Core.IN - (if answer > 0 then answer + 16 else 0)
	local pages = pagesOf(line.words, if many > 0 then wide else wide - 40, 4)
	local words = Basic.text("", { name = "Message", size = "lead", wrap = true, props = { TextYAlignment = Enum.TextYAlignment.Center } })
	words.AutomaticSize, words.LineHeight, words.Position, words.Size, words.ZIndex = Enum.AutomaticSize.None, 1.08, UDim2.fromOffset(left, Core.IN), UDim2.new(0, wide, 1, -2 * Core.IN), 3
	words.Parent = frame

	-- the answers, all as high as each other, over the whole height of the panel
	local column = Core.box(answer, nil, { Name = "Buttons", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -Core.IN, 0, Core.IN), Size = UDim2.new(0, answer, 1, -2 * Core.IN), Visible = false, ZIndex = 5, Parent = frame }, { Core.list("down", Core.GAP, "center", "center") })
	local main = 1
	for i = 1, many do
		main = if answers[i].kind == "good" or answers[i].kind == "main" then i else main
	end
	local each = math.max(Core.least(), math.min(62, math.floor((high - 2 * Core.IN - Core.GAP * (many - 1)) / math.max(1, many))))
	for i = 1, many do
		local one = answers[i]
		local leaves = i == many and many > 1 and i ~= main
		local button = Basic.button({ text = one.text, icon = one.icon, kind = if i == main then "good" else "plain", width = answer, height = each, size = "text", order = i, name = one.text, press = function()
			if current == frame then
				Talk.stop()
			end
			local press = one.press :: (() -> ())?
			if press then
				press()
			end
		end })
		if leaves then
			local cross = Basic.icon("cross", 14, "text", "text")
			cross.AnchorPoint, cross.Position, cross.ZIndex, cross.Parent = Vector2.new(1, 0.5), UDim2.new(1, -20, 0.5, -1), 6, button
		end
		button.Parent = column
	end

	-- "Go on" while there are more pages, and at the end of a talk without answers
	local on_ = Basic.button({ text = "Go on", kind = "good", name = "GoOn", width = 160, height = Layout.MAIN })
	on_.AnchorPoint, on_.Position, on_.ZIndex, on_.Visible, on_.Parent = Vector2.new(1, 1), UDim2.new(1, -Core.IN, 1, -Core.IN), 5, false, frame

	local at, done, typing = 1, false, 0
	local function lastPage(): boolean
		return at >= #pages
	end
	finish = function()
		if not frame.Parent then
			return
		end
		done = true
		words.MaxVisibleGraphemes = -1
		column.Visible = lastPage() and many > 0
		on_.Visible = not lastPage() or many == 0
		if Core.device.input == "gamepad" then
			GuiService:Select(if column.Visible then column else frame)
		end
	end
	local function show()
		done = false
		column.Visible, on_.Visible = false, false
		-- without answers the words may use the room above "Go on"
		words.Size = UDim2.new(0, if lastPage() then wide else width - left - Core.IN, 1, -2 * Core.IN - (if lastPage() and many > 0 then 0 else Layout.MAIN + 4))
		words.Text = pages[at]
		typing += 1
		local mine = typing
		if Core.device.calm then
			finish()
			return
		end
		words.MaxVisibleGraphemes = 0
		task.spawn(function()
			for i = 1, utf8.len(pages[at]) or #pages[at] do
				if done or mine ~= typing or not frame.Parent then
					return
				end
				words.MaxVisibleGraphemes = i
				task.wait(1 / 35)
			end
			if mine == typing and not done then
				finish()
			end
		end)
	end
	local function go()
		if not done then
			finish()
		elseif not lastPage() then
			at += 1
			show()
		elseif many == 0 then
			Talk.stop()
			if line.next then
				line.next()
			end
		end
	end
	page.Activated:Connect(go)
	on_.Activated:Connect(go)
	Core.pop(frame, -0.04)
	show()
	task.spawn(function()
		while frame.Parent and from do
			local character = Players.LocalPlayer.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root and (root.Position - from).Magnitude > 12 then
				if current == frame then
					Talk.stop()
				end
				break
			end
			task.wait(0.25)
		end
	end)
end

return Talk
