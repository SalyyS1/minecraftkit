--!strict
-- @part start | starts the parts of a game in a written order and stops loudly when one fails | needs
-- The one server script, src/ServerScriptService/Main.server.luau (the one client script looks the same):
--
--	local Start = require("@game/ReplicatedStorage/Kit/Start")
--	local Services = script.Parent.Services
--	Start.run({ Services.Data, Services.Shop, Services.Rounds }, Services)      -- each module has a function start()
--
-- The order is written down on purpose: a part that is missing or broken must be seen at once and not after a week. With
-- the folder as second value, modules that lie in it but not in the list are reported. When all have started, the attribute
-- ServerReady of the Workspace is true; when one failed, ServerProblem holds its name and nothing after it was started.
local RunService = game:GetService("RunService")

local Start = {}

function Start.run(modules: { ModuleScript }, folder: Instance?)
	local side = if RunService:IsServer() then "server" else "device"
	for _, module in if folder then folder:GetChildren() else {} do
		if module:IsA("ModuleScript") and not table.find(modules, module) then
			warn(`[Start] {module.Name} lies in {folder} but is not in the list, so it does not run`)
		end
	end
	for _, module in modules do
		local began = os.clock()
		local late = task.delay(8, function()
			warn(`[Start] {module.Name} has been starting for 8 seconds; start() must not wait for players or stores`)
		end)
		local ok, problem = (xpcall :: any)(function()
			local part = (require :: any)(module)
			local begin = if type(part) == "table" then (part :: any).start else nil
			if type(begin) ~= "function" then
				error("the module has no function start()", 0)
			end
			(begin :: () -> ())()
		end, debug.traceback)
		task.cancel(late)
		if not ok then
			if side == "server" then
				workspace:SetAttribute("ServerProblem", module.Name)
			end
			error(`[Start] {module.Name} did not start, so the {side} stops here: {problem}`, 0)
		elseif os.clock() - began > 1 then
			warn(string.format("[Start] %s took %.1f s", module.Name, os.clock() - began))
		end
	end
	if side == "server" then
		workspace:SetAttribute("ServerReady", true)
	end
end

return Start
