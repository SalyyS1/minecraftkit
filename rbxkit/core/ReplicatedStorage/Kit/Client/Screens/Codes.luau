--!strict
-- @part screens/codes | a field for gift codes and the answer of the server | needs ui
--
--   Codes.start{ where = "New codes stand on our group page.", send = function(code) Messages.redeem:send(code) end }
--   Messages.redeemed:listen(function(ok, words) Codes.answer(ok, words) end)
--
-- Answers: does my code still work, and what did it give me?
-- The code goes to the server as it was typed, without spaces, in capitals. Only the server knows which codes exist.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Sizes = require("../Interface/Sizes")
local Windows = require("../Interface/Windows")

local Codes = {}

export type Plan = { title: string?, where: string?, send: (string) -> (), door: string? }

local reply: ((boolean, string) -> ())? = nil

function Codes.start(plan: Plan)
	Windows.window({
		name = plan.door or "Codes", title = plan.title or "Codes", icon = "ticket", width = Sizes.of("codes").width, height = Sizes.of("codes").height,
		body = function(body)
			local typed, waiting = "", false
			local field = Basic.search({ hint = "Type a code", icon = "ticket", limit = 20, change = function(now)
				typed = now:gsub("%s", ""):upper()
			end })
			field.Size = UDim2.new(1, -140, 0, math.max(46, Core.least()))
			local line = Basic.text(plan.where or "Every code works once.", { name = "Message", size = "text", color = "soft", align = "center", height = 40 })
			local button
			local function send()
				if typed == "" then
					Core.set(line, "Type the letters of your code first.")
				end
				if typed == "" or waiting then
					Basic.shake(field)
					Core.sound("deny")
					return
				end
				waiting = true
				Core.set(line, "One moment")
				line.TextColor3 = Core.color("soft")
				plan.send(typed)
				task.delay(6, function()
					if waiting and reply then
						reply(false, "No answer. Try again in a moment.")
					end
				end)
			end
			button = Basic.button({ text = "Use it", kind = "good", width = 128, press = send, sound = "" })
			local box = field:FindFirstChild("Input") :: TextBox
			box.FocusLost:Connect(function(enter)
				if enter then
					send()
				end
			end)
			reply = function(ok: boolean, words: string)
				waiting = false
				Core.set(line, words)
				line.TextColor3 = Core.legible(if ok then "good" else "bad", "paper", 6)
				Core.sound(if ok then "reward" else "deny")
				if ok then
					box.Text = ""
					Core.pop(line, 0.2)
				else
					Basic.shake(field)
				end
			end
			Core.box(nil, nil, { Parent = body }, {
				Core.list("down", 16, "center", "center"),
				Core.box(nil, 50, {}, { Core.list("across", 10, "center", "center"), field, button }), line,
			})
		end,
	})
end

function Codes.answer(ok: boolean, words: string)
	if reply then
		reply(ok, words)
	end
end

return Codes
