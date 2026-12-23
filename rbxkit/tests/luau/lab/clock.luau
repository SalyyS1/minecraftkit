--!strict
-- The clock of the test lab. Time is not real here: an hour passes as fast as the computer can count.
-- It gives every server and every player of a test an own `task` library, and runs their threads frame by frame.
--
--	local clock = Clock.new(1 / 60)
--	local task = clock:library(owner)      -- owner = { dead = false, problem = function(text) end }
--	clock:run(5)                           -- five seconds of the game
export type Owner = { dead: boolean, problem: (text: string) -> () }
type Entry = { at: number, order: number, owner: Owner, thread: thread, args: { [any]: any } }

local Clock = {}
Clock.__index = Clock

function Clock.new(frame: number?)
	local self = setmetatable({}, Clock)
	self.now = 0
	self.frame = frame or 1 / 60
	self.order = 0
	self.heap = {} :: { Entry } -- the thread that is due first stands at the top
	self.later = {} :: { { owner: Owner, call: (...any) -> (), args: { [any]: any } } }
	self.beats = {} :: { (step: number) -> () }
	self.stopped = {} :: { [thread]: boolean }
	self.begun = os.clock()
	self.patience = 200 -- real seconds; a test that hangs ends with an error and not never
	return self
end
export type Clock = typeof(Clock.new())

local function before(a: Entry, b: Entry): boolean
	return a.at < b.at or (a.at == b.at and a.order < b.order)
end
local function push(heap: { Entry }, entry: Entry)
	table.insert(heap, entry)
	local i = #heap
	while i > 1 and before(heap[i], heap[i // 2]) do
		heap[i], heap[i // 2] = heap[i // 2], heap[i]
		i //= 2
	end
end
local function pop(heap: { Entry }): Entry
	local top, last = heap[1], table.remove(heap) :: Entry
	if #heap > 0 then
		heap[1] = last
		local i = 1
		while true do
			local least = i
			for child = i * 2, i * 2 + 1 do
				if heap[child] and before(heap[child], heap[least]) then
					least = child
				end
			end
			if least == i then
				break
			end
			heap[i], heap[least] = heap[least], heap[i]
			i = least
		end
	end
	return top
end

function Clock.resume(self: Clock, owner: Owner, thread: thread, ...: any)
	if owner.dead or self.stopped[thread] then
		return
	end
	local ok, problem = coroutine.resume(thread, ...)
	if not ok then
		owner.problem(tostring(problem) .. "\n" .. debug.traceback(thread))
	end
end

function Clock.spawn(self: Clock, owner: Owner, what: any, ...: any): thread
	local thread = if type(what) == "thread" then what else coroutine.create(what)
	self:resume(owner, thread, ...)
	return thread
end

function Clock.plan(self: Clock, owner: Owner, seconds: number, thread: thread, ...: any)
	self.order += 1
	-- never in the same frame: the shortest pause of Roblox is one frame
	push(self.heap, { at = self.now + math.max(seconds, self.frame / 2), order = self.order, owner = owner, thread = thread, args = table.pack(...) })
end

function Clock.defer(self: Clock, owner: Owner, call: (...any) -> (), ...: any)
	table.insert(self.later, { owner = owner, call = call, args = table.pack(...) })
end

-- Runs what was deferred, also what the deferred calls defer again.
function Clock.settle(self: Clock)
	local count = 0
	while #self.later > 0 do
		local list = self.later
		self.later = {}
		for _, item in list do
			count += 1
			if count > 200_000 then
				error("the lab: deferred calls that never end")
			end
			self:spawn(item.owner, item.call, table.unpack(item.args, 1, item.args.n))
		end
	end
end

function Clock.step(self: Clock)
	if os.clock() - self.begun > self.patience then
		error("the lab: this test takes too long, something waits for ever")
	end
	self:settle()
	self.now += self.frame
	local last = self.order
	while self.heap[1] and self.heap[1].at <= self.now + 1e-9 and self.heap[1].order <= last do
		local entry = pop(self.heap)
		self:resume(entry.owner, entry.thread, table.unpack(entry.args, 1, entry.args.n))
		self:settle()
	end
	for _, beat in self.beats do
		beat(self.frame)
	end
	self:settle()
end

function Clock.run(self: Clock, seconds: number)
	local stop = self.now + seconds - 1e-9
	repeat
		self:step()
	until self.now >= stop
end

-- Runs a function that may wait, and the world around it, until the function is done. Gives back what it returned.
function Clock.go(self: Clock, owner: Owner, longest: number, call: () -> ...any): ...any
	local result: any = nil
	local stop = self.now + longest
	self:spawn(owner, function()
		result = table.pack(call())
	end)
	while not result do
		if self.now > stop then
			error(`the lab: still waiting after {longest} seconds of game time`, 2)
		end
		self:step()
	end
	return table.unpack(result, 1, result.n)
end

-- The `task` library of one owner. When the owner is dead, none of its threads runs again.
function Clock.library(self: Clock, owner: Owner)
	local library = {}
	function library.spawn(what: any, ...: any): thread
		return self:spawn(owner, what, ...)
	end
	function library.defer(what: any, ...: any): thread
		local thread = if type(what) == "thread" then what else coroutine.create(what)
		self:defer(owner, function(...: any)
			self:resume(owner, thread, ...)
		end, ...)
		return thread
	end
	function library.delay(seconds: number?, what: any, ...: any): thread
		local thread = if type(what) == "thread" then what else coroutine.create(what)
		self:plan(owner, seconds or 0, thread, ...)
		return thread
	end
	function library.wait(seconds: number?): number
		local from = self.now
		self:plan(owner, seconds or 0, coroutine.running())
		coroutine.yield()
		return self.now - from
	end
	function library.cancel(thread: thread)
		self.stopped[thread] = true
		if coroutine.status(thread) == "suspended" then
			coroutine.close(thread)
		end
	end
	function library.synchronize() end
	function library.desynchronize() end
	return library
end

return Clock
