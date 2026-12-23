--!strict
-- @part world/plans | the list of all ready arrangements for w:compose | needs world/plans/town, world/plans/wild, world/plans/night, world/plans/play
local All = {}
for _, group in { require("./town"), require("./wild"), require("./night"), require("./play") } :: { any } do
	for id, plan in group do
		All[id] = plan
	end
end
return All
