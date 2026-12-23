--!strict
-- A mind without words: it gives every possible act a value and throws dice weighted with these values. It follows only what the
-- game shows: marks, prompts, buttons, bright and moving things, the biggest thing in view. It learns what paid and what did nothing.
--	local mind = Mind.new(character, eyes, body, verbs, needs, desk, say)
--	mind:play(180)
-- Same character, same seed, same game: the same visit. It has no opinion; detectors note what a person would call broken.
local Mind = {}
Mind.__index = Mind

local WORTH: { [string]: number } = { pickup = 7, goal = 6.5, figure = 6, landmark = 4.5, building = 3.6, sign = 3, door = 3.4, pad = 3.4, vehicle = 3, platform = 2, player = 2.4, thing = 1.4, danger = 0.2, lamp = 0.3, plant = 0.2 }
local CLOSING = { "^x$", "^×$", "^✕$", "^✖$", "^close", "^back$", "^no$", "^no ", "^cancel", "^later", "^not now", "^done$" }

-- words on a button that tell a state; nobody expects them to do anything
local STATE = { "^owned", "^equipped", "^bought", "^sold", "^max", "^full", "^claimed", "^done", "^active", "^selected", "^locked", "^in use", "^using", "^you have", "^have it", "^soon", "^coming soon" }

local function matches(text: string, patterns: { string }): boolean
	for _, pattern in patterns do
		if string.find(text, pattern) then
			return true
		end
	end
	return false
end

-- "1,250" -> 1250, "2.5K" -> 2500; the first number of a text
local BIG: { [string]: number } = { k = 1e3, m = 1e6, b = 1e9, t = 1e12 }
function Mind.number(text: string): number?
	local digits, letter = string.match(text, "(%d[%d,%.]*)%s?([KkMmBbTt]?)%f[^%a]")
	if not digits then
		digits = string.match(text, "(%d[%d,%.]*)")
	end
	if not digits then
		return nil
	end
	local clean = string.gsub(digits, ",", "")
	local value = tonumber((string.gsub(clean, "%.$", "")))
	return value and value * (BIG[string.lower(letter or "")] or 1)
end

function Mind.new(character: any, eyes: any, body: any, verbs: any, needs: any, desk: any, say: any): any
	local self: any = setmetatable({}, Mind)
	self.c, self.eyes, self.body, self.verbs, self.needs, self.desk, self.say = character, eyes, body, verbs, needs, desk, say
	self.likes = character.likes or {}
	self.dice = Random.new(character.seed or 1)
	self.used, self.dull, self.tired = {} :: { [string]: number }, {} :: { [string]: number }, {} :: { [string]: number }
	self.paid = {} :: { [string]: number } -- what kind of thing gave something
	self.known = {} :: { [string]: boolean } -- texts, kinds and windows seen before
	self.cells = {} :: { [string]: number }
	self.walls = {} :: { [string]: number }
	self.steps, self.seeds, self.lostSince = 0, 0, nil :: number?
	self.finds = {} :: { [string]: any }
	self.memory = {} :: { [string]: any } -- things seen before: one goes back to the shop one has passed
	self.turned = {} :: { [string]: number }
	self.money = nil :: number?
	return self
end

function Mind:like(what: string): number
	return self.likes[what] or 1
end

function Mind:find(kind: string, words: string, more: any?)
	local key = `{kind}: {words}`
	if self.finds[key] then
		self.finds[key] += 1
		return
	end
	self.finds[key] = 1
	local row = more or {}
	row.what, row.words, row.at = kind, words, self.body:position()
	self.say("find", row)
end

-- Counts what is seen for the first time.
function Mind:news(moment: any): number
	local fresh = 0
	local function meet(key: string, worth: number)
		if not self.known[key] then
			self.known[key] = true
			fresh += worth
		end
	end
	for _, thing in moment.around do
		meet(`thing {thing.what} {thing.looks} {thing.words}`, 1)
	end
	for _, text in moment.hud do
		meet("hud " .. string.gsub(text, "%d", "#"), 1)
	end
	for _, text in moment.signs or {} do
		meet("sign " .. string.gsub(text, "%d", "#"), 1)
	end
	if moment.window then
		meet("window " .. moment.window.title, 4)
	end
	for _, prompt in moment.prompts do
		meet("prompt " .. prompt.words, 2)
	end
	local at = self.body:position()
	local cell = `{math.floor(at.X / 24)} {math.floor(at.Z / 24)}`
	if not self.cells[cell] then
		fresh += 0.5
	end
	self.cells[cell] = (self.cells[cell] or 0) + 1
	return fresh
