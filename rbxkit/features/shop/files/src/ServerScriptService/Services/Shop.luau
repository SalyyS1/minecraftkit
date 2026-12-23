--!strict
-- Sells what Shared/Content/Goods lists, and gives the body of a player what he has bought.
-- Kit/Shop does the buying: the device of the player sends only an id. Price, money and "does he have it already" are looked
-- up on the server, in one step that either happens completely or not at all.
local Players = game:GetService("Players")

local Goods = require("@game/ReplicatedStorage/Shared/Rules/Goods")
local List = require("@game/ReplicatedStorage/Shared/Content/Goods")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Seller = require("@game/ServerScriptService/Kit/Shop")

local Shop = {}

local function applyGoods(player: Player)
	local save, character = PlayerData.get(player), player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not save or not humanoid or not root then
		return
	end
	local powers = Goods.powers(save)
	if powers.walk then
		humanoid.WalkSpeed = powers.walk
	end
	if powers.jump then
		humanoid.JumpHeight = powers.jump
	end
	if powers.light and not root:FindFirstChild("Lantern") then
		local lamp = Instance.new("PointLight")
		lamp.Name = "Lantern"
		lamp.Color = Color3.fromHex("FFC98A")
		lamp.Brightness = 1.6
		lamp.Range = powers.light
		lamp.Parent = root
	end
end

local function offer(good: List.Good): Seller.Offer
	return {
		price = { coins = good.price },
		most = 1,
		give = function(save: any): ...any
			local found, why = Goods.may(save, good.id)
			if found then
				save.things[good.id] = true
			end
			return found ~= nil, why
		end,
	}
end

-- The answer goes back to the window that asked: true, or false and why.
function Shop.buy(player: Player, id: string): (boolean, string?)
	local ok, say = Seller.buy(player, id)
	local good = Goods.find(id)
	if ok and good then
		applyGoods(player)
		say = `The {good.name} are yours!`
	end
	if ok then
		Messages.notice:send(player, say, "good")
	end
	return ok, say
end

local function onPlayerAdded(player: Player)
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("Humanoid", 10)
		applyGoods(player)
	end)
	applyGoods(player)
end

function Shop.start()
	local offers: { [string]: Seller.Offer } = {}
	for _, good in List do
		offers[good.id] = offer(good)
	end
	Seller.start(offers)
	Messages.buy:listen(Shop.buy)
	Players.PlayerAdded:Connect(onPlayerAdded)
	for _, player in Players:GetPlayers() do
		task.spawn(onPlayerAdded, player)
	end
	PlayerData.onLoaded(applyGoods)
end

return Shop
