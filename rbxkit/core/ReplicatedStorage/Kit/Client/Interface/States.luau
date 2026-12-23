--!strict
-- @part interface-states | what every window needs beside its happy day: loading, empty, failed, and the way of a wish to the server | needs interface-basic, interface-core, interface-sizes
--
--	local cover = States.cover(body)                                        -- lies over the content when there is none
--	cover({ icon = "bag", text = "No fish yet", note = "The perch bite at the dock.", button = { text = "Show me", press = go } })     cover(nil)
--	if not States.saved(cover, draw) then return end                        -- the save is still on its way: says so, calls draw() when it is here
--	States.wish("buy rod2", function() return Messages.buy:askAsync("rod2") end, draw)
--	States.waits("buy rod2")                                                -- true from the press to the answer: the button rests
--
-- A wish may return nothing (the save shows what happened), true, or false and a reason in words for the player; the answer of askAsync
-- can be handed on as it is. Every way ends:
-- done, refused with the reason, an error, or no answer after eight seconds. It never says "nothing was taken" when nobody knows.
local Basic = require("./Basic")
local Core = require("./Core")
local Sizes = require("./Sizes")

export type Cover = { icon: string?, text: string, note: string?, button: { text: string, icon: string?, press: () -> () }?, busy: boolean? }

local States = {}

local PATIENCE = 8 -- seconds for one answer
local LATE = 20 -- seconds after which a save that does not come is called late
local began = os.clock()

----------------------------------------------------------------------------------------------- nothing to show

function States.cover(parent: GuiObject): (Cover?) -> ()
	local frame: Frame? = nil
	return function(what: Cover?)
		if frame then
			frame:Destroy()
			frame = nil
		end
		for _, other in parent:GetChildren() do -- what lies below rests: nobody presses a tab of a list that is not there
			if other:IsA("GuiObject") then
				if what then
					if other.Visible then
						other:SetAttribute("Covered", true)
						other.Visible = false
					end
				elseif other:GetAttribute("Covered") then
					other:SetAttribute("Covered", nil)
					other.Visible = true
				end
			end
		end
		if not what then
			return
		end
		local size = Sizes.of("cover")
		local sign = Basic.icon(what.icon or (if what.busy then "hourglass" else "info"), size.sign, if what.busy then "soft" elseif what.icon == "alert" then "bad" else nil, if what.icon == "alert" then "paper" else nil)
		local column = Core.box(nil, nil, { Name = "Cover", ZIndex = 5 }, {
			Core.list("down", size.gap, "center", "center"), sign,
			Basic.text(what.text, { name = "Message", size = "lead", strong = true, align = "center", wrap = true, width = size.text }),
			if what.note then Basic.text(what.note, { name = "Hint", size = "text", color = "soft", align = "center", wrap = true, width = size.text }) else nil,
		})
		local button = what.button
		if button then
			Core.box(10, 4, { Parent = column, LayoutOrder = 8 })
			local go = Basic.button({ text = button.text, icon = button.icon, kind = "good", width = 212, height = 57, press = button.press, name = "Go", order = 9 })
			go.Parent = column
		end
		column.Parent = parent
		frame = column
		if what.busy and not Core.device.calm then -- a quiet turn says: this is not stuck
			task.spawn(function()
				while column.Parent do
					Core.move(sign, { Rotation = sign.Rotation + 180 }, "soft")
					task.wait(1.1)
				end
			end)
		end
	end
end

-- Is the save of the player here? If not, the cover says it, and `again` runs as soon as it is, or when it is late.
function States.saved(cover: (Cover?) -> (), again: () -> ()): boolean
	local data = Core.neighbour("MyData") :: any
	if not data or not (data :: any).ready or (data :: any).ready() then
		return true
	end
	local late = os.clock() - began > LATE
	cover(if late
		then { icon = "alert", text = "Your things are not here yet", note = "Nothing is lost. We keep trying; if it stays like this, please join again.", busy = nil }
		else { icon = "hourglass", text = "One moment, your things are coming", busy = true })
	task.spawn(function()
		while not (data :: any).ready() do
			task.wait(0.25)
			if not late and os.clock() - began > LATE then
				break
			end
		end
		again()
	end)
	return false
end

----------------------------------------------------------------------------------------------- the way of a wish

local waiting: { [string]: boolean } = {}

function States.waits(key: string): boolean
	return waiting[key] == true
end

-- see() runs when the waiting begins and when it is over. done(ok, why) runs once at the end, when somebody wants to know; it returns true
-- when it has shown the reason itself, else a short message says it.
function States.wish(key: string, call: () -> ...any, see: (() -> ())?, done: ((boolean, string?) -> boolean?)?)
	if waiting[key] then
		return
	end
	waiting[key] = true
	local over = false
	local function finish(ok: boolean, why: string?)
		if over then
			return
		end
		over, waiting[key] = true, nil
		local told = if done then done(ok, why) else nil
		if not ok then
			Core.sound("deny")
			if told ~= true then
				Basic.tell(why or "That did not work. Please try again.", "bad")
			end
		end
		if see then
			see()
		end
	end
	local thread = task.spawn(function()
		local fine, ok, why, more = pcall(call)
		if fine and ok == true and type(why) == "boolean" then
			ok, why = why, more -- askAsync says first that the question arrived, then what the server answered
		end
		if not fine then
			warn(`[Screens] {key}: {ok}`)
			finish(false)
		else
			finish(ok ~= false, if type(why) == "string" then why else nil)
		end
	end)
	if not over then
		if see then
			see()
		end
		task.delay(PATIENCE, function()
			if not over then
				finish(false, "The server has not answered. Look at what you have before you try again.")
				if coroutine.status(thread) == "suspended" then
					pcall(task.cancel, thread)
				end
			end
		end)
	end
end

return States
