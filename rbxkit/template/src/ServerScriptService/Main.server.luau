--!strict
-- The one server script. It starts the services in this order and stops loudly when one of them fails: half a game would
-- spoil the saves. A new service: its file into Services, its name into this list.
local Start = require("@game/ReplicatedStorage/Kit/Start")

local Services = (script.Parent :: any).Services
Start.run({ Services.Data, Services.Coins, Services.Light }, Services)
