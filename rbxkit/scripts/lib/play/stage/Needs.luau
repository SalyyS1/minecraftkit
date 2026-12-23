--!strict
-- The wish to go on, counted from what really happened. No mind decides whether it is bored: studies show that minds made of
-- words never walk away by themselves. One number: 100 is delight, 0 is "I have had enough" and ends the visit.
--	local needs = Needs.new({ patience = 70, drain = 0.12, curiosity = 1, temper = 4 })
--	needs:step(seconds, new, "coins", failed, hurt, what)      needs:words()      needs:enough()
local Needs = {}
Needs.__index = Needs

function Needs.new(character: { [string]: any }): any
	local self: any = setmetatable({}, Needs)
	self.will = character.patience or 75
	self.drain = character.drain or 0.12 -- lost per second in which nothing new happens
	self.wonder = character.curiosity or 1 -- what something new gives back
	self.temper = character.temper or 4 -- what a failure costs
	self.quiet, self.fails, self.longest = 0, 0, 0
	self.again, self.joy = {} :: { [string]: number }, {} :: { [string]: number }
	return self
end

-- gain: the name of what he got. The first coin is a joy, the tenth is work.
function Needs:step(seconds: number, new: number, gain: string?, failed: boolean, hurt: boolean, what: string)
	self.quiet += seconds
	self.will -= self.drain * seconds * (if self.quiet > 20 then 2 else 1)
	local joy = 0
	if gain then
		joy = self.joy[gain] or 7
		self.joy[gain] = joy * 0.72
	end
	if new >= 1 or joy > 1.5 then
		self.longest = math.max(self.longest, self.quiet)
		self.quiet = 0
	end
	self.will += math.min(9, new * 1.2) * self.wonder + joy
	if failed then
		self.fails += 1
		local times = (self.again[what] or 0) + 1
		self.again[what] = times
		self.will -= self.temper * math.min(3, times)
	else
		self.fails = math.max(0, self.fails - 1)
	end
	if hurt then
		self.will -= self.temper * 0.5
	end
	self.will = math.clamp(self.will, -20, 100)
end

function Needs:words(): string
	local parts: { string } = {}
	if self.fails >= 3 then
		table.insert(parts, "annoyed, things keep not working")
	end
	if self.quiet > 25 then
		table.insert(parts, `bored, nothing new for {math.floor(self.quiet)} seconds`)
	end
	if self.will < 12 then
		table.insert(parts, "you want to do something else now")
	elseif self.will < 30 then
		table.insert(parts, "your interest is fading")
	elseif #parts == 0 then
		table.insert(parts, if self.will < 70 then "fine" else "keen")
	end
	return table.concat(parts, "; ")
end

function Needs:enough(): boolean
	return self.will <= 0
end

return Needs
