--!strict
-- @part screens/offers | passes and products for Robux, with manners: opened by the player only, real prices, chances before the purchase | needs ui, choice
--
--   Offers.start{ offers = {
--       { id = 1234567, kind = "pass", name = "Second Net", about = "Two casts at once, for ever", icon = "fish", gives = { "Works in every place", "Keeps after a new start" } },
--       { id = 7654321, kind = "product", name = "Harbour Party", about = "Music and lights for all, 10 minutes", icon = "music" },
--   }, owned = function(id) … end }
--
-- Answers: what do I get for my money, for how long, and what does it cost me?
-- Built in, because Roblox demands it or players leave over it:
--   * the price comes from Roblox (GetProductInfoAsync), it differs from player to player; without it the button says "See price";
--   * the button for real money has a colour and a sign of its own, so nobody takes it for coins;
--   * no window that opens itself, no countdown, no "last chance", at most six offers;
--   * an offer with luck needs `chances` that add up to 100; they stand beside the button, and it is hidden where the law forbids it.
-- The purchase itself is given by the server (service Purchases) after the receipt, never here.

local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local PolicyService = game:GetService("PolicyService")

local Basic = require("../Interface/Basic")
local Choice = require("../Interface/Choice")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local Windows = require("../Interface/Windows")

local Offers = {}

export type Chance = { name: string, chance: number, icon: string?, rarity: any? }
export type Offer = {
	id: number,
	kind: string, -- "pass" (once, for ever) or "product" (again and again)
	name: string,
	about: string,
	icon: string?,
	picture: string?,
	model: any?,
	gives: { string }?,
	chances: { Chance }?,
	a: any?,
	b: any?,
}
export type Plan = { title: string?, offers: { Offer }, owned: ((number) -> boolean)?, door: string? }

local ROBUX = utf8.char(0xE002) -- the sign of Robux in the fonts of Roblox

-- Percent with as many places as the smallest chance needs: 0.04 stays 0.04 and does not become 0.
local function percent(value: number): string
	if value >= 10 then
		return (string.format("%.1f %%", value):gsub("%.0 ", " "))
	end
	return (string.format(if value >= 1 then "%.2f %%" else "%.3f %%", value):gsub("(%.%d-)0+ ", "%1 "):gsub("%. ", " "))
end

-- Every result with its chance. The rows must add up to 100: anything else is a mistake that can cost the whole game.
function Offers.chances(rows: { Chance }): Frame
	local sum = 0
	for _, row in rows do
		sum += row.chance
	end
	if math.abs(sum - 100) > 0.01 then
		error(`The chances add up to {sum}, they must be 100. Roblox takes games with wrong chances down.`, 2)
	end
	local sorted = table.clone(rows)
	table.sort(sorted, function(a: Chance, b: Chance): boolean
		return a.chance > b.chance
	end)
	local frame = Core.box(nil, nil, { Name = "Chances" })
	Lists.list({
		items = sorted, height = 27, gap = 0, name = "List",
		draw = function(row: Chance, index: number)
			local line = Core.box(nil, nil, { Name = row.name })
			if index > 1 then
				Layout.hair(line, 0)
			end
			local name = Basic.text(row.name, { name = "What", size = "small", strong = true })
			name.AutomaticSize, name.TextTruncate, name.Size, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.new(1, -66, 1, 0), line
			local number = Basic.text(percent(row.chance), { name = "Chance", voice = "number", size = "small", align = "right", raw = true })
			number.AutomaticSize, number.AnchorPoint, number.Position, number.Size, number.Parent = Enum.AutomaticSize.None, Vector2.new(1, 0), UDim2.fromScale(1, 0), UDim2.new(0, 64, 1, 0), line
			return line
		end,
	}).Parent = frame
	return frame
end

local function buy(offer: Offer)
	local player = Players.LocalPlayer
	if offer.kind == "pass" then
		MarketplaceService:PromptGamePassPurchase(player, offer.id)
	else
		MarketplaceService:PromptProductPurchase(player, offer.id)
	end
end

-- What the right side shows: what one gets, for how long, and the button with the price.
local function detail(offer: Offer, thing: Layout.Thing, price: string?, owned: boolean, closed: boolean): Layout.Detail
	local d: Layout.Detail = { name = offer.name, line = if offer.chances and offer.about == "" then "One of these, by chance:" else offer.about, thing = thing }
	if offer.chances then
		d.inside = function(place)
			local list = Offers.chances(offer.chances :: { Chance })
			list.Position, list.Size, list.Parent = UDim2.fromOffset(0, 4), UDim2.new(1, 0, 1, -4), place
		end
	elseif offer.gives and #offer.gives > 0 then
		d.inside = function(place)
			local column = Core.box(nil, nil, { Name = "Perks", Position = UDim2.fromOffset(0, 10), Parent = place }, { Core.list("down", 6, "start") })
			for _, gift in offer.gives or {} do
				local row = Core.box(nil, 0, { Name = "Perk", AutomaticSize = Enum.AutomaticSize.Y, Parent = column })
				local sign = Basic.icon("check", 15, "text", "text")
				sign.Position, sign.Parent = UDim2.fromOffset(0, 3), row
				Basic.text(gift, { size = "text", wrap = true, lines = 2, props = { Position = UDim2.fromOffset(23, 0), Size = UDim2.new(1, -23, 0, 0) } }).Parent = row
			end
		end
	end
	d.main = if owned
		then { text = "Yours", icon = "check", enabled = false, why = "You own it already", name = "Buy" }
		elseif closed then { text = "Not today", enabled = false, why = "This is not for sale at the moment", name = "Buy" }
		else { text = price or "See price", kind = "robux", name = "Buy", press = function() buy(offer) end }
	return d
