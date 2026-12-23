--!strict
-- @part plots | every player gets land of his own, and what he builds there comes back at the next visit | needs log, playerdata, plotrules, touch, values
-- The world has flat parts with the tag Plot, one for every player on a full server. The template needs `land = {}`.
--
--	Plots.start({
--		things = THINGS, grid = 4, most = 300,                             -- see PlotRules
--		make = function(id) return ServerStorage.Things[id]:Clone() end,    -- a Model, its pivot in the middle of its foot
--		claimed = function(player, floor) end,                              -- his land is ready, his things stand
--	})
--	Messages.place:listen(function(player, id, x, z, turn)                -- place = { from = "client", rate = 6, args = { Net.id(24), Net.whole(1, 200), Net.whole(1, 200), Net.whole(0, 3) } }
--		local ok, say = Plots.place(player, { id = id, x = x, z = z, turn = turn }, function(data)
--			return Inventory.take(data, id, 1), "You have none left."        -- pays and places in one step
--		end)
--	end)
--	Plots.remove(player, key, function(data, spot) Inventory.add(data, spot.id, 1) end)
--
-- A floor has the attributes Owner (UserId) and OwnerName, a player has Plot. Everybody may look, only the owner changes.
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local PlotRules = require("@game/ReplicatedStorage/Kit/PlotRules")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Log = require("./Log")
local PlayerData = require("./PlayerData")
local Touch = require("./Touch")

type Data = PlayerData.Data
export type Settings = {
	things: any, -- { [string]: PlotRules.Thing }
	grid: number?, -- studs of one square, 4 when missing
	most: number?, -- things on one plot, 300 when missing
	near: number?, -- studs from the land at which one may still build, 40 when missing
	make: (id: string) -> PVInstance,
	claimed: ((player: Player, floor: BasePart) -> ())?,
	built: ((player: Player, key: string, model: PVInstance) -> ())?, -- a thing stands now: give it its work
}
type Plot = { floor: BasePart, folder: Folder, player: Player, models: { [string]: PVInstance } }

local Plots = {}
local settings: Settings
local plots: { [Player]: Plot } = {}
local taken: { [BasePart]: boolean } = {}

local function grid(): number
	return settings.grid or 4
end

