-- Two devices: Mia does everything, Leo stands beside and writes down what he sees and when.
local Want = require("@game/ReplicatedStorage/Want")
local character, human = Want.body()
local me = game.Players.LocalPlayer
while not workspace:GetAttribute("Ready") do task.wait() end
local Kit = game.ReplicatedStorage.Kit
local Abilities, Bodies, CarryLook, Controls = require(Kit.Client.Abilities), require(Kit.Bodies), require(Kit.Client.CarryLook), require(Kit.Client.Controls)
local cards, Bell = require("@game/ReplicatedStorage/Cards"), game.ReplicatedStorage:WaitForChild("Bell")
Bodies.start({ walkers = { potling = { size = Vector3.new(2, 3, 2) } } })
CarryLook.start()
local function carries() return me:GetAttribute("Carries") ~= nil end
local why
local mia = me.Name == "Mia"
Abilities.start({ cards = cards, on = { lift = { when = function() return not carries() end }, put = { when = carries }, slam = { when = carries, fail = function(word) why = word end } } })
local seen = {}
local function now() return workspace:GetServerTimeNow() end
Abilities.watch(function(row, mine) table.insert(seen, { what = row.what, id = row.id, who = row.who, mine = mine, at = now(), slams = workspace:GetAttribute("Slams") or 0 }) end)
local function first(what, id, from) for _, one in seen do if one.what == what and one.id == id and one.at >= (from or 0) then return one end end return nil end
local function tower() return workspace:FindFirstChild("Tower") end
local function flat(a, b) return ((a - b) * Vector3.new(1, 0, 1)).Magnitude end

if not mia then
	character:PivotTo(CFrame.new(12, 3, 16)) task.wait(9.2)
	-- Leo saw Mia's slam before it landed
	local sign, go = first("sign", "slam"), first("go", "slam")
	Want.that(sign and go and not sign.mine and sign.who == game.Players.Mia, "the second player sees the slam of the first")
	Want.that(sign and go and go.at - sign.at > 0.25, `he has time to see it: {sign and go and go.at - sign.at}`)
	Want.that(sign and sign.slams == 0, "the sign was there before the blow")
	print(string.format("FACT sign %.3f s before the blow", if sign and go then go.at - sign.at else -1))
	task.wait(22)
	local swing = first("swing", "stick")
	Want.that(swing ~= nil, "he sees her raise the stick")
	local kick = first("sign", "kick")
	Want.that(kick ~= nil and first("go", "kick") ~= nil, "both see the sign of an enemy")
	Want.done() return
end

local wire = require(Kit.AbilityWire).lines()
character:PivotTo(CFrame.new(0, 3, 24)) task.wait(1)
Want.that(not Controls.down("slam"), "no slam without a tower")
Abilities.press("slam") task.wait(0.4) Want.that(first("sign", "slam") == nil, "a hidden button does nothing")
wire.kitAbility:send("slam", true) task.wait(0.6)
Want.that(why == "You carry nothing." and not workspace:GetAttribute("Slams"), `the server refuses a forged one and says why: {why}`)
for _ = 1, 100 do wire.kitAbility:send("slam", true) end task.wait(0.6)
Want.that(not workspace:GetAttribute("Slams") and tower().PrimaryPart.Anchored, "a hundred forged ones change nothing")
task.wait(0.5)
-- lift
character:PivotTo(CFrame.new(0, 3, 21)) task.wait(0.3)
local pressed = now() Abilities.press("lift") task.wait(0.05)
local own = first("sign", "lift") Want.that(own and own.mine and own.at - pressed < 0.05, `his own device answers at once: {own and own.at - pressed}`)
task.wait(0.8) Want.that(carries() and me:GetAttribute("Carries") == "nail", "the tower is on the back")
Want.that(flat(tower():GetPivot().Position, character:GetPivot().Position) < 4.5 and not tower().PrimaryPart.Anchored, "it really is there")
Want.that(human.WalkSpeed < 13, `he walks slower: {human.WalkSpeed}`)
Bell:FireServer("guest")
human:MoveTo(Vector3.new(0, 0, 9)) task.wait(1.6)
Want.that(flat(tower():GetPivot().Position, character:GetPivot().Position) < 5 and character:GetPivot().Position.Z < 13, `it comes along: {character:GetPivot().Position}`)
character:PivotTo(CFrame.new(0, 3, 9)) task.wait(0.4)
Want.that(#Bodies.all() == 1, "a guest walks on the road")
-- slam
Abilities.press("slam") task.wait(0.05) Want.that(first("sign", "slam") ~= nil and not workspace:GetAttribute("Slams"), "the sign comes first")
task.wait(0.8) Want.that(workspace:GetAttribute("Slams") == 1 and workspace:GetAttribute("Hits") == 1, `one slam, one guest: {workspace:GetAttribute("Slams")} {workspace:GetAttribute("Hits")}`)
Want.that(not carries() and tower().PrimaryPart.Anchored, "the tower stands on the ground")
local up = tower():GetPivot().UpVector Want.that(up.Y < 0.9995, `it leans: {up}`)
task.wait(2.6) up = tower():GetPivot().UpVector Want.that(up.Y > 0.9999, `and stands straight again: {up}`)
-- not on the road
local stands = tower():GetPivot().Position Want.that(math.abs(stands.Z) >= 6.9 and math.abs(stands.Y) < 0.05, `beside the road, on the ground: {stands}`)
-- falls: the tower stays
character:PivotTo(CFrame.new(stands + Vector3.new(0, 3, 4))) task.wait(0.3) Abilities.press("lift") task.wait(0.8) Want.that(carries(), "lifted again")
character:PivotTo(CFrame.new(20, 3, 30)) task.wait(0.8) human.Health = 0 task.wait(1)
stands = tower():GetPivot().Position Want.that(tower().PrimaryPart.Anchored and flat(stands, Vector3.new(20, 0, 30)) < 3 and math.abs(stands.Y) < 0.05, `the carrier falls, the tower stands: {stands}`)
character = me.CharacterAdded:Wait() character:WaitForChild("HumanoidRootPart") human = character:WaitForChild("Humanoid") task.wait(1)
Want.that(human.WalkSpeed > 14 and not carries(), "a new body is free")
-- off the edge of the world
character:PivotTo(CFrame.new(stands + Vector3.new(0, 3, 4))) task.wait(0.3) Abilities.press("lift") task.wait(0.8) Want.that(carries(), "lifted by the new body")
character:PivotTo(CFrame.new(30, 3, 40)) task.wait(0.8) character:PivotTo(CFrame.new(200, -465, 0)) task.wait(1.4)
Want.that(tower() and tower().PrimaryPart.Anchored and math.abs(tower():GetPivot().Position.Y) < 0.05 and flat(tower():GetPivot().Position, Vector3.new(30, 0, 40)) < 3, `it comes back from the void: {tower() and tower():GetPivot().Position}`)
if human.Health <= 0 or character.Parent == nil then character = me.CharacterAdded:Wait() end task.wait(2.5)
character = me.Character human = character:WaitForChild("Humanoid")
-- blows and enemies
character:PivotTo(CFrame.new(8, 3, 12)) Bell:FireServer("stick") task.wait(0.8)
game.ReplicatedStorage.Messages.strike:FireServer() task.wait(1) Bell:FireServer("kick") task.wait(2)
Want.that(first("sign", "kick") ~= nil and first("go", "kick") ~= nil, "the sign of an enemy")
Want.done()
