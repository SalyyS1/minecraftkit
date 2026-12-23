--!strict
-- What a player can do, as few verbs in words, the same as in the test player of MCKit: look walk turn use hit press write say key wait
-- stroll remember. Every act gives an outcome: { did, changed, stopped_by, seconds }. One table serves the wordless mind and rbx play --step.
--	local verbs = Verbs.new(eyes, body, desk)
--	verbs.walk({ where = "3" })      verbs.press({ words = "Buy", expect = "I get the boots" })
local Verbs = {}

export type Outcome = { did: string, changed: boolean, stopped_by: string, seconds: number, failed: boolean? }

local WHY = {
	blocked = "Something blocks the way.", time = "It is farther than you thought.", window = "A window opened.", hurt = "Something hurt you.", dead = "You died.",
	spoken = "Somebody spoke to you.", moved = "You are suddenly somewhere else.",
}
local TURNS: { [string]: number } = { forward = 0, ahead = 0, right = 90, back = 180, backward = 180, behind = 180, left = -90 }

-- desk(question, ...) asks the server side of the stage.
function Verbs.new(eyes: any, body: any, desk: (...any) -> any): any
	local V: any = { places = {} :: { [string]: Vector3 }, eyes = eyes, body = body }
	local STEP = eyes.STEP

	-- What the player could notice from his chair: every word and window, how many things, his own place.
	local function picture(): string
		local window, edge, hud, rows = eyes:screen()
		local parts: { string } = { if window then window.title else "-" }
		for _, row in rows do
			if row.seen then
				table.insert(parts, `{row.object.Name}{row.text}{math.floor(row.box.x / 6)}.{math.floor(row.box.y / 6)}.{math.floor(row.box.w / 6)}.{math.floor(row.box.h / 6)}{math.floor(row.object.BackgroundTransparency * 4)}`)
			end
		end
		local _ = edge and hud
		return table.concat(parts, "|")
	end
	V.picture = picture

	local watchHealth, watchPlace, watchWindow = 100, Vector3.zero, false
	local function begin()
		local human = body:human()
		watchHealth, watchPlace, watchWindow = if human then human.Health else 0, body:position(), eyes.window ~= nil
	end
	local looked = 0
	body.stop = function(): string?
		local human = body:human()
		local here = body:position()
		if human and human.Health <= 0 then
			return "dead"
		elseif human and human.Health < watchHealth - 1 then
			return "hurt"
		elseif (here - watchPlace).Magnitude > 25 then
			return "moved"
		end
		watchPlace = here
		if human then
			watchHealth = human.Health
		end
		looked += 1
		if looked % 20 == 0 and not watchWindow then
			if eyes:screen() then
				return "window"
			end
		end
		return nil
	end

	local function outcome(started: number, did: string, changed: boolean, stop: string?, failed: boolean?): Outcome
		return { did = did, changed = changed, stopped_by = stop or "", seconds = math.floor((os.clock() - started) * 10 + 0.5) / 10, failed = failed or nil }
	end

	local function thingOf(words: any): (any, string?)
		local number = tonumber(string.match(tostring(words or ""), "^%[?(%d+)%]?$"))
		if number then
			local thing = eyes.things[number]
			return thing, if thing then nil else `You do not see a thing with the number {number} any more. Look again.`
		end
		return nil, nil
	end
	local function nameOf(thing: any): string
		return if thing.words ~= "" then thing.words else "the " .. thing.looks
	end

	-- Where to stand to reach a thing: in it when it is small, before it when it is large.
	local function spotOf(thing: any): (Vector3, number)
		local here = body:position()
		if thing.prompt and thing.prompt.Parent then
			local holder: any = thing.prompt.Parent
			local at = if holder:IsA("BasePart") then holder.Position elseif holder:IsA("Attachment") then holder.WorldPosition else thing.center
			return at, math.max(3, math.min(6, thing.prompt.MaxActivationDistance * 0.7))
		elseif math.max(thing.size.X, thing.size.Z) < 7 then
			return thing.center, if thing.kind == "figure" or thing.kind == "player" then 5 else 1.2
		end
		local half = thing.size / 2
		local c = thing.center
		local near = Vector3.new(math.clamp(here.X, c.X - half.X, c.X + half.X), c.Y, math.clamp(here.Z, c.Z - half.Z, c.Z + half.Z))
		return near, 5
	end

	function V.walk(a: any): Outcome
		local started = os.clock()
		local where = string.lower(tostring(a.where or "forward"))
		begin()
		if eyes.window and not a.anyway then
			return outcome(started, "A window is open. Close it first, then you can walk.", false, "window", true)
		end
		local thing, missing = thingOf(where)
		if missing then
			return outcome(started, missing, false, nil, true)
		end
		local from = body:position()
		local why: string
		local name = where
		if a.spot then
			name = a.name or "the place"
			why = body:go(a.spot, { near = a.near or 4, seconds = math.min(25, 4 + (a.spot - from).Magnitude / 10) })
			if a.face and why == "" then
				body:face(a.face)
				body:turn(0)
			end
		elseif thing then
			local spot, near = spotOf(thing)
			name = nameOf(thing)
			why = body:go(spot, { near = near, seconds = math.min(20, 3 + thing.far / 10) })
		elseif where == "guide" and eyes.guideNow then
			name = "the mark"
			why = body:go(eyes.guideNow.place, { near = 5, seconds = math.min(25, 4 + (eyes.guideNow.place - from).Magnitude / 10) })
		elseif V.places[where] then
			why = body:go(V.places[where], { near = 4, seconds = 25 })
		else
			local word = string.match(where, "%a+") or "forward"
			if not TURNS[word] then
				return outcome(started, `You do not know the way to "{where}". Say forward, left 30, right, back, a number from what you see, or a place you have remembered.`, false, nil, true)
			end
			local degrees = tonumber(string.match(where, "%a+%s+(%d+)")) or math.abs(TURNS[word])
			local look = workspace.CurrentCamera.CFrame.LookVector
			local yaw = math.atan2(look.X, look.Z) - math.rad(if TURNS[word] < 0 then -degrees else degrees)
			local steps = math.clamp(tonumber(a.steps) or 8, 1, 40)
			local goal = from + Vector3.new(math.sin(yaw), 0, math.cos(yaw)) * steps * STEP
			name = word
			why = body:go(goal, { near = 1.5, seconds = 2 + steps * STEP / 12, straight = true })
		end
		local done = (body:position() - from) * Vector3.new(1, 0, 1)
		local steps = math.floor(done.Magnitude / STEP + 0.5)
		local did = if thing or a.spot or where == "guide"
			then (if why == "" then `You walked to {name}.` else `On the way to {name}: {WHY[why] or why}`)
			else `You walked {steps} steps {name}.` .. (if why ~= "" and why ~= "time" then " " .. (WHY[why] or why) else "")
		task.wait(0.15)
		return outcome(started, did, done.Magnitude > 1, if why == "" then "arrived" else why, why == "blocked" or done.Magnitude < 1)
	end

	function V.turn(a: any): Outcome
		local started = os.clock()
		local thing, missing = thingOf(a.where)
		if missing then
			return outcome(started, missing, false, nil, true)
		elseif thing then
			body:face(thing.center)
			body:turn(0)
			return outcome(started, `You look at {nameOf(thing)}.`, true)
		end
		local where = string.lower(tostring(a.where or "right"))
		local word = string.match(where, "%a+") or "right"
		local degrees = tonumber(string.match(where, "(%d+)"))
		if word == "up" or word == "down" then
			body.pitch = math.rad(if word == "up" then 20 else -50)
			task.wait(0.2)
		else
			body:turn((degrees or math.abs(TURNS[word] or 90)) * (if word == "left" then -1 else 1))
		end
		return outcome(started, `You look {where}.`, true)
	end

	function V.use(a: any): Outcome
		local started = os.clock()
		begin()
		if eyes.window then
			return outcome(started, "A window covers the world. Press something in it, or close it.", false, "window", true)
		end
		local thing, missing = thingOf(a.thing)
		if missing then
			return outcome(started, missing, false, nil, true)
		end
		if thing and thing.far > 4 then
			local spot, near = spotOf(thing)
			local why = body:go(spot, { near = near, seconds = math.min(20, 3 + thing.far / 10) })
			if why ~= "" then
				return outcome(started, `You wanted to go to {nameOf(thing)}. {WHY[why] or why}`, false, why, true)
			end
			task.wait(0.25)
		end
		-- the prompt of this thing, or the nearest one that is shown
		local best: ProximityPrompt?, near = nil, math.huge
		for prompt in eyes.shown do
			local holder: any = prompt.Parent
			if prompt.Enabled and holder and prompt:IsDescendantOf(workspace) then
				local place = if holder:IsA("Attachment") then holder.WorldPosition else holder:GetPivot().Position
				local far = (place - body:position()).Magnitude
				if thing and not prompt:IsDescendantOf(thing.root) then
					far += 1000
				end
				if far < near then
					best, near = prompt, far
				end
			end
		end
		local before, own = picture(), desk("own")
		local heard = eyes.sounds
		local did: string
		if best and (not thing or near < 1000) then
			did = `You pressed {if eyes.settings.phone then "the sign" else best.KeyboardKeyCode.Name}: "{best.ActionText}"{if best.ObjectText ~= "" then " (" .. best.ObjectText .. ")" else ""}.`
			body:hold(best)
		elseif thing and thing.click then
			did = `You clicked {nameOf(thing)}.`
			desk("click", thing.click)
		else
			did = if thing then `You touched {nameOf(thing)}.` else "There is nothing to use here."
		end
		task.wait(0.6)
		local changed = picture() ~= before or #desk("changes", own) > 0
		return outcome(started, did .. (if changed then "" else " Nothing you can see has changed."), changed, if not eyes.window and eyes:screen() then "window" else nil, not changed and eyes.sounds == heard)
	end

	function V.hit(a: any): Outcome
		local started = os.clock()
		begin()
		local thing = thingOf(a.thing)
		if thing then
			body:face(thing.center)
			if thing.far > 5 then
				body:go((spotOf(thing)), { near = 4, seconds = 6 })
			end
		end
		local before, own = picture(), desk("own")
		body:click(math.clamp(tonumber(a.seconds) or 0.1, 0.05, 3))
		task.wait(0.4)
		local changed = picture() ~= before or #desk("changes", own) > 0
		return outcome(started, (if thing then `You hit {nameOf(thing)}.` else "You hit the air.") .. (if changed then "" else " Nothing you can see has changed."), changed, nil, not changed)
	end

	-- words: what stands on the button, or the button itself
	function V.press(a: any): Outcome
		local started = os.clock()
		begin()
		local button: any = a.button
		if not button then
			eyes:look(false)
			local wanted = string.lower(tostring(a.words or ""))
			local close
			for _, one in eyes.buttons do
				local words, about = string.lower(one.words), string.lower(one.about)
				if words == wanted or (about ~= "" and (about == wanted or `{about} {words}` == wanted)) then
					button = one
					break
				elseif wanted ~= "" and not close and (string.find(words, wanted, 1, true) or string.find(about, wanted, 1, true)) then
					close = one
				end
			end
			button = button or close
		end
		if not button then
			return outcome(started, `There is no "{a.words}" to press.`, false, nil, true)
		elseif button.grey then
			return outcome(started, `"{button.words}" is grey and cannot be pressed.`, false, nil, true)
		elseif button.covered then
			return outcome(started, `Something lies over "{button.words}", your finger does not reach it.`, false, "covered", true)
		end
		local name = if button.about ~= "" and #button.about < 40 then `{button.about}: {button.words}` else button.words
		local before, own = picture(), desk("own")
		local heard, had = eyes.sounds, eyes.window ~= nil
		body:press(button.object)
		task.wait(0.55)
		local gained = desk("changes", own)
		local changed = picture() ~= before or #gained > 0
		local window = eyes:screen()
		local now = window ~= nil
		local did = `You pressed "{eyes:cutText(name)}".`
		if not changed then
			did ..= if eyes.sounds > heard then " You heard a sound, but nothing you can see has changed." else " Nothing you can see has changed."
		elseif had and not now then
			did ..= " The window closed."
		elseif now and not had then
			did ..= " A window opened."
		end
		return outcome(started, did, changed, if now and not had then "window" else nil, not changed)
	end

	function V.close(): Outcome
		local window = eyes.window or eyes:screen()
		if not window then
			return outcome(os.clock(), "No window is open.", false, nil, true)
		end
		for _, button in window.buttons do
			local words = string.lower(button.words)
			if words == "x" or words == "×" or words == "✕" or words == "✖" or string.find(words, "^close") or string.find(words, "^back$") or string.find(words, "^done$") or string.find(words, "^ok$") or string.find(string.lower(button.object.Name), "close") then
				return V.press({ button = button })
			end
		end
		return outcome(os.clock(), "You see nothing that closes this window.", false, "no way to close", true)
	end

	function V.write(a: any): Outcome
		local started = os.clock()
		local window = eyes.window or eyes:screen()
		local box = window and window.fields[1]
		if not box then
			return outcome(started, "There is no field to write in.", false, nil, true)
		end
		local before = picture()
		body:write(box, string.sub(tostring(a.words or ""), 1, 200))
		task.wait(0.4)
		return outcome(started, `You wrote "{a.words}".`, picture() ~= before)
	end

	function V.say(a: any): Outcome
		local started = os.clock()
		local words = string.sub(tostring(a.words or ""), 1, 200)
		pcall(function()
			local channels: any = game:GetService("TextChatService"):FindFirstChild("TextChannels")
			local general = channels and channels:FindFirstChild("RBXGeneral")
			if general then
				task.spawn(function()
					general:SendAsync(words)
				end)
			end
		end)
		local before = picture()
		task.wait(1)
		return outcome(started, `You said "{words}".`, picture() ~= before)
	end

	function V.key(a: any): Outcome
		local started = os.clock()
		local name = string.lower(tostring(a.name or "jump"))
		local before = picture()
		if name == "jump" or name == "space" then
			body:jump()
			task.wait(0.7)
			return outcome(started, "You jumped.", true)
		elseif name == "escape" or name == "close" then
			return V.close()
		elseif eyes.settings.phone then
			return outcome(started, `You play on a phone. There is no key {string.upper(name)}.`, false, nil, true)
		end
		local codes: { [string]: string } = { ["1"] = "One", ["2"] = "Two", ["3"] = "Three", ["4"] = "Four", ["5"] = "Five", ["6"] = "Six", ["7"] = "Seven", ["8"] = "Eight", ["9"] = "Nine", shift = "LeftShift", ctrl = "LeftControl", bag = "Backquote", menu = "M", tab = "Tab" }
		local code = codes[name] or string.upper(name)
		if not pcall(function()
			return (Enum.KeyCode :: any)[code]
		end) then
			return outcome(started, `There is no key {name}.`, false, nil, true)
		end
		body:key(code, tonumber(a.seconds))
		task.wait(0.5)
		local changed = picture() ~= before
		return outcome(started, `You pressed the key {string.upper(name)}.` .. (if changed then "" else " Nothing you can see has changed."), changed, nil, not changed)
	end

	function V.wait(a: any): Outcome
		local started = os.clock()
		begin()
		local left = math.clamp(tonumber(a.seconds) or 2, 0.3, 30)
		local before = picture()
		while left > 0 do
			left -= task.wait(0.25)
			local halt = (body.stop :: any)()
			if halt or eyes.sounds > 0 or (left > 0 and picture() ~= before) then
				return outcome(started, "You waited, then something happened.", true, halt or "news")
			end
		end
		return outcome(started, "You waited.", false, "time")
	end

	function V.remember(a: any): Outcome
		V.places[string.lower(tostring(a.name or "here"))] = body:position()
		return outcome(os.clock(), `You will find "{a.name}" again.`, true)
	end

	function V.look(): Outcome
		return outcome(os.clock(), "", false)
	end
	V.words = WHY
	return V
end

return Verbs
