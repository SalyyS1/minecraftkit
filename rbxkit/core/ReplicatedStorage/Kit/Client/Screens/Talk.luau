--!strict
-- @part screens/talk | the words of a character at the lower edge, letter by letter, with up to four answers | needs ui
--
--   Talk.say{ name = "Marta", who = marta, mood = "happy", words = "The perch are back! Will you bring me three?", answers = {
--       { text = "I will", press = function() Messages.takeQuest:send("perch") end },
--       { text = "Not today" },
--   } }
--   Talk.stop()
-- who: the model of the character or the name of a creature. Then his face is in the window, in one of six moods (Portrait.moods).
--
-- Answers: who speaks to me, what does he want, and what can I say?
-- 35 letters a second; a tap shows the whole line at once. Without answers the next tap ends the talk. Walking away
-- (12 studs from `from`) ends it too. Two short sentences are enough: people play, they do not read.

local Players = game:GetService("Players")
local GuiService = game:GetService("GuiService")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Portrait = require("../Portrait")
local Skins = require("../Interface/Skin")

local make = Core.make

local Talk = {}

export type Answer = { text: string, icon: string?, kind: string?, press: (() -> ())? }
export type Line = {
	name: string,
	words: string,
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

function Talk.stop()
	if current then
		current:Destroy()
		current = nil
	end
end

function Talk.say(line: Line)
	Talk.stop()
	local layer = Core.layer("Notes")
	local answers = line.answers or {}
	local from = line.from or (if typeof(line.who) == "Instance" then (line.who :: Model):GetPivot().Position else nil)
	local middle, room = Core.dock() -- the thumbs stay free: whoever walks on ends the talk
	local width = math.min(600, room)
	local small = width < 420
	local face, left = if small then 58 else 76, if small then 80 else 102
	local frame: Frame = make("Frame", { Name = "Dialogue", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0, middle, 1, -14), Size = UDim2.fromOffset(width, 104 + (if #answers > 0 then Core.least() + 9 else 0)), Parent = layer })
	current = frame
	local box = make("TextButton", { Name = "Continue", Size = UDim2.new(1, 0, 0, 104), Parent = frame })
	Skins.now().card(box, nil)
	local picture = make("Frame", { Name = "Portrait", Position = UDim2.fromOffset(12, 14), Size = UDim2.fromOffset(face, face), BackgroundColor3 = line.color or "main", Parent = box }, { Core.corner(Core.style.shape.small) })
	local portrait = if line.who then Portrait.make(line.who, { mood = line.mood, size = face, ground = Core.color(line.color or "main"), round = UDim.new(0, Core.style.shape.small) }) else nil
	if portrait then
		portrait.Parent = picture
	elseif line.image then
		make("ImageLabel", { Size = UDim2.fromScale(1, 1), Image = line.image, Parent = picture }, { Core.corner(Core.style.shape.small) })
	else
		local on = Core.on(line.color or "main")
		local sign = Basic.iconOn(line.icon or "person", math.floor(face * 0.63), on, Core.color(line.color or "main"))
		sign.AnchorPoint, sign.Position, sign.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), picture
	end
	Basic.text(line.name, { name = "Speaker", voice = "title", size = "head", props = { Position = UDim2.fromOffset(left, 8) } }).Parent = box
	local words = Basic.text(line.words, { name = "Message", size = "lead", height = 58, props = { Position = UDim2.fromOffset(left, 38), Size = UDim2.new(1, -left - 16, 0, 58), TextYAlignment = Enum.TextYAlignment.Top } })
	words.TextWrapped = true
	words.Parent = box
	local more = Basic.icon("down", 18, "soft", "soft")
	more.AnchorPoint, more.Position, more.Visible, more.Parent = Vector2.new(1, 1), UDim2.new(1, -10, 1, -8), false, box

	local row = Core.box(nil, math.max(46, Core.least()), { Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Visible = false, Parent = frame }, { Core.list("across", 8, "center", "end") })
	for i = 1, math.min(4, #answers) do
		local answer = answers[i]
		Basic.button({ text = answer.text, icon = answer.icon, kind = answer.kind or (if i == 1 then "main" else "plain"), width = math.min(170, (width - 24) / math.min(4, #answers)), order = i, press = function()
			if current == frame then
				Talk.stop()
			end
			local press = answer.press :: (() -> ())?
			if press then
				press()
			end
		end }).Parent = row
	end

	local done = false
	local function finish()
		done = true
		words.MaxVisibleGraphemes = -1
		row.Visible = #answers > 0
		more.Visible = #answers == 0
		if #answers > 0 and Core.device.input == "gamepad" then
			GuiService:Select(row)
		end
	end
	box.Activated:Connect(function()
		if not done then
			finish()
		elseif #answers == 0 then
			Talk.stop()
			if line.next then
				line.next()
			end
		end
	end)
	Core.pop(frame, -0.06)
	task.spawn(function()
		local count = utf8.len(line.words) or #line.words
		if not Core.device.calm then
			for i = 1, count do
				if done or not frame.Parent then
					break
				end
				words.MaxVisibleGraphemes = i
				task.wait(1 / 35)
			end
		end
		if frame.Parent and not done then
			finish()
		end
		while frame.Parent and from do
			local character = Players.LocalPlayer.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root and (root.Position - from).Magnitude > 12 then
				Talk.stop()
				break
			end
			task.wait(0.25)
		end
	end)
end

return Talk