end

-- What a person would call broken, seen in passing.
function Mind:notice(moment: any)
	local texts: { string } = {}
	for _, list in { moment.hud, moment.signs or {}, if moment.window then moment.window.reads else {} } do
		for _, text in list do
			table.insert(texts, text)
		end
	end
	for _, button in self.eyes.buttons do
		table.insert(texts, button.words)
		if button.covered then
			self:find("covered button", `something lies over the button "{button.words}"`, { by = button.covered, object = button.object:GetFullName() })
		end
	end
	for _, text in texts do
		local odd = self.eyes.odd(text)
		if odd then
			self:find("raw text", `a text shows "{odd}": {string.sub(text, 1, 90)}`)
		end
		if string.find(text, "[\225\186-\225\187]") or string.find(text, "đ") or string.find(text, "ư") or string.find(text, "ơ") then
			self:find("foreign text", `players abroad cannot read this: "{string.sub(text, 1, 90)}"`)
		end
	end
	for _, text in self.eyes:tooLong() do
		self:find("text out of its box", `the text "{string.sub(text, 1, 60)}" is bigger than its box on {if self.eyes.settings.phone then "a phone" else "a monitor"}`)
	end
	for _, button in self.eyes.edge do
		if button.off then
			self:find("button off the screen", `the button "{button.words}" lies outside of the screen`, { object = button.object:GetFullName() })
		end
	end
end

export type Act = { value: number, key: string, verb: string, args: any, why: string }

