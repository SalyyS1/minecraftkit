--!nonstrict
-- Time that only moves when it is told to: task.wait, task.delay, os.clock and the signals of RunService run on it.
-- Signals are deferred as in new places: a handler runs when the code that caused it has come to its end or to a pause.
local Clock = {}
Clock.__index = Clock

function Clock.new(problem: (string) -> ())
	return setmetatable({ now = 1000, frame = 1 / 60, count = 0, sleeping = {}, later = {}, stopped = setmetatable({}, { __mode = "k" }), problem = problem }, Clock)
end

function Clock:resume(thread, ...)
	if self.stopped[thread] or coroutine.status(thread) ~= "suspended" then
		return
	end
	local ok, err = coroutine.resume(thread, ...)
	if not ok then
		self.problem(tostring(err), debug.traceback(thread))
	end
end

function Clock:spawn(what, ...)
	local thread = if type(what) == "thread" then what else coroutine.create(what)
	self:resume(thread, ...)
	return thread
end

function Clock:defer(what, ...)
	local thread = if type(what) == "thread" then what else coroutine.create(what)
	table.insert(self.later, table.pack(thread, ...))
	return thread
end

function Clock:sleep(seconds, thread, ...)
	self.count += 1
	table.insert(self.sleeping, { at = self.now + math.max(seconds or 0, self.frame / 2), order = self.count, args = table.pack(thread, ...) })
end

function Clock:settle()
	local count = 0
	while #self.later > 0 do
		local list = self.later
		self.later = {}
		for _, args in list do
			count += 1
			if count > 100_000 then
				self.later = {}
				self.problem("Signals call each other without an end.", "")
				return
			end
			self:resume(table.unpack(args, 1, args.n))
		end
	end
end

-- Wakes everybody whose time has come.
function Clock:wake()
	local due = {}
	for i = #self.sleeping, 1, -1 do
		if self.sleeping[i].at <= self.now + 1e-9 then
			table.insert(due, table.remove(self.sleeping, i))
		end
	end
	table.sort(due, function(a, b)
		return if a.at ~= b.at then a.at < b.at else a.order < b.order
	end)
	for _, entry in due do
		self:resume(table.unpack(entry.args, 1, entry.args.n))
		self:settle()
	end
end

function Clock:library()
	local library = {}
	function library.spawn(what, ...)
		return self:spawn(what, ...)
	end
	function library.defer(what, ...)
		return self:defer(what, ...)
	end
	function library.delay(seconds, what, ...)
		local thread = if type(what) == "thread" then what else coroutine.create(what)
		self:sleep(seconds, thread, ...)
		return thread
	end
	function library.wait(seconds)
		local from = self.now
		self:sleep(seconds, coroutine.running())
		coroutine.yield()
		return self.now - from
	end
	function library.cancel(thread)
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
