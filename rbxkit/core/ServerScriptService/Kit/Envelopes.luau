--!strict
-- @part envelopes | two saves change together or not at all, whatever store or server fails; Trade uses it | needs log, playerdata, values
--
--	local answer = Envelopes.swapAsync(ana, ben, { things = { apple = 3 }, money = { coins = 10 } }, { things = { ["i-7"] = 1 }, money = {} })
--	-- "done": swapped.  "void": everything is as before.  "later": the store is silent; it is settled at the next visit.
--
-- Why not simply change both saves and store them? Roblox cannot write two saves in one step. When the server dies in
-- between, or one save fails on purpose, both players own the thing. So: what a player gives leaves the bag and lies in an
-- envelope inside his own save. Only when BOTH stored saves show the envelope, one single record says "done". Whoever opens
-- an envelope later reads that record; if there is none he writes "void". The first answer written is valid for everybody.
-- The records are never deleted: a player may come back after a year. The template needs `trade = false`.
local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local PlayerData = require("./PlayerData")
local Log = require("./Log")

type Data = PlayerData.Data
export type Offer = { things: { [string]: number }, money: { [string]: number } }
export type Answer = "done" | "void"
type Pack = { items: { [string]: any }, money: { [string]: number } }

local PATIENCE = 20 -- seconds for both envelopes to be stored

local Envelopes = {}
local records: any = nil
local studio: { [string]: Answer } = {}

-- Writes `want` when there is no answer yet, and returns the answer that is stored. nil: nobody knows, ask again later.
local function decideAsync(id: string, want: Answer): Answer?
	if RunService:IsStudio() then
		studio[id] = studio[id] or want
		return studio[id]
	end
	for try = 1, 4 do
		local ok, answer = pcall(function()
			return records:UpdateAsync(id, function(old)
				return old or want
			end)
		end)
		if ok and (answer == "done" or answer == "void") then
			return answer
		end
		task.wait(0.5 * 2 ^ try) -- an unclear answer is asked again, never guessed
	end
	return nil
end

-- What the offer means in things, or nil when something of it is not there.
local function pack(data: Data, offer: Offer): Pack?
	local out: Pack = { items = {}, money = {} }
	for key, amount in offer.things do
		local thing = data.items[key]
		if type(thing) == "number" and amount >= 1 and amount % 1 == 0 and amount <= thing then
			out.items[key] = amount
		elseif type(thing) == "table" and amount == 1 then
			out.items[key] = thing
		else
			return nil
		end
	end
	for field, amount in offer.money do
		if type(data[field]) ~= "number" or amount % 1 ~= 0 or amount < 0 or amount > data[field] then
			return nil
		end
		out.money[field] = amount
	end
	return out
end

local function remove(data: Data, out: Pack)
	for key, thing in out.items do
		if type(thing) == "number" and data.items[key] > thing then
			data.items[key] -= thing
		else
			data.items[key] = nil
		end
	end
	for field, amount in out.money do
		data[field] -= amount
	end
end

local function put(data: Data, into: Pack)
	for key, thing in into.items do
		if type(thing) == "number" then
			data.items[key] = (data.items[key] or 0) + thing
		else
			local place = key
			while data.items[place] ~= nil do -- the same id twice: give this one a new name, lose nothing
				place = "i-" .. string.sub(string.gsub(HttpService:GenerateGUID(false), "-", "") :: any, 1, 16)
			end
			data.items[place] = Values.copy(thing)
		end
	end
	for field, amount in into.money do
		data[field] += amount
	end
end

local function settle(player: Player, id: string, answer: Answer): boolean
	return (PlayerData.update(player, function(data)
		local envelope = data.trade
		if envelope and envelope.id == id then
			put(data, if answer == "done" then envelope.into else envelope.out)
			data.trade = false
		end
	end))
end

function Envelopes.swapAsync(a: Player, b: Player, fromA: Offer, fromB: Offer): Answer | "later"
	-- from here to the two envelopes nothing waits
	local dataA, dataB = PlayerData.get(a), PlayerData.get(b)
	if a == b or not dataA or not dataB or dataA.trade or dataB.trade then
		return "void"
	end
	local outA, outB = pack(dataA, fromA), pack(dataB, fromB)
	if not outA or not outB then
		return "void"
	end
	local id = HttpService:GenerateGUID(false)
	local function envelope(player: Player, out: Pack, into: Pack): boolean
		return (PlayerData.update(player, function(data)
			remove(data, out)
			data.trade = Values.copy({ id = id, out = out, into = into })
		end))
	end
	if not envelope(a, outA, outB) then
		return "void"
	elseif not envelope(b, outB, outA) then
		settle(a, id, "void")
		return "void"
	end

	local function holds(saved: Data): boolean
		return type(saved.trade) == "table" and saved.trade.id == id
	end
	local okA: boolean?, okB: boolean? = nil, nil
	task.spawn(function()
		okA = PlayerData.storedAsync(a, holds, PATIENCE)
	end)
	task.spawn(function()
		okB = PlayerData.storedAsync(b, holds, PATIENCE)
	end)
	while okA == nil or okB == nil do
		task.wait()
	end
	local answer = decideAsync(id, if okA and okB then "done" else "void")
	if not answer then
		Log.warn("Envelopes", "the answer of a trade could not be written; it is settled when the players come back")
		task.spawn(Envelopes.openAsync, a)
		task.spawn(Envelopes.openAsync, b)
		return "later"
	end
	settle(a, id, answer)
	settle(b, id, answer)
	return answer
end

-- An envelope that was left behind by an earlier visit. Until the answer is known its things stay "on the way".
function Envelopes.openAsync(player: Player)
	while true do
		local data = PlayerData.get(player)
		local envelope = data and data.trade
		if not envelope then
			return
		end
		local answer = decideAsync(envelope.id, "void")
		if answer and settle(player, envelope.id, answer) then
			return
		end
		task.wait(20)
	end
end

function Envelopes.start(storeName: string?)
	PlayerData.need("trade", false, "Envelopes")
	PlayerData.need("items", {}, "Envelopes")
	if not RunService:IsStudio() then
		records = DataStoreService:GetDataStore(storeName or "Trades")
	end
	PlayerData.onLoaded(function(player)
		Envelopes.openAsync(player)
	end)
end

return Envelopes
