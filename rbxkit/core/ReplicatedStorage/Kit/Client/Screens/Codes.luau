--!strict
-- @part screens/codes | a field for gift codes and the answer of the server | needs ui, drawn
--
--   Codes.start{ where = "New codes stand on our group page.", send = function(code) Messages.redeem:send(code) end }
--   Messages.redeemed:listen(function(ok, words) Codes.answer(ok, words) end)
--
-- Answers: does my code still work, and what did it give me?
-- The code goes to the server as it was typed, without spaces, in capitals. Only the server knows which codes exist.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Drawn = require("../Interface/Drawn")
local Sizes = require("../Interface/Sizes")
local Skins = require("../Interface/Skin")
local Windows = require("../Interface/Windows")

local Codes = {}

export type Plan = { title: string?, where: string?, send: (string) -> (), door: string? }

local reply: ((boolean, string) -> ())? = nil

function Codes.start(plan: Plan)
	local width = Sizes.of("codes").width
	Windows.window({
		name = plan.door or "Codes", title = plan.title or "Codes", icon = "ticket", width = width, height = Core.HEAD + 12 + 100 + Core.GAP + 57 + Core.IN,
		body = function(body)
			local side = 92
			local typed, waiting = "", false
			local seat = Core.box(side, side, { Name = "Picture", Position = UDim2.fromOffset(2, 2), BackgroundColor3 = "portrait", BackgroundTransparency = 0, Parent = body })
			Skins.now().face(seat)
			Drawn.thing(seat, { icon = "ticket" }, 0, 0, side, { share = 0.66 })
			local x = side + 16
			local field = Basic.search({ hint = "Type a code", icon = "pencil", limit = 20, change = function(now)
				typed = now:gsub("%s", ""):upper()
			end })
			field.Position, field.Size, field.Parent = UDim2.fromOffset(x, 0), UDim2.new(1, -x, 0, Core.least()), body
			-- what the server says stands below the field, with a sign before it; the colour lies on the sign
			local answer = Core.box(nil, 46, { Name = "Answer", Position = UDim2.fromOffset(x, Core.least() + 8), Size = UDim2.new(1, -x, 0, 46), Parent = body }, { Core.list("across", 8, "start") })
			local function tell(words: string, icon: string?, color: string?)
				answer:ClearAllChildren()
				Core.list("across", 8, "start").Parent = answer
				if icon then
					local sign = Basic.icon(icon, 20, Core.legible(color or "soft", "paper", 3), "paper")
					sign.Parent = answer
				end
				local line = Basic.text(words, { name = "Message", size = "text", wrap = true, lines = 2 })
				line.Size, line.Parent = UDim2.new(1, if icon then -28 else 0, 0, 0), answer
			end
			tell(plan.where or "Every code works once.")
			local button
			local function rest(is: boolean)
				waiting = is
				Core.set(button, { text = if is then "One moment" else "Use it", enabled = not is, why = "It is on its way" })
			end
			local function send()
				if typed == "" then
					tell("Type the letters of your code first.", "alert", "bad")
				end
				if typed == "" or waiting then
					Basic.shake(field)
					Core.sound("deny")
					return
				end
				rest(true)
				plan.send(typed)
				task.delay(6, function()
					if waiting and reply then
						reply(false, "No answer. Try again in a moment.")
					end
				end)
			end
			button = Basic.button({ text = "Use it", name = "Use it", kind = "good", width = 206, height = 57, press = send, sound = "" })
			button.AnchorPoint, button.Position, button.Parent = Vector2.new(1, 1), UDim2.fromScale(1, 1), body
			local box = field:FindFirstChild("Input") :: TextBox
			box.FocusLost:Connect(function(enter)
				if enter then
					send()
				end
			end)
			reply = function(ok: boolean, words: string)
				rest(false)
				tell(words, if ok then "check" else "alert", if ok then "good" else "bad")
				Core.sound(if ok then "reward" else "deny")
				if ok then
					box.Text = ""
					Core.pop(answer, 0.1)
				else
					Basic.shake(field)
				end
			end
		end,
	})
end

function Codes.answer(ok: boolean, words: string)
	if reply then
		reply(ok, words)
	end
end

return Codes
