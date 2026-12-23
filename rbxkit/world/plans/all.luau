--!strict
-- @part world/plans | the list of all ready arrangements for w:compose | needs world/plans/town, world/plans/wild, world/plans/night, world/plans/play, world/plans/square
local All = {}
for _, group in { require("./town"), require("./wild"), require("./night"), require("./play"), require("./square") } :: { any } do
	for id, plan in group do
		All[id] = plan
	end
end
return All
