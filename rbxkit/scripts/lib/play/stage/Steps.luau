--!strict
-- ACTS FROM OUTSIDE, for a mind of its own (rbx play --step). The whole list is played again from the start and one act longer
-- each time; the same list gives the same visit, so nothing has to stay open between two thoughts and the game waits while one thinks.
--	Context.Acts = { { verb = "walk", args = { where = "3" } }, { verb = "press", args = { words = "Buy" }, expect = "I get the boots" } }
-- After each act it says what came of it, at the end what the player sees now. The record holds more than the player is told.
local Mind = require(script.Parent.Mind)

local ALONE: { [string]: boolean } = { new = true, find = true, news = true, play = true, step = true }

return function(context: any, say: any, ask: any, eyes: any, body: any, verbs: any, needs: any)
	local character = context.Character or {}
	local mind: any = Mind.new(character, eyes, body, verbs, needs, ask, say)
	local begun = os.clock()

	-- Lets the wordless mind walk about until something is worth a thought.
	function verbs.stroll(a: any): any
		local started = os.clock()
		local most = math.clamp(tonumber(a.seconds) or 20, 3, 60)
		local acts, seen = {}, mind.steps
		local before = if eyes.window then eyes.window.title else ""
		while os.clock() - started < most do
			local result = mind:step()
			if result then
				table.insert(acts, result.did)
			end
			local window = eyes:screen()
			if (window and window.title ~= before) or not body:alive() or needs:enough() then
				break
			end
		end
		local told = {}
		for i = math.max(1, #acts - 3), #acts do
			table.insert(told, acts[i])
		end
		return { did = `You strolled about, {mind.steps - seen} things to do on the way. ` .. table.concat(told, " "), changed = true, stopped_by = if eyes:screen() then "window" else "time", seconds = os.clock() - started }
	end

	-- a loading screen: everybody waits for its end
	local waited = 0
	while eyes:look(false).covered and waited < 30 do
		waited += task.wait(0.25)
	end
	for n, act in context.Acts or {} do
		local moment = eyes:look(false)
		local fresh = mind:news(moment)
		mind:notice(moment)
		local hurt = false
		for _, event in moment.happened do
			hurt = hurt or event.what == "hurt"
		end
		task.wait(character.think or 0.8)
		local began, own = os.clock(), ask("own")
		local before = eyes:signature()
		local result: any
		if not body:alive() then
			-- lying on the ground: every act is only waiting for the next life
			while not body:alive() and os.clock() - began < 12 do
				task.wait(0.25)
			end
			task.wait(0.3)
			result = { did = "You were dead. Now you stand here again.", changed = true, stopped_by = "dead", seconds = os.clock() - began }
		else
			local verb = verbs[act.verb]
			if type(verb) ~= "function" or ALONE[act.verb] then
				result = { did = `There is no "{act.verb}".`, changed = false, stopped_by = "", seconds = 0, failed = true }
			else
				local ok, value = pcall(verb, act.args or {})
				result = if ok then value else { did = "That did not work.", changed = false, stopped_by = "", seconds = 0, failed = true, problem = tostring(value) }
			end
		end
		local gains, gain, words = ask("changes", own), nil :: string?, {}
		for _, change in gains do
			if change.kind == "goods" then
				gain = if change.more > 0 then change.name else gain
				table.insert(words, `{change.name} {tostring(change.old)} to {tostring(change.new)}`)
			end
		end
		mind:learnMoney(gains)
		if act.verb ~= "stroll" then -- on a stroll every step has been counted already
			needs:step(os.clock() - began + (character.think or 0.8), fresh, gain, result.failed == true and not gain, hurt, `{act.verb} {act.args and (act.args.words or act.args.where or act.args.thing) or ""}`)
		end
		if gain and before == eyes:signature() and eyes.sounds == 0 then
			mind:find("silent gain", `I got something ({gain}) and nothing on the screen shows it`)
		end
		say("act", {
			n = n, verb = act.verb, args = act.args, expect = act.expect, did = result.did, changed = result.changed, stopped_by = result.stopped_by, seconds = os.clock() - began, failed = result.failed, problem = result.problem,
			own = if #words > 0 then words else nil, will = needs.will, at = body:position(), clock = os.clock() - begun,
		})
		if needs:enough() then
			break
		end
	end
	local moment = eyes:look(true)
	mind:news(moment)
	mind:notice(moment)
	moment.feeling = needs:words()
	moment.self.dead = if body:alive() then nil else true
	say("moment", { moment = moment, will = needs.will, over = needs:enough(), clock = os.clock() - begun, at = body:position(), covered = waited })
	task.wait(0.1)
	print("@done")
end