function Mind:options(moment: any): { Act }
	local list: { Act } = {}
	local used, dull = self.used, self.dull
	local function add(value: number, key: string, verb: string, args: any, why: string)
		if key == self.again then -- nothing happened the first time: people press again at once, then they give up
			table.insert(list, { value = math.max(value, 0) + 9, key = key, verb = verb, args = args, why = "did I hit it?" })
			return
		end
		table.insert(list, { value = value - 4 * (dull[key] or 0) - (self.tired[verb] or 0), key = key, verb = verb, args = args, why = why })
	end
	if moment.window then
		local title = moment.window.title
		local stay = if self.inside == title then self.stay or 0 else 0
		for _, button in self.eyes.buttons do
			if button.window and not button.grey and not button.covered then
				local words = string.lower(button.words)
				local closing = matches(words, CLOSING) or string.find(string.lower(button.object.Name), "close") ~= nil
				local key = `press {title} > {button.about} {string.gsub(button.words, "%d", "#")}`
				if closing then
					add(0.8 + 1.1 * stay, key, "press", { button = button, words = button.words, closes = true }, "it closes the window")
				elseif matches(words, STATE) then
					add(0.4 - 3 * (used[key] or 0), key, "press", { button = button, words = button.words, state = true }, "it tells how things are")
				else
					local price = Mind.number(button.words)
					local value, why = 5.2, "a button in the window"
					if price and price > 0 then
						if self.money and price <= self.money then
							value, why = 8.5, "I can pay this"
							key ..= " with money"
						elseif self.money then
							value, why = 1.2, "too expensive for me"
							if not self.wish or price < self.wish.price then -- something to save for
								self.wish = { price = price, name = if button.about ~= "" then string.match(button.about, "^[^%.]+") or button.about else button.words, spot = self.body:position(), face = self.lastPrompt }
							end
						end
					end
					add(value * self:like("windows") - 3 * (used[key] or 0), key, "press", { button = button, words = button.words }, why)
				end
			end
		end
		add(0.2 + 0.25 * stay, "wait", "wait", { seconds = 1.5 }, "looking at it")
		return list
	end
	-- outside of windows
	local guide = self.eyes.guideNow
	if guide then
		local far = moment.guide.steps
		add(if far > 2 then 10 * self:like("guide") - 2.5 * (used["guide"] or 0) / math.max(1, (self.usedGuide or 1)) else 1.5, "guide", "walk", { where = "guide" }, "something points there")
	end
	for prompt: any in self.eyes.shown do
		if prompt.Enabled and prompt:IsDescendantOf(workspace) then
			local key = `prompt {prompt.ActionText} {prompt.ObjectText}`
			local holder: any = prompt.Parent
			self.lastPrompt = if holder:IsA("Attachment") then holder.WorldPosition else holder:GetPivot().Position
			if self.money and self.wish and self.money >= self.wish.price then -- he comes to buy
				key ..= ` for {self.wish.name}`
				add(12 - 2.5 * (used[key] or 0), key, "use", {}, `now I can pay {self.wish.name}`)
			else
				add(8.6 * self:like("things") - 3.2 * (used[key] or 0), key, "use", {}, `a sign says "{prompt.ActionText}"`)
			end
		end
	end
	for _, button in self.eyes.buttons do
		if not button.window and not button.grey and not button.covered then
			local key = `press hud > {button.about} {string.gsub(button.words, "%d", "#")}`
			local price = Mind.number(button.words)
			local value = 3.6
			if price and self.money and price > 0 then
				value = if price <= self.money then 7.5 else 1
			end
			add(value * self:like("windows") - 2.6 * (used[key] or 0), key, "press", { button = button, words = button.words }, "a button on the screen")
		end
	end
	local inView: { [string]: boolean }, inviting = {}, 0
	local place = self.body:position()
	for _, thing in self.eyes.things do
		local at = thing.center
		local family = `{thing.kind} {thing.looks}`
		-- somebody who walks around is the same person at every place
		local key = if thing.kind == "player" then `thing {family} {thing.words}` else `thing {family} {math.floor(at.X / 6)} {math.floor(at.Z / 6)}`
		inView[key] = true
		local worth = (WORTH[thing.kind] or 1) * self:like("things")
		if thing.kind == "player" then
			worth *= self:like("people")
		end
		worth += math.min(2, thing.big * 2) + (if thing.glow then 0.6 else 0) + (if thing.moving then 0.8 else 0)
		if thing.prompt or thing.click then
			worth += 2.2
		end
		local paid = self.paid[family] or 0
		worth += math.clamp(paid, -3.5, 3)
		-- What pays is wanted as long as there is something to buy. Without a goal the twentieth coin is only the twentieth coin.
		if paid > 0 and not self.wish then
			worth *= math.max(0.5, (self.needs.joy[self.moneyName or ""] or 7) / 7)
		end
		if thing.size.X < 7 and math.abs(at.Y - self.body:position().Y) > 14 then
			worth -= 3.5 -- up on a roof or down in a hole
		end
		if worth - 4.5 * (used[key] or 0) > 2.4 then
			inviting += 1
		end
		if thing.kind ~= "player" then
			self.memory[key] = { worth = worth, at = at, name = if thing.words ~= "" then thing.words else "the " .. thing.looks, family = family, size = thing.size }
		end
		add(worth - thing.far / 22 - math.abs(thing.side) / 200 - 4.5 * (used[key] or 0), key, if thing.click then "use" else "walk", { where = tostring(thing.n), thing = tostring(thing.n), family = family }, `I see {if thing.words ~= "" then thing.words else "a " .. thing.looks}`)
	end
	for key, old in self.memory do
		if not inView[key] and old.worth > 2 then
			local far = ((old.at - place) * Vector3.new(1, 0, 1)).Magnitude
			if far < 8 then
				self.memory[key] = nil -- I stand where it was, and it is not there
			else
				add(old.worth * 0.85 - far / 22 - 4.5 * (used[key] or 0), key, "walk", { spot = old.at, near = math.max(2, math.max(old.size.X, old.size.Z) / 2 + 3), name = old.name, family = old.family }, `I remember {old.name}`)
			end
		end
	end
	local wish = self.wish
	if wish and self.money and self.money >= wish.price and ((wish.spot - place) * Vector3.new(1, 0, 1)).Magnitude > 6 then
		add(8.2 * self:like("windows") - 2 * (used["wish"] or 0), "wish", "walk", { spot = wish.spot, near = 3, face = wish.face, name = `the place where {wish.name} is sold` }, `I have enough for {wish.name} now`)
	end
	-- a look over the shoulder costs half a second and is what everybody does first when nothing is in front of him
	local spot = `{math.floor(place.X / 12)} {math.floor(place.Z / 12)}`
	if inviting < 2 then
		add(4.6 - 1.7 * (self.turned[spot] or 0), "turn", "turn", { where = if self.dice:NextNumber() < 0.5 then "right 100" else "left 100", spot = spot }, "looking around")
	end
	-- places where nobody has been yet
	local here = self.body:position()
	local look = workspace.CurrentCamera.CFrame.LookVector
	local yaw = math.atan2(look.X, look.Z)
	for turn = -150, 180, 30 do
		local angle = yaw - math.rad(turn)
		local way = Vector3.new(math.sin(angle), 0, math.cos(angle))
		local fresh = 0
		for _, far in { 20, 40, 60 } do
			local spot = here + way * far
			if not self.cells[`{math.floor(spot.X / 24)} {math.floor(spot.Z / 24)}`] then
				fresh += 1 / 3
			end
		end
		local wall = self.walls[`{math.floor(here.X / 12)} {math.floor(here.Z / 12)} {math.floor(math.deg(angle) / 30 + 0.5) % 12}`] or 0
		if fresh > 0 then
			add(2.1 * self:like("wander") * fresh - 2.5 * wall - math.abs(turn) / 160, "wander", "walk", { where = if turn >= 0 then `right {turn}` else `left {-turn}`, steps = self.dice:NextInteger(6, 14), wander = true, angle = angle }, "I have not been there")
		end
	end
	add(0.4, "wait", "wait", { seconds = 2 }, "I do not know what to do")
	return list
