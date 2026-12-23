--!strict
-- THE STAGE: runs inside the test engine (r-engine) beside the game, once on the server side and once per player.
-- It starts the scripts of the place, then does the job that Context.Job names, and prints facts for the tool outside.
--	r-engine run --rojo default.project.json --harness stage/init.luau --run-context loopback --physics on --context '{"Job":"visit"}'
-- Context.Length is the time to play; Context.Seconds belongs to the engine and is the length of the whole run.
-- Jobs: visit (a player without knowledge), forge (forged messages), again (leave and come back), crowd (many at once),
-- abilities (each one used rightly, too early, without the thing, hammered), steps (acts given from outside). It is only mounted in test runs and never becomes a part of the game.
local Boot = require(script.Boot)
local Desk = require(script.Desk)
local Say = require(script.Say)

local DESK = "RbxPlayDesk"

local function server(context: any)
	local say = Say.new()
	local count = Boot.start("server")
	say("started", { side = "server", scripts = count })
	if context.Job == "crowd" or context.Job == "again" then
		require(script:FindFirstChild(if context.Job == "crowd" then "Crowd" else "Again") :: any)(context, say)
		return
	end
	Desk.open(context, say)
	if context.Job == "forge" then
		(require :: any)(script:FindFirstChild("ForgeDesk"))(context, say)
	elseif context.Job == "abilities" then
		(require :: any)(script:FindFirstChild("AbilitiesDesk"))(context, say)
	end
end

local function client(context: any)
	local player = game:GetService("Players").LocalPlayer
	local say = Say.new(player)
	local character = (context.Characters and context.Characters[player.Name]) or context.Character or {}
	local camera = workspace.CurrentCamera
	local place = workspace:FindFirstChildWhichIsA("SpawnLocation", true)
	if place then
		camera.CFrame = place.CFrame * CFrame.new(0, 8, 14)
	end
	local count = Boot.start("client")
	say("started", { side = "client", scripts = count })
	local desk = game:GetService("ReplicatedStorage"):WaitForChild(DESK) :: RemoteFunction
	local function ask(...: any): any
		return desk:InvokeServer(...)
	end
	local model = player.Character or player.CharacterAdded:Wait()
	model:WaitForChild("HumanoidRootPart")
	model:WaitForChild("Humanoid")
	say("born", { at = model:GetPivot().Position })
	if context.Job == "forge" then
		(require :: any)(script:FindFirstChild("Forge"))(context, say, ask)
		return
	elseif context.Job == "abilities" then
		(require :: any)(script:FindFirstChild("Abilities"))(context, say)
		return
	end
	local Body = require(script.Body)
	local Eyes = require(script.Eyes)
	local Verbs = require(script.Verbs)
	local Needs = require(script.Needs)
	local settings = { phone = character.device == "phone", reads = character.reads or 160 }
	local body = Body.new(player, context, settings)
	local eyes = Eyes.new(player, body, settings)
	local verbs = Verbs.new(eyes, body, ask)
	local needs = Needs.new(character)
	task.spawn(function()
		local from: Vector3 = body:position()
		while ((body:position() - from) * Vector3.new(1, 0, 1)).Magnitude < 2 or body.heading == nil do
			task.wait(0.1)
		end
		say("moved", { at = body:position() })
	end)
	if context.Shots then
		task.spawn((require :: any)(script:FindFirstChild("Shots")).watch, context, say, player, eyes)
	end
	task.wait(0.3)
	if context.Job == "steps" then
		(require :: any)(script:FindFirstChild("Steps"))(context, say, ask, eyes, body, verbs, needs)
		return
	end
	local Mind = require(script.Mind)
	local mind = Mind.new(character, eyes, body, verbs, needs, ask, say)
	local why = mind:play(context.Length or 180)
	say("end", { why = why, steps = mind.steps, will = needs.will, longest = math.max(needs.longest, needs.quiet), deaths = mind.deaths or 0 })
	task.wait(0.2)
	print("@done")
end

return { Server = server, Client = client, Run = server }
