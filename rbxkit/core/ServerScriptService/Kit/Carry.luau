--!strict
-- @part carry | things with a strap: lift one onto the back, set it down, hand it on, two straps for two people; it is never lost | needs placerules, playerstates
--
--	Carry.start({
--		things = { ["nail-tower"] = { foot = 2.5, pace = 0.75 }, ["bell-tower"] = { foot = 4, pace = 0.6, straps = 2 } },
--		rules = { ways = { road }, beside = 6, water = 0 },            -- PlaceRules; ground and neighbours are filled in here
--		put = function(thing, player, how) end,                         -- how: put, saved (left, fell, in the water)
--		lifted = function(thing, player) end,
--	})
--	Carry.add(model, "nail-tower")                 -- or a model with the tag Carry and the attribute Kind in the world
--	Carry.lift(player)                             -- the nearest thing in front of him; true, or false and a sentence
--	Carry.put(player)                              -- in front of his feet or up to 6 studs beside; true, or false and a sentence
--	Carry.give(player, friend)     Carry.holds(player)     Carry.nearest(player)     Carry.room(player)
--	Carry.busy(thing, 2.5)     if Carry.ready(thing) then shoot() end      -- it leans after a slam; it is ready only when it stands
--
-- Its foot is the lowest point under the pivot of the model. Everybody sees it on the back, because it is joined to his body; his device
-- moves it with him. With two straps it stays on the ground until the second one holds too, and goes down when one lets go.
-- Whoever leaves, falls or walks into the water loses nothing: the thing stands again where he last had good ground under his feet.
-- All devices can read: player attribute Carries (kind), model attributes CarriedBy, Straps (how many are missing), LeansUntil.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local PlaceRules = require("@game/ReplicatedStorage/Kit/PlaceRules")
local PlayerStates = require("./PlayerStates")

export type Kind = { foot: number, pace: number?, straps: number?, back: CFrame?, [string]: any }
export type Thing = {
	id: number, kind: string, model: Model, foot: number, straps: number, holders: { Player }, up: boolean,
	good: CFrame, home: CFrame, till: number, data: { [string]: any },
	spare: Model, parts: { [BasePart]: { collide: boolean, massless: boolean, query: boolean } }, weld: WeldConstraint?,
}
export type Settings = {
	things: any, -- { [string]: Kind }
	rules: any?, -- PlaceRules.Rules without ground and others
	reach: number?, -- studs from his body to the edge of the thing, 5 when missing
	may: ((player: Player, thing: Thing) -> (boolean, string?))?,
	lifted: ((thing: Thing, player: Player) -> ())?,
	put: ((thing: Thing, player: Player?, how: string) -> ())?,
}

local LOOK = 0.25 -- seconds between two looks where a carrier walks
local SLIPS = 9 -- studs from the thing at which a strap slips out of the hand

local Carry = {}
local settings: Settings
local rules: PlaceRules.Rules
local list: { [number]: Thing } = {}
local held: { [Player]: Thing } = {}
local lastId, looked = 0, 0

local function rootOf(player: Player): BasePart?
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	return if humanoid and humanoid.Health > 0 and root and root:IsA("BasePart") then root else nil
end

local function wanted(thing: Thing): Kind
	return settings.things[thing.kind]
end

