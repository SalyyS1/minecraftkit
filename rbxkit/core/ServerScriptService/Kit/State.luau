--!strict
-- @part state | the board on the wall: what everybody may see lies in attributes under ReplicatedStorage.State | needs
--
--	local round = State.of("Round")                    -- a Folder; the round module writes Phase and EndsAt there
--	round:SetAttribute("Phase", "Playing")
--	-- on a device: ReplicatedStorage:WaitForChild("State"):WaitForChild("Round"):GetAttribute("Phase")
--
-- Attributes reach every device by themselves, also those that join later, so nobody has to send anything again.
-- Never put a secret here (hidden roles, codes, the next wave): every device can read all of it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local State = {}

local function folder(parent: Instance, name: string): Folder
	local found = parent:FindFirstChild(name)
	if found and found:IsA("Folder") then
		return found
	end
	local made = Instance.new("Folder")
	made.Name = name
	made.Parent = parent
	return made
end

function State.of(name: string): Folder
	return folder(folder(ReplicatedStorage, "State"), name)
end

return State
