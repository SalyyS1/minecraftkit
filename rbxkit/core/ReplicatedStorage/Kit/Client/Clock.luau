--!strict
-- @part clock | one step per picture for everything that moves on this device, with hit stop | needs
-- Effects, Feel, Motion and CameraMoves all run on this clock, so a hit stop freezes them together.
--
--	local leave = Clock.each(function(dt, now) ... end)      -- before each picture; dt is 0 while the clock stands still
--	leave()                                                  -- stop listening
--	Clock.stop(0.09)                                         -- hit stop: everything stands for 0.09 s, only on this device
--	Clock.after(0.1, function() ... end)                     -- like task.delay, but on this clock
--
-- It does not touch the physics or the server: others see nothing of a hit stop.
local RunService = game:GetService("RunService")

export type Listener = (dt: number, now: number) -> ()

local Clock = { now = 0, real = 0, standing = false }
local list: { { call: Listener, order: number, said: any } } = {}
local stops: { (standing: boolean) -> () } = {}
local later: { { at: number, call: () -> () } } = {}
local stand = 0
local running = false

local function step(real: number)
	real = math.min(real, 0.25) -- a long hang does not make things jump to their end
	Clock.real += real
	local dt = real
	if stand > 0 then
		dt = math.max(0, real - stand)
		stand = math.max(0, stand - real)
		if stand == 0 then
			Clock.standing = false
			for _, tell in stops do
				task.spawn(tell, false)
			end
		end
	end
	Clock.now += dt
	for i = #later, 1, -1 do
		local one = later[i]
		if one and one.at <= Clock.now then
			table.remove(later, i)
			task.spawn(one.call)
		end
	end
	for _, one in table.clone(list) do
		local ok, problem = pcall(one.call, dt, Clock.now)
		if not ok and one.said ~= problem then -- a mistake in one listener must not stop all the others
			one.said = problem
			warn(problem)
		end
	end
end

local function run()
	if not running then
		running = true
		RunService.PreRender:Connect(step)
	end
end

-- order: smaller first. Motion 10, effects 20, camera 30.
function Clock.each(call: Listener, order: number?): () -> ()
	local one = { call = call, order = order or 20, said = nil :: any }
	table.insert(list, one)
	table.sort(list, function(a: any, b: any)
		return a.order < b.order
	end)
	run()
	return function()
		local at = table.find(list, one)
		if at then
			table.remove(list, at)
		end
	end
end

function Clock.after(seconds: number, call: () -> ())
	table.insert(later, { at = Clock.now + seconds, call = call })
	run()
end

-- At most 0.2 s: longer looks like a broken game.
function Clock.stop(seconds: number)
	local wish = math.clamp(seconds, 0, 0.2)
	if wish <= stand then
		return
	end
	stand = wish
	if not Clock.standing then
		Clock.standing = true
		for _, tell in stops do
			task.spawn(tell, true)
		end
	end
	run()
end

-- tell(true) when the clock stands still, tell(false) when it goes on. For things the engine moves itself.
function Clock.onStop(tell: (standing: boolean) -> ())
	table.insert(stops, tell)
end

return Clock