local function mark(thing: Thing)
	local names = {}
	for _, player in thing.holders do
		table.insert(names, player.Name)
	end
	thing.model:SetAttribute("CarriedBy", if #names > 0 then table.concat(names, ",") else nil)
	thing.model:SetAttribute("Straps", if #names > 0 then thing.straps - #names else nil)
end

-- Remembers how the parts are, and joins them, so that the model hangs together when it is on a back.
local function join(thing: Thing)
	thing.parts = {}
	local model = thing.model
	local first = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true) :: BasePart
	local pivot, box, size = model:GetPivot(), model:GetBoundingBox()
	-- its pivot lies under its foot from now on, wherever the maker of the model had put it
	model.PrimaryPart = first
	first.PivotOffset = first.CFrame:ToObjectSpace(pivot.Rotation + Vector3.new(pivot.X, box.Y - size.Y / 2, pivot.Z))
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			thing.parts[part] = { collide = part.CanCollide, massless = part.Massless, query = part.CanQuery }
			part.Anchored = true
			if part ~= first then
				local weld = Instance.new("WeldConstraint")
				weld.Name, weld.Part0, weld.Part1 = "Joined", first, part
				weld.Parent = part
			end
		end
	end
end

local function loose(thing: Thing, player: Player)
	local at = table.find(thing.holders, player)
	if at then
		table.remove(thing.holders, at)
	end
	held[player] = nil
	player:SetAttribute("Carries", nil)
	PlayerStates.clear(player, "loaded")
end

-- Puts it onto the ground at `frame` and takes it off all backs.
local function settle(thing: Thing, frame: CFrame, how: string, by: Player?)
	for _, player in table.clone(thing.holders) do
		loose(thing, player)
	end
	if thing.weld then
		thing.weld:Destroy()
		thing.weld = nil
	end
	local whole = thing.model.Parent ~= nil
	for part in thing.parts do
		whole = whole and part:IsDescendantOf(thing.model)
	end
	if not whole then
		-- the engine destroys what falls out of the world; a program on the device of a cheater can do that on purpose
		thing.model:Destroy()
		thing.model = thing.spare:Clone()
		join(thing)
	end
	local model = thing.model
	for part, was in thing.parts do
		part.Anchored, part.CanCollide, part.Massless, part.CanQuery = true, was.collide, was.massless, was.query
		part.AssemblyLinearVelocity, part.AssemblyAngularVelocity = Vector3.zero, Vector3.zero
	end
	model:PivotTo(frame)
	model.Parent = workspace
	thing.up, thing.good = false, frame
	mark(thing)
	if settings.put then
		task.spawn(settings.put :: any, thing, by, how)
	end
end

-- On the back of the first one who took a strap.
local function hang(thing: Thing)
	local player = thing.holders[1]
	local root = rootOf(player)
	if not root then
		return
	end
	local model, kind = thing.model, wanted(thing)
	local first = model.PrimaryPart :: BasePart
	local back = kind.back or (CFrame.new(0, -1.2, 0.8 + model:GetExtentsSize().Z / 2) * CFrame.Angles(math.rad(8), 0, 0))
	if thing.weld then
		thing.weld:Destroy()
	end
	for part in thing.parts do
		part.CanCollide, part.Massless, part.CanQuery = false, true, false
	end
	model:PivotTo(root.CFrame * back)
	local weld = Instance.new("WeldConstraint")
	weld.Name, weld.Part0, weld.Part1, weld.Parent = "Strap", root, first, first
	for part in thing.parts do
		part.Anchored = false
	end
	thing.weld, thing.up = weld, true
	for _, one in thing.holders do
		PlayerStates.put(one, "loaded", math.huge, kind.pace or 0.75)
	end
end

-- `model` stands where it stands now. nil when no such kind is known.
function Carry.add(model: Model, kind: string, data: { [string]: any }?): Thing?
	local card = settings.things[kind]
	if not card then
		warn(`[Carry] {model:GetFullName()} has the kind "{kind}", and Carry.start knows no thing of this name`)
		return nil
	end
	for _, thing in list do
		if thing.model == model then
			return thing
		end
	end
	lastId += 1
	model.Archivable = true
	local frame = model:GetPivot()
	if not model:FindFirstChildWhichIsA("BasePart", true) then
		warn(`[Carry] {model:GetFullName()} has no parts`)
		return nil
	end
	local thing: Thing = {
		id = lastId, kind = kind, model = model, foot = card.foot, straps = card.straps or 1, holders = {}, up = false,
		good = frame, home = frame, till = 0, data = data or {}, spare = model, parts = {}, weld = nil,
	}
	list[thing.id] = thing
	model:SetAttribute("Kind", kind)
	model:AddTag("Carry") -- so that the devices find it too
	thing.spare = model:Clone()
	join(thing)
	thing.good, thing.home = model:GetPivot(), model:GetPivot()
	return thing
end

function Carry.remove(thing: Thing)
	for _, player in table.clone(thing.holders) do
		loose(thing, player)
	end
	list[thing.id] = nil
	thing.model:Destroy()
	thing.spare:Destroy()
end

function Carry.all(): { [number]: Thing }
	return list
end

function Carry.holds(player: Player): Thing?
	return held[player]
end

-- Where its foot stands; while it is carried, where the one who carries it stands.
function Carry.place(thing: Thing): Vector3
	local root = if thing.up then rootOf(thing.holders[1]) else nil
	return if root then root.CFrame.Position else thing.good.Position
end

-- The nearest thing he can take hold of, one in front of him before one behind him.
function Carry.nearest(player: Player): Thing?
	local root = rootOf(player)
	if not root or held[player] then
		return nil
	end
	local best: Thing?, least = nil, math.huge
	for _, thing in list do
		local way = (thing.good.Position - root.CFrame.Position) * Vector3.new(1, 0, 1)
		local far = math.max(0, way.Magnitude - thing.foot)
		if not thing.up and far <= (settings.reach or 5) and math.abs(thing.good.Position.Y - root.CFrame.Position.Y) < 8 and #thing.holders < thing.straps then
			local worth = far + (if way.Magnitude > 0.1 and way.Unit:Dot(root.CFrame.LookVector) < 0 then 3 else 0)
			if worth < least then
				best, least = thing, worth
			end
		end
	end
	return best
end

function Carry.lift(player: Player): (boolean, string?)
	if held[player] then
		return false, "Your back is full."
	end
	local thing = Carry.nearest(player)
	if not thing then
		return false, "There is nothing to lift here."
	end
	if settings.may then
		local ok, why = settings.may(player, thing)
		if not ok then
			return false, why or "This is not yours to carry."
		end
	end
	table.insert(thing.holders, player)
	held[player] = thing
	player:SetAttribute("Carries", thing.kind)
	if #thing.holders >= thing.straps then
		hang(thing)
	end
	mark(thing)
	if thing.up and settings.lifted then
		task.spawn(settings.lifted :: any, thing, player)
	end
	return true, nil
end

-- May he set it down here? true and the place, or false and a sentence.
function Carry.room(player: Player, within: number?): (boolean, string?, CFrame?)
	local thing, root = held[player], rootOf(player)
	if not thing or not root then
		return false, "You carry nothing.", nil
	elseif not thing.up then
		return true, nil, thing.good
	end
	local look = root.CFrame.LookVector * Vector3.new(1, 0, 1)
	look = if look.Magnitude > 1e-3 then look.Unit else Vector3.new(0, 0, -1)
	local ok, why, at = PlaceRules.near(rules, root.CFrame.Position + look * (thing.foot + 1.5), thing.foot, within or 6, thing)
	if not ok or not at then
		return false, PlaceRules.say(rules, why), nil
	end
	return true, nil, CFrame.lookAlong(at, look)
end

function Carry.put(player: Player, within: number?): (boolean, string?, Thing?)
	local thing = held[player]
	local ok, why, frame = Carry.room(player, within)
	if not thing or not ok or not frame then
		return false, why, nil
	elseif not thing.up then
		loose(thing, player) -- it never left the ground
		mark(thing)
		return true, nil, thing
	end
	settle(thing, frame, "put", player)
	return true, nil, thing
end

-- From back to back. The other one stands near and has his hands free.
function Carry.give(player: Player, friend: Player): (boolean, string?)
	local thing, from, to = held[player], rootOf(player), rootOf(friend)
	if not thing or not thing.up then
		return false, "You carry nothing."
	elseif not from or not to or friend == player or (from.CFrame.Position - to.CFrame.Position).Magnitude > SLIPS then
		return false, "Nobody stands near enough."
	elseif held[friend] then
		return false, `{friend.DisplayName} has his back full.`
	end
	local at = table.find(thing.holders, player) :: number
	loose(thing, player)
	table.insert(thing.holders, at, friend)
	held[friend] = thing
	friend:SetAttribute("Carries", thing.kind)
	hang(thing)
	mark(thing)
	return true, nil
end

-- Off his back, to the last good place. For a hit, a thief, the end of a round.
function Carry.drop(player: Player)
	local thing = held[player]
	if not thing then
		return
	elseif thing.up then
		settle(thing, thing.good, "saved", player)
	else
		loose(thing, player)
		mark(thing)
	end
end

-- Out of use for a while: it leans after a slam. All devices see until when (Client/CarryLook lets it lean and rise again).
function Carry.busy(thing: Thing, seconds: number)
	local till = workspace:GetServerTimeNow() + seconds
	if till > thing.till then
		thing.till = till
		thing.model:SetAttribute("LeansUntil", till)
	end
end

function Carry.ready(thing: Thing): boolean
	return not thing.up and workspace:GetServerTimeNow() >= thing.till
end

-- Back to where they stood at the beginning, for a new round.
function Carry.home()
	for _, thing in list do
		thing.till = 0
		thing.model:SetAttribute("LeansUntil", nil)
		settle(thing, thing.home, "saved", nil)
	end
end

local function watch()
	local time = os.clock()
	local look = time - looked >= LOOK
	looked = if look then time else looked
	for player, thing in table.clone(held) do
		if held[player] ~= thing then
			continue -- he let go because of another one in this step
		end
		local root = rootOf(player)
		local place = if root then root.CFrame.Position else nil
		if not place or player.Parent ~= Players then
			Carry.drop(player)
		elseif not thing.up or player ~= thing.holders[1] then
			if (place - Carry.place(thing)).Magnitude > SLIPS + thing.foot then
				Carry.drop(player) -- the strap slips; with two straps the other one cannot hold it alone
			end
		elseif not thing.weld or thing.weld.Parent == nil or thing.weld.Part0 ~= root or thing.model.Parent == nil then
			Carry.drop(player)
		elseif place.Y < workspace.FallenPartsDestroyHeight + 40 or place.Y < (rules.water or -math.huge) then
			Carry.drop(player)
		elseif look then
			local height, kind = rules.ground(place)
			if kind == "water" and height and place.Y - height < 4 then
				Carry.drop(player)
			elseif height and place.Y - height < 5 then
				local ok, _, at = PlaceRules.fits(rules, place, thing.foot, thing)
				if ok and at then
					thing.good = CFrame.lookAlong(at, thing.good.LookVector)
				end
			end
		end
	end
end

function Carry.start(given: Settings)
	settings = given
	for kind, card in given.things do
		if type(card.foot) ~= "number" then
			error(`Carry: "{kind}" needs foot, half as wide as the ground it stands on`, 2)
		end
	end
	rules = table.clone(given.rules or {}) :: any
	rules.ground = rules.ground or PlaceRules.look(workspace, function()
		local out: { Instance } = {}
		for _, player in Players:GetPlayers() do
			if player.Character then
				table.insert(out, player.Character)
			end
		end
		for _, thing in list do
			table.insert(out, thing.model)
		end
		return out
	end)
	local more = rules.others :: (() -> { PlaceRules.Other })?
	rules.others = function(): { PlaceRules.Other }
		local others: { PlaceRules.Other } = if more then table.clone(more()) else {}
		for _, thing in list do
			if not thing.up then
				table.insert(others, { who = thing, place = thing.good.Position, foot = thing.foot })
			end
		end
		return others
	end
	local function tagged(model: Instance)
		if model:IsA("Model") and model:IsDescendantOf(workspace) then
			Carry.add(model, tostring(model:GetAttribute("Kind")))
		end
	end
	for _, model in CollectionService:GetTagged("Carry") do
		tagged(model)
	end
	CollectionService:GetInstanceAddedSignal("Carry"):Connect(tagged)
	Players.PlayerRemoving:Connect(function(player)
		Carry.drop(player)
	end)
	RunService.Heartbeat:Connect(watch)
end

-- The rules with ground and neighbours, for whoever wants to ask PlaceRules himself.
function Carry.rules(): PlaceRules.Rules
	return rules
end

return Carry
