--!strict
-- The rules of the shop, played without Roblox:  rbx check runs it, or  lune run tests/shop.test
local process = require("@lune/process")
local Goods = require("@game/ReplicatedStorage/Shared/Rules/Goods")
local List = require("@game/ReplicatedStorage/Shared/Content/Goods")

local bad = 0
local function check(name: string, right: boolean, seen: any?)
	if not right then
		bad += 1
		print(`BAD  {name}{if seen == nil then "" else `: {seen}`}`)
	end
end

local seen, before = {}, 0
for _, good in List do
	check("every id once", seen[good.id] == nil, good.id)
	seen[good.id] = true
	check("ids fit into the message", #good.id <= 24 and string.match(good.id, "^[%w_%-]+$") ~= nil, good.id)
	check("cheapest first, and no step larger than four times", good.price > before and (before == 0 or good.price <= before * 4), good.id)
	before = good.price
end

local save = { coins = 100, things = {} :: { [string]: boolean } }
check("a thing can be bought", (Goods.may(save, "boots")) ~= nil)
save.things.boots = true
check("but not twice", (Goods.may(save, "boots")) == nil)
for _, nasty in { "crown", "", 0 / 0, {}, true, -1 } :: { any } do
	check("nonsense is refused", (Goods.may(save, nasty)) == nil, nasty)
end
check("only what he owns works", Goods.powers(save).walk == 24 and Goods.powers(save).jump == nil)
save.things.gone = true
check("a thing that is no longer sold does not disturb", Goods.powers(save).walk == 24)

print(if bad == 0 then "shop: fine" else `shop: {bad} wrong`)
process.exit(if bad == 0 then 0 else 1)
