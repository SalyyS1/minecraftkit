--!strict
-- @part inventory | the bag of a player: stacks of equal things and single things with an own id and values | needs playerdata, values
-- All functions take the data of a save and belong inside PlayerData.update, so a full bag changes nothing.
--
--	Inventory.start({                                              -- Shared/Content/Items.luau, read by both sides
--		apple = { name = "Apple", stack = 99 },
--		sword = { name = "Sword" },                                -- without `stack`: every sword is a thing of its own
--	}, { room = 40 })
--	PlayerData.update(player, function(data)
--		if not Inventory.add(data, "apple", 3) then return false, "Your bag is full." end
--		local id = Inventory.add(data, "sword", 1, { level = 2 })  -- "i-3f9a1c2b7d4e", made here, never used again
--		return Inventory.take(data, id)                            -- true, or false when it is not there
--	end)
--
-- The save holds one table: items = { apple = 12, ["i-3f9a1c2b7d4e"] = { kind = "sword", level = 2 } }.
-- A kind the game does not know today is kept as it is: a missing file for one day must not cost anybody his things.
local HttpService = game:GetService("HttpService")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
export type Kind = { name: string, stack: number?, trade: boolean? }

local Inventory = {}
local kinds: { [string]: Kind } = {}
local places = 40

local function newId(): string
	return "i-" .. string.sub(string.gsub(HttpService:GenerateGUID(false), "-", "") :: any, 1, 16)
end

function Inventory.kind(key: string, thing: any): Kind?
	return kinds[if type(thing) == "table" then thing.kind else key]
end

-- Places in use: a stack of up to `stack` pieces takes one, a single thing takes one.
function Inventory.used(data: Data): number
	local used = 0
	for key, thing in data.items do
		local kind = kinds[key]
		used += if type(thing) == "number" then math.ceil(thing / (if kind and kind.stack then kind.stack else 1)) else 1
	end
	return used
end

function Inventory.count(data: Data, key: string): number
	local thing = data.items[key]
	if type(thing) == "number" then
		return thing
	end
	local count = 0
	for _, other in data.items do
		if type(other) == "table" and other.kind == key then
			count += 1
		end
	end
	return if type(thing) == "table" then 1 else count
end

-- Would that fit? `amount` pieces of a kind.
function Inventory.fits(data: Data, name: string, amount: number): boolean
	local kind = kinds[name]
	if not kind then
		return false
	end
	local before = data.items[name]
	local more = amount
	if kind.stack then
		local have = if type(before) == "number" then before else 0
		more = math.ceil((have + amount) / kind.stack) - math.ceil(have / kind.stack)
	end
	return Inventory.used(data) + more <= places
end

-- true for stacks, the new id for a single thing, false when the bag is full.
function Inventory.add(data: Data, name: string, amount: number?, values: { [string]: any }?): boolean | string
	local kind, pieces = kinds[name], amount or 1
	if not kind then
		error(`Inventory knows no kind "{name}"`, 2)
	elseif pieces % 1 ~= 0 or pieces < 1 or pieces == math.huge then
		error(`Inventory.add: {pieces} pieces of "{name}"`, 2)
	elseif not Inventory.fits(data, name, pieces) then
		return false
	elseif kind.stack then
		data.items[name] = (data.items[name] or 0) + pieces
		return true
	end
	local id = ""
	for _ = 1, pieces do
		id = newId()
		local thing: { [string]: any } = { kind = name }
		for field, value in values or {} do
			thing[field] = value
		end
		data.items[id] = thing
	end
	return id
end

-- `key` is the name of a stack or the id of one single thing. Takes all of it or nothing.
function Inventory.take(data: Data, key: string, amount: number?): boolean
	local thing, pieces = data.items[key], amount or 1
	if thing == nil or pieces % 1 ~= 0 or pieces < 1 then
		return false
	elseif type(thing) == "table" then
		if pieces ~= 1 then
			return false
		end
		data.items[key] = nil
		return true
	elseif thing < pieces then
		return false
	end
	data.items[key] = if thing == pieces then nil else thing - pieces
	return true
end

function Inventory.places(): number
	return places
end

function Inventory.start(given: any, options: { room: number? }?)
	Values.expect(given, { name = "Apple" }, "Inventory")
	for name in given do
		if string.sub(name, 1, 2) == "i-" then
			error(`Inventory: the kind "{name}" must not begin like an id (i-)`)
		end
	end
	kinds = given
	places = (options and options.room) or places
	PlayerData.need("items", {}, "Inventory")
end

return Inventory