local function squares(floor: BasePart): { number }
	return { floor.Size.X // grid(), floor.Size.Z // grid() }
end

local function stand(plot: Plot, key: string, spot: PlotRules.Spot)
	local thing = settings.things[spot.id]
	if not thing then
		return -- a thing this version does not know: it stays in the save
	end
	local ok, model = pcall(settings.make, spot.id)
	if not ok or not model then
		return Log.warn("Plots", `"{spot.id}" could not be made: {model}`)
	end
	model:SetAttribute("Key", key)
	model:PivotTo(PlotRules.frame(plot.floor.CFrame, plot.floor.Size, grid(), spot, thing))
	model.Parent = plot.folder
	plot.models[key] = model
	if settings.built then
		task.spawn(settings.built, plot.player, key, model)
	end
end

local function free(): BasePart?
	local list: { BasePart } = {}
	for _, part in CollectionService:GetTagged("Plot") do
		if part:IsA("BasePart") and part:IsDescendantOf(workspace) and not taken[part] then
			table.insert(list, part)
		end
	end
	table.sort(list, function(a: BasePart, b: BasePart) -- beside the others first: an empty street looks dead
		return (tonumber(a:GetAttribute("Order")) or 0) < (tonumber(b:GetAttribute("Order")) or 0)
	end)
	return list[1]
end

local function claimAsync(player: Player, data: Data)
	local floor = free()
	if not floor or plots[player] then
		return Log.fail("Plots", `no plot is left for a player; the world needs as many parts with the tag Plot as MaxPlayers`)
	end
	taken[floor] = true
	local folder = Instance.new("Folder")
	folder.Name = "Built"
	local plot: Plot = { floor = floor, folder = folder, player = player, models = {} }
	plots[player] = plot
	floor:SetAttribute("Owner", player.UserId)
	floor:SetAttribute("OwnerName", player.DisplayName)
	player:SetAttribute("Plot", floor:GetAttribute("Order"))
	folder.Parent = floor
	local since = os.clock()
	for key, spot in table.clone(data.land) do
		if plots[player] ~= plot then
			return -- he left while it was being built
		end
		stand(plot, key, spot)
		if os.clock() - since > 0.003 then -- a large house in slices, so that nobody stutters
			task.wait()
			since = os.clock()
		end
	end
	if settings.claimed and plots[player] == plot then
		settings.claimed(player, floor)
	end
end

local function leave(player: Player)
	local plot = plots[player]
	if plot then
		plots[player] = nil
		plot.folder:Destroy()
		plot.floor:SetAttribute("Owner", nil)
		plot.floor:SetAttribute("OwnerName", nil)
		taken[plot.floor] = nil
	end
end

function Plots.floor(player: Player): BasePart?
	return if plots[player] then plots[player].floor else nil
end

-- Whose land is it at this place? For "only friends may enter" or for damage.
function Plots.owner(place: Vector3): Player?
	for player, plot in plots do
		local at = plot.floor.CFrame:PointToObjectSpace(place)
		if math.abs(at.X) <= plot.floor.Size.X / 2 and math.abs(at.Z) <= plot.floor.Size.Z / 2 then
			return player
		end
	end
	return nil
end

local function ready(player: Player): (Plot?, string?)
	local plot, place = plots[player], Touch.where(player)
	if not plot then
		return nil, "Your land is not ready yet."
	elseif not place or Touch.distance(plot.floor, place) > (settings.near or 40) then
		return nil, "Go to your land first."
	end
	return plot, nil
end

-- Places a thing. `pay(data)` runs in the same step; `return false, "why"` stops everything. Gives back the key of the thing.
function Plots.place(player: Player, spot: PlotRules.Spot, pay: ((data: Data) -> ...any)?): (boolean, string)
	local plot, why = ready(player)
	if not plot then
		return false, why or ""
	end
	local key = string.sub(string.gsub(HttpService:GenerateGUID(false), "-", "") :: any, 1, 10)
	local clean = { id = spot.id, x = spot.x, z = spot.z, turn = spot.turn } -- nothing else of the message gets into a save
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local fits, wrong = PlotRules.fits(settings.things, data.land, squares(plot.floor), clean, settings.most or 300)
		if not fits then
			return false, wrong
		elseif pay then
			local paid, missing = pay(data)
			if paid == false then
				return false, missing or "You cannot pay for this."
			end
		end
		data.land[key] = clean
		return true, nil
	end)
	if not ok then
		return false, tostring(say)
	end
	stand(plot, key, clean)
	return true, key
end

function Plots.move(player: Player, key: string, x: number, z: number, turn: number): (boolean, string?)
	local plot, why = ready(player)
	if not plot then
		return false, why
	end
	local moved: PlotRules.Spot? = nil
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local spot = data.land[key]
		if not spot then
			return false, "This is not here any more."
		end
		local new = { id = spot.id, x = x, z = z, turn = turn }
		local fits, wrong = PlotRules.fits(settings.things, data.land, squares(plot.floor), new, settings.most or 300, key)
		if not fits then
			return false, wrong
		end
		data.land[key], moved = new, new
		return true, nil
	end)
	local model = plot.models[key]
	if ok and moved and model then
		local thing = settings.things[(moved :: PlotRules.Spot).id]
		model:PivotTo(PlotRules.frame(plot.floor.CFrame, plot.floor.Size, grid(), moved :: PlotRules.Spot, thing))
	end
	return ok, say
end

-- Takes a thing away. `back(data, spot)` gives something for it in the same step; when that fails the thing stays.
function Plots.remove(player: Player, key: string, back: ((data: Data, spot: PlotRules.Spot) -> ...any)?): (boolean, string?)
	local plot, why = ready(player)
	if not plot then
		return false, why
	end
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local spot = data.land[key]
		if not spot then
			return false, "This is not here any more."
		elseif back then
			local fine, wrong = back(data, spot)
			if fine == false then
				return false, wrong or "Your bag is full."
			end
		end
		data.land[key] = nil
		return true, nil
	end)
	if ok and plot.models[key] then
		plot.models[key]:Destroy()
		plot.models[key] = nil
	end
	return ok, say
end

function Plots.start(given: Settings)
	Values.expect(given.things, { cells = { 1, 1 } }, "Plots")
	settings = given
	PlayerData.need("land", {}, "Plots")
	PlayerData.onLoaded(claimAsync)
	Players.PlayerRemoving:Connect(leave)
end

return Plots
