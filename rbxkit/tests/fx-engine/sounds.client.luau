local Want = require("@game/ReplicatedStorage/Want")
local character, human = Want.body()
local Sounds = require("@game/ReplicatedStorage/Kit/Client/Sounds")
local Footsteps = require("@game/ReplicatedStorage/Kit/Client/Footsteps")
local List = require("@game/ReplicatedStorage/Kit/Client/Lists/Sounds")
Sounds.start({ coin = { 11111, 22222 }, roar = { ids = { 33333 }, group = "effects", volume = 0.7, far = 200 } })
local n = 0
for name, sound in List.sounds do
	n += 1
	local ok, problem = pcall(function() local h = Sounds.play(name, if n % 2 == 0 then character:GetPivot().Position else nil) if sound.loop then h:stop(0.1) end end)
	Want.that(ok, `{name}: {problem}`)
	if n % 6 == 0 then task.wait(0.1) end
end
task.wait(1.5) Want.that(Sounds.count().voices == 0, `voices come back: {Sounds.count().voices}`)
Want.that(Sounds.has("roar"), "a new sound of the game is known") Want.fails(function() Sounds.play("nothing") end, "There is no sound", "a wrong name is named")
local a, b = Sounds.play("coin"), Sounds.play("coin") Want.that(a.playing and not b.playing, "twice in one picture is one sound")
local fires = {} for i = 1, 12 do local p = Instance.new("Part") p.Anchored = true p.CFrame = CFrame.new(i * 5, 2, 0) p.Parent = workspace fires[i] = { p, Sounds.play("fire", p) } end
task.wait(1.2) Want.that(Sounds.count().voices <= 4, `twelve torches use {Sounds.count().voices} voices`)
for i = 1, 6 do fires[i][1]:Destroy() end for i = 7, 12 do fires[i][2]:stop() end task.wait(1.5) Want.that(Sounds.count().running == 0, "fires end with their torch")
Sounds.music("music-day") Sounds.place("place-island") task.wait(1) Sounds.music("music-evening") task.wait(2)
local c = Sounds.count() Want.that(c.music == "music-evening" and c.place == "place-island" and c.running == 2, "music changes over, the place stays")
Sounds.mute("music", true) Want.that(game:GetService("SoundService").Mixer.music.Volume == 0, "music is muted") Want.fails(function() Sounds.mute("muzik", true) end, "There is no group", "a wrong group is named")
Sounds.music(nil) Sounds.place(nil, 0.3) task.wait(2) Want.that(Sounds.count().running == 0, "silence")
Footsteps.start() task.wait(0.3) table.clear(Sounds.heard) human:MoveTo(Vector3.new(60, 0, 10)) task.wait(5) local steps = table.concat(Sounds.heard, " ")
Want.that(string.find(steps, "step-grass", 1, true) and string.find(steps, "step-stone", 1, true), `steps follow the ground: {steps}`)
Want.done()
