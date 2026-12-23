--!strict
-- @part screens/offers | passes and products for Robux, with manners: opened by the player only, real prices, chances before the purchase | needs ui
--
--   Offers.start{ offers = {
--       { id = 1234567, kind = "pass", name = "Second Net", about = "Two casts at once, for ever", icon = "fish", gives = { "Works in every place", "Keeps after a new start" } },
--       { id = 7654321, kind = "product", name = "Harbour Party", about = "Music and lights for all, 10 minutes", icon = "music" },
--   }, owned = function(id) … end }
--
-- Answers: what do I get for my money, for how long, and what does it cost me?
-- Built in, because Roblox demands it or players leave over it:
--   * the price comes from Roblox (GetProductInfoAsync), it differs from player to player; without it the button says "See price";
--   * no window that opens itself, no countdown, no "last chance", at most six offers;
--   * an offer with luck needs `chances` that add up to 100; they are shown first, and it is hidden where the law forbids it.
-- The purchase itself is given by the server (service Purchases) after the receipt, never here.

local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local PolicyService = game:GetService("PolicyService")

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local make = Core.make

local Offers = {}

export type Chance = { name: string, chance: number, icon: string?, rarity: any? }
export type Offer = {
	id: number,
	kind: string, -- "pass" (once, for ever) or "product" (again and again)
	name: string,
	about: string,
	icon: string,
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
		items = sorted, height = if Core.device.small then 33 else 36, gap = if Core.device.small then 4 else 5, name = "List",
		draw = function(row: Chance)
			local color = Core.rarity(row.rarity or 1)
			local card = make("Frame", { Name = row.name, BackgroundColor3 = "card" }, { Core.corner(Core.style.shape.small), Core.stroke("line", 1.5, "Inner") })
			-- the bar uses the root, so that one in a thousand can still be seen
			make("Frame", { Name = "Fill", Size = UDim2.new(math.max(0.012, math.sqrt(row.chance / 100)), 0, 0, 5), AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 0, 1, 0), BackgroundColor3 = color, Parent = card })
			Core.box(nil, nil, { Parent = card }, {
				Core.list("across", 9), Core.pad(0, 10, 4, 10), if row.icon then Basic.icon(row.icon, 22) else nil, Basic.text(row.name, { size = "text", strong = true, width = 190, height = 22 }),
			})
			local number = Basic.text(percent(row.chance), { name = "Chance", voice = "number", size = "text", align = "right", raw = true })
			number.AnchorPoint, number.Position, number.Parent = Vector2.new(1, 0.5), UDim2.new(1, -10, 0.5, -2), card
			return card
		end,
	}).Parent = frame
	return frame
end

