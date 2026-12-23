--!strict
-- The window of the shop. It opens with the button, or at a stall (tag "Shop") by the usual prompt.
local CollectionService = game:GetService("CollectionService")

local Config = require("@game/ReplicatedStorage/Shared/Config/Shop")
local List = require("@game/ReplicatedStorage/Shared/Content/Goods")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")
local Window = require("@game/ReplicatedStorage/Kit/Client/Screens/Shop")

local Shop = {}

-- A stall gets its prompt here, so whoever puts one into the world needs no code.
local function add(stall: Instance)
	local holder = if stall:IsA("Model") then stall.PrimaryPart or stall:FindFirstChildWhichIsA("BasePart", true) else stall
	if not holder or holder:FindFirstChild("ShopPrompt") then
		return
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "ShopPrompt"
	prompt.ActionText = "Look"
	prompt.ObjectText = Config.title
	prompt.HoldDuration = 0
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = Config.near
	prompt.Triggered:Connect(function()
		UI.open("Shop")
	end)
	prompt.Parent = holder
end

function Shop.start()
	Window.start({
		title = Config.title,
		money = { key = "coins", icon = "coin" },
		goods = List :: any,
		owned = function(id: string): boolean
			return (MyData.get("things") or {})[id] == true
		end,
		buy = function(id: string): ...any
			return Messages.buy:askAsync(id)
		end,
	})
	MyData.watch("things", function()
		Window.refresh()
	end)
	for _, stall in CollectionService:GetTagged("Shop") do
		add(stall)
	end
	CollectionService:GetInstanceAddedSignal("Shop"):Connect(add)
end

return Shop