end

function Offers.start(plan: Plan)
	assert(#plan.offers <= 6, "Offers: at most six. A first version needs three: one look, one comfort, one thing for all.")
	local prices: { [number]: string } = {}
	local closed: { [number]: boolean } = {} -- Roblox says: not for sale
	local door = plan.door or "Offers"
	local lucky = false -- may this player buy chances? Until Roblox says yes: no
	local control: Choice.Control
	for _, offer in plan.offers do
		if offer.chances then
			Offers.chances(offer.chances):Destroy() -- finds a wrong sum at the start and not at the first sale
		end
	end

	local function askPrices()
		for _, offer in plan.offers do
			if not prices[offer.id] then
				task.spawn(function()
					local kind = if offer.kind == "pass" then Enum.InfoType.GamePass else Enum.InfoType.Product
					local ok, info = pcall(function()
						return MarketplaceService:GetProductInfoAsync(offer.id, kind)
					end)
					if ok and info and info.IsForSale == false then
						closed[offer.id] = true
						control.draw()
					elseif ok and info and (info.PriceInRobux or 0) > 0 then
						prices[offer.id] = `{ROBUX} {info.PriceInRobux}`
						control.draw()
					end
				end)
			end
		end
	end
	task.spawn(function()
		local ok, policy = pcall(function()
			return PolicyService:GetPolicyInfoForPlayerAsync(Players.LocalPlayer)
		end)
		lucky = ok and policy ~= nil and policy.ArePaidRandomItemsRestricted == false
	end)

	local by: { [string]: Offer } = {}
	control = Choice.window({
		name = door, title = plan.title or "Support us", icon = "heart", saved = false, search = false, side = if Sizes.of("offers").side > 0 then Sizes.of("offers").side else 236,
		opened = askPrices,
		things = function()
			local list = {}
			for _, offer in plan.offers do
				if not offer.chances or lucky then
					local thing = table.clone(offer) :: any
					thing.id = tostring(offer.id)
					by[thing.id] = offer
					local owned = plan.owned ~= nil and plan.owned(offer.id)
					thing.state = if owned then { icon = "check", text = "Yours" } elseif closed[offer.id] then { text = "Not today" } else { text = prices[offer.id] or "See price", raw = prices[offer.id] ~= nil }
					thing.note = if offer.kind == "pass" then "For ever" elseif offer.chances then "By chance" else "Once"
					table.insert(list, thing)
				end
			end
			return list
		end,
		detail = function(thing)
			local offer = by[thing.id]
			return detail(offer, thing, prices[offer.id], plan.owned ~= nil and plan.owned(offer.id), closed[offer.id] == true)
		end,
		empty = function()
			return { icon = "heart", text = "Nothing is offered here", note = if #plan.offers > 0 then "The rules of your country do not allow these. The whole game works without them." else "The whole game works without paying." }
		end,
	})
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(_, _, bought)
		if bought and Windows.current() == door then
			control.draw()
			Windows.toast("Thank you. It is yours now.", "good")
		end
	end)
end

-- One offer alone, for example from a chest in the world: the thing at the left, its chances and the price at the right.
function Offers.look(offer: Offer, price: string?, press: () -> ())
	Windows.window({
		name = "Chances", title = offer.name, icon = "dice",
		body = function(body)
			local left, right = Layout.split(body, 272)
			local thing: any = table.clone(offer)
			thing.id = tostring(offer.id)
			local shown = 0
			local function see()
				local unit = right.AbsoluteSize.X / 272
				local side = math.floor(math.min(left.AbsoluteSize.X, left.AbsoluteSize.Y) / math.max(unit, 0.01) * 0.86)
				if side > 40 and math.abs(side - shown) > 2 then
					shown = side
					left:ClearAllChildren()
					Layout.picture(Core.box(side, side, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Parent = left }), thing, 0, 0, side)
				end
			end
			left:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
			task.defer(see)
			local d = detail(offer, thing, price, false, false);
			(d.main :: any).press = press
			d.name = "What is inside"
			Layout.detail(right)(d)
		end,
	})
	Windows.asked()
	Windows.open("Chances")
end

return Offers