function Offers.start(plan: Plan)
	assert(#plan.offers <= 6, "Offers: at most six. A first version needs three: one look, one comfort, one thing for all.")
	local prices: { [number]: string } = {}
	local closed: { [number]: boolean } = {} -- Roblox says: not for sale
	local size = Sizes.of("offers")
	local cover: (States.Cover?) -> () = function() end
	local buttons: { [number]: TextButton } = {}
	local lucky = false -- may this player buy chances? Until Roblox says yes: no
	for _, offer in plan.offers do
		if offer.chances then
			Offers.chances(offer.chances):Destroy() -- finds a wrong sum at the start and not at the first sale
		end
	end

	local function buy(offer: Offer)
		local player = Players.LocalPlayer
		if offer.kind == "pass" then
			MarketplaceService:PromptGamePassPurchase(player, offer.id)
		else
			MarketplaceService:PromptProductPurchase(player, offer.id)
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
						if buttons[offer.id] then
							Core.set(buttons[offer.id], { text = "Not today", enabled = false, why = "This is not for sale at the moment" })
						end
					elseif ok and info and (info.PriceInRobux or 0) > 0 then
						prices[offer.id] = `{ROBUX} {info.PriceInRobux}`
						if buttons[offer.id] then
							Core.set(buttons[offer.id], prices[offer.id])
						end
					end
				end)
			end
		end
	end

	local function askLuck()
		task.spawn(function()
			local ok, policy = pcall(function()
				return PolicyService:GetPolicyInfoForPlayerAsync(Players.LocalPlayer)
			end)
			lucky = ok and policy ~= nil and policy.ArePaidRandomItemsRestricted == false
		end)
	end
	askLuck()

	local function card(offer: Offer): GuiObject
		local owned = plan.owned ~= nil and plan.owned(offer.id)
		local picture = Basic.picture(offer.icon, size.picture, offer.a, offer.b)
		picture.AnchorPoint, picture.Position = Vector2.new(0.5, 0), UDim2.new(0.5, 0, 0, 5)
		local title = Basic.text(offer.name, { name = "ItemName", size = "lead", strong = true, align = "center", height = 22 })
		title.Position, title.Size = UDim2.fromOffset(8, size.name), UDim2.new(1, -16, 0, 22)
		local lines: { GuiObject } = { Basic.text(offer.about, { size = "small", color = "soft", align = "center", height = 32, order = 1 } :: any) }
		for _, gift in offer.gives or {} do
			table.insert(lines, Core.box(nil, 20, { Name = "Perk" }, { Core.list("across", 6), Basic.icon("check", 14, "good", "good"), Basic.text(gift, { size = "small", width = 134, height = 18, least = 9 }) }))
		end
		local words = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(10, size.words), Size = UDim2.new(1, -20, 1, -size.words - 54) }, { Core.list("down", 4, "center"), lines })
		local buyIt: GuiObject
		if owned then
			buyIt = Basic.text("Yours", { size = "lead", strong = true, color = "soft", align = "center", height = 44 })
		else
			local button = Basic.button({ enabled = not closed[offer.id], why = "This is not for sale at the moment", text = if closed[offer.id] then "Not today" elseif offer.chances then "See chances" else prices[offer.id] or "See price", kind = "good", width = 0, height = 46, name = "Buy", press = function()
				if offer.chances then
					Offers.look(offer, prices[offer.id], function()
						buy(offer)
					end)
				else
					buy(offer)
				end
			end })
			if not offer.chances then
				buttons[offer.id] = button
			end
			buyIt = button
		end
		buyIt.AnchorPoint, buyIt.Position, buyIt.Size = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, -9), UDim2.new(1, -18, 0, math.max(46, Core.least()))
		return Basic.card({ name = offer.name, color = Core.rarity(if offer.kind == "pass" then "legend" else "rare"), bay = size.bay, children = { picture, title, words, buyIt } })
	end

	local grid: ScrollingFrame? = nil
	Windows.window({
		name = plan.door or "Offers", title = plan.title or "Support us", icon = "heart", width = size.width, height = size.height,
		opened = function()
			askPrices()
			if grid then
				local list = {}
				for _, offer in plan.offers do
					if not offer.chances or lucky then
						table.insert(list, offer)
					end
				end
				cover(if #list == 0 then { icon = "heart", text = "Nothing is offered here", note = if #plan.offers > 0 then "The rules of your country do not allow these. The whole game works without them." else "The whole game works without paying." } else nil)
				Core.set(grid, list)
			end
		end,
		body = function(body)
			grid = Lists.grid({ items = {}, cell = Vector2.new(size.cell, size.high), gap = 10, draw = card, name = "Offers" })
			grid.Parent = body
			cover = States.cover(body)
		end,
	})
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(_, _, bought)
		if bought and Windows.current() == (plan.door or "Offers") and grid then
			Windows.close()
			Windows.toast("Thank you. It is yours now.", "gain")
		end
	end)
end

-- The table of chances, and only below it the way to buy.
function Offers.look(offer: Offer, price: string?, buy: () -> ())
	Windows.window({
		name = "Chances", title = offer.name, icon = "dice", width = 460, height = 336,
		body = function(body)
			local list = Offers.chances(offer.chances :: { Chance })
			list.Size, list.Parent = UDim2.new(1, 0, 1, -58), body
			Core.box(nil, math.max(48, Core.least()), { Name = "Footer", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = body }, {
				Core.list("across", 12, "center", "center"), Basic.button({ text = "No thanks", kind = "plain", width = 150, press = Windows.back }), Basic.button({ text = price or "See price", kind = "good", width = 150, press = buy }),
			})
		end,
	})
	Windows.asked()
	Windows.open("Chances")
end

return Offers