end

function Mind:choose(list: { Act }): (Act, number)
	local top = -math.huge
	for _, act in list do
		top = math.max(top, act.value)
	end
	local heat = self.c.whim or 0.8
	local sum = 0
	local weights = {}
	for i, act in list do
		weights[i] = math.exp((act.value - top) / heat)
		sum += weights[i]
	end
	local throw = self.dice:NextNumber() * sum
	for i, act in list do
		throw -= weights[i]
		if throw <= 0 then
			return act, top
		end
	end
	return list[#list], top
end

-- One look, one decision, one act.
function Mind:step(): any
	self.steps += 1
	local started = os.clock()
	for verb, tired in self.tired do
		self.tired[verb] = tired * 0.75
	end
	if not self.body:alive() then
		if not self.wasDead then
			self.wasDead = true
			self.deaths = (self.deaths or 0) + 1
			self.say("died", { at = self.body:position(), deaths = self.deaths })
		end
		task.wait(0.5)
		return nil
	end
	if self.wasDead then
		self.wasDead = false
		self.say("back", { at = self.body:position() })
	end
	local moment = self.eyes:look(false)
	if moment.covered then -- a loading screen: nothing to see, nothing to do
		self.coveredSince = self.coveredSince or os.clock()
		self.needs:step(0.5, 0, nil, false, false, "loading")
		task.wait(0.4)
		return nil
	elseif self.coveredSince then
		self.say("uncovered", { after = os.clock() - self.coveredSince })
		self.coveredSince = nil
	end
	local hurt = false
	for _, event in moment.happened do
		hurt = hurt or event.what == "hurt"
	end
	local fresh = self:news(moment)
	self:notice(moment)
	-- reading and thinking take a moment; a fast child reads little
	local letters = 0
	if moment.window and not self.known["read " .. moment.window.title] then
		self.known["read " .. moment.window.title] = true
		for _, text in moment.window.reads do
			letters += math.min(#text, self.c.reads or 160)
		end
		if letters > 220 then
			self:find("long text", `the window "{moment.window.title}" holds {letters} letters at once`)
		end
	end
	task.wait((self.c.think or 0.8) + math.min(6, letters / (self.c.speed or 22)))
	local list = self:options(moment)
	local act, top = self:choose(list)
	-- does he know what to do?
	if top < 2.4 and not moment.window then
		if not self.lostSince then
			self.lostSince = os.clock()
			self.say("lost", { why = "nothing in view invites", at = self.body:position() })
		end
	elseif self.lostSince then
		self.say("found", { after = os.clock() - self.lostSince })
		self.lostSince = nil
	end
	local own = self.desk("own")
	local at = self.body:position()
	local result = self.verbs[act.verb](act.args)
	self.used[act.key] = (self.used[act.key] or 0) + 1
	if self.desk("changes", own)[1] and act.args.family then
		self.used[act.key] = 0 -- it gave something: when it is there again, it is worth another walk
	end
	if moment.window then
		self.stay = if self.inside == moment.window.title then (self.stay or 0) + 1 else 1
		self.inside = moment.window.title
	else
		self.inside, self.stay = nil, 0
	end
	if act.key == "guide" then
		self.usedGuide = (self.usedGuide or 0) + 1
	elseif act.verb == "turn" then
		self.turned[act.args.spot] = (self.turned[act.args.spot] or 0) + 1
	end
	-- what did it bring?
	local gains = self.desk("changes", own)
	local gain, spent, gained = false, false, ""
	for _, change in gains do
		if change.kind == "goods" and change.more > 0 then
			gain, gained = true, change.name
		elseif change.kind == "goods" and change.more < 0 then
			spent = true
		end
	end
	if gain or spent then
		self:learnMoney(gains)
	end
	if spent then
		self.wish = nil -- he has it now, the next one comes when he sees the prices again
	end
	if act.args.family then
		local family = act.args.family
		self.paid[family] = (self.paid[family] or 0) + (if gain then 2 elseif result.stopped_by == "arrived" then -1.4 else -0.5)
	end
	if gain and self.eyes:signature() == self.lastPicture and self.eyes.sounds == 0 then
		self:find("silent gain", `I got something ({gains[1].name}) and nothing on the screen shows it`)
	end
	self.lastPicture = self.eyes:signature()
	local failed = result.failed == true and not gain
	failed = failed and not act.args.state
	self.again = if failed and (act.verb == "press" or act.verb == "use") and result.stopped_by == "" and not self.dull[act.key] then act.key else nil
	if failed then
		self.dull[act.key] = (self.dull[act.key] or 0) + 1
		if act.verb == "press" and self.dull[act.key] == 2 and result.stopped_by ~= "covered" then
			self:find("dead button", `I pressed "{act.args.words}" twice and nothing happened`, { object = act.args.button.object:GetFullName() })
		elseif act.verb == "use" and self.dull[act.key] == 2 then
			self:find("dead prompt", `{act.why}, I used it twice and nothing happened`)
		end
	end
	if result.stopped_by == "blocked" and act.args.wander then
		local key = `{math.floor(at.X / 12)} {math.floor(at.Z / 12)} {math.floor(math.deg(act.args.angle) / 30 + 0.5) % 12}`
		self.walls[key] = (self.walls[key] or 0) + 1
		self:wall(act.args.angle)
	elseif result.stopped_by == "blocked" and act.verb == "walk" and self.body.goal then
		local way = self.body.goal - self.body:position()
		self:wall(math.atan2(way.X, way.Z))
	end
	local human = self.body:human()
	-- Who is falling or was thrown into the air cannot walk; that says nothing about the way.
	if result.stopped_by == "blocked" and act.key == "guide" and human and human.FloorMaterial ~= Enum.Material.Air then
		self:find("guide without a way", "the mark points to a place that I cannot reach")
	end
	if act.args.closes and self.eyes:screen() and result.changed == false then
		self:find("window that does not close", `the window "{moment.window.title}" stays open`)
	end
	if act.verb ~= "press" then
		self.tired[act.verb] = (self.tired[act.verb] or 0) + (if act.verb == "wait" then 0.6 else 0.35)
	end
	self.needs:step(os.clock() - started, fresh, if gain then gained else nil, failed, hurt, act.key)
	table.sort(list, function(a, b)
		return a.value > b.value
	end)
	local choices = {}
	for i = 1, math.min(3, #list) do
		choices[i] = `{math.floor(list[i].value * 10) / 10} {list[i].verb} {list[i].why}`
	end
	self.say("step", {
		n = self.steps, verb = act.verb, why = act.why, worth = math.floor(act.value * 10) / 10, did = result.did, changed = result.changed, stopped = result.stopped_by,
		took = math.floor((os.clock() - started) * 10) / 10, news = fresh, gain = gain or nil, will = math.floor(self.needs.will), feels = self.needs:words(), choices = choices,
		window = moment.window and moment.window.title, happened = if #moment.happened > 0 then moment.happened else nil, at = self.body:position(),
	})
	return result
end

-- The number on the screen that moved together with the purse is the money, so prices can be compared with it.
function Mind:learnMoney(changes: { any })
	for _, change in changes do
		if type(change.new) == "number" and change.kind == "goods" then
			self.money = if self.moneyName == nil or self.moneyName == change.name then change.new else self.money
			self.moneyName = self.moneyName or change.name
		end
	end
end

-- Something solid that nobody can see?
function Mind:wall(angle: number)
	local rule = RaycastParams.new()
	rule.FilterType, rule.FilterDescendantsInstances, rule.RespectCanCollide = Enum.RaycastFilterType.Exclude, { self.eyes.player.Character }, true
	local hit = workspace:Raycast(self.body:position(), Vector3.new(math.sin(angle), 0, math.cos(angle)) * 6, rule)
	if hit and hit.Instance.Transparency > 0.85 and hit.Normal.Y < 0.5 then
		self:find("invisible wall", "the way looks free, but something I cannot see stops me", { object = hit.Instance:GetFullName() })
	end
end

function Mind:play(seconds: number): string
	local ends = os.clock() + seconds
	while os.clock() < ends do
		local ok, problem = pcall(self.step, self)
		if not ok then
			self.say("trouble", { problem = tostring(problem) })
			task.wait(0.5)
		end
		if self.needs:enough() then
			return "bored"
		elseif (self.deaths or 0) >= (self.c.lives or 6) then
			return "died too often"
		end
	end
	return "time"
end

return Mind
