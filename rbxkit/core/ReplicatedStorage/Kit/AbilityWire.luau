--!strict
-- @part abilitywire | the messages of abilities and blows: a wish goes up, signs come down; nobody needs to require this file | needs net
-- A wish carries only which button and whether it is pressed. Who is hit, where and how hard is never in a message of a device.
local Net = require("./Net")

-- One thing to show. what: hold, sign, go, over, off, no, renew, swing. who: a Player, a model, or the number of an enemy in `list`.
export type Row = {
	what: string, who: any, list: string?, id: string, at: number, frame: CFrame?, power: number?, tap: boolean?, why: string?, count: number?,
}

local AbilityWire = {}
AbilityWire.SEEN = 90 -- studs: who is farther away gets no sign

local lines: any = nil
function AbilityWire.lines(): any
	lines = lines or Net.define({
		kitAbility = { from = "client", rate = 14, args = { Net.id(40), Net.flag() } }, -- which one, pressed or let go
		kitSignsWanted = { from = "client", rate = 1, burst = 3 }, -- "I can show signs now"
		kitSign = { from = "server", args = { Net.any() } }, -- a Row
	}, "KitAbilities")
	return lines
end

return AbilityWire
