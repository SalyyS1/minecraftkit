--!strict
-- @part figures | life for characters: people who greet, look and talk, pets that follow their owner, walkers and enemies on a way | needs clock, comfort, creatures, effects, feel, motion, sounds, sums
--
--	Figures.start()                                        -- every model with the tag Npc breathes, looks at players and greets once
--	Figures.npc(model, { lines = { "Fresh fish!", "Buy a rod?" } })       -- says one line when somebody comes near
--	Figures.say(model, "Watch out!", 3)                    -- a bubble over the head, letter by letter, with gestures
--	Figures.stroll(model, { a, b, c }, { speed = 6 })      -- walks a round; from the server clock, so all players see the same
--	Figures.march(model, points, began, 9, done)           -- once along a way: enemies of a tower defence, animals, a parade
--	Figures.pets()                                         -- draws the pets of all players: the server sets the attribute Pets = "cat,slime"
--	Figures.pet("dragon", player)                          -- one pet by hand; Figures.make("slime", { main = red }) only the model
--	Figures.make("potling")                                -- a creature of Kit/Creatures, for enemies and pets that only this device draws
--
-- People and creatures that everybody sees come from the server: Kit/People puts them at the marks of the world, and
-- Figures.start() gives them life. For walkers and pets the server keeps numbers and names only. Every device draws and moves the figures itself, without physics and without uploads.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Comfort = require("./Comfort")
local Creatures = require("../Creatures")
local Effects = require("./Effects")
local Feel = require("./Feel")
local List = require("./Lists/Figures")
local Motion = require("./Motion")
local Sounds = require("./Sounds")
local Sums = require("./Sums")

export type NpcOptions = { lines: { string }?, near: number?, idle: string?, greet: string?, talk: (() -> ())? }
export type Pet = { name: string, model: Model, happy: (self: Pet) -> (), leave: (self: Pet) -> () }

local Figures = {}

local LETTERS = 35 -- per second, as in the official dialog sample
local NEAR = 14 -- studs at which a person looks up and greets

----------------------------------------------------------------------------------------------- building from shapes

local NAMED = { black = Color3.fromHex("#241C22"), white = Color3.new(1, 1, 1), pink = Color3.fromHex("#FF9FB0") } :: { [string]: Color3 }
local folder: Folder

local function home(): Folder
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Figures"
		folder.Parent = Workspace
	end
	return folder
end

-- The model of a figure of the list. colours = other colours for main, light, dark, accent; size = 1 for about 2.3 studs.
-- A creature of Kit/Creatures has its own size and its own colours.
function Figures.make(name: string, colours: { [string]: Color3 }?, size: number?): Model
	local figure = List[name]
	if not figure and Creatures.has(name) then
		return Creatures.make(name, { size = size, name = name })
	elseif not figure then
		local names = Creatures.names()
		for one in List do
			table.insert(names, one)
		end
		table.sort(names)
		error(`There is no figure "{name}": {table.concat(names, ", ")}`, 2)
	end
	local k = size or 1
	local model = Instance.new("Model")
	model.Name = name
	for _, shape in figure.shapes do
		local form, x, y, z = shape[1], shape[3], shape[4], shape[5]
		local title: string = shape[13]
		local twice = string.sub(title, -1) == "+"
		for _, side in if twice then { 1, -1 } else { 1 } do
			local part = Instance.new("Part")
			part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = true, false, false, false, form ~= "egg" or shape[6] > 0.6
			part.Material = Enum.Material.SmoothPlastic
			part.Name = if twice then string.sub(title, 1, -2) else title
			part.Size = Vector3.new(shape[6], shape[7], shape[8]) * k
			part.Color = (colours and colours[shape[12]]) or NAMED[shape[12]] or Color3.fromHex(figure.colours[shape[12]])
			part.CFrame = CFrame.new(Vector3.new(x * side, y, z) * k) * CFrame.Angles(0, math.rad(shape[10] * side), 0) * CFrame.Angles(math.rad(shape[9]), 0, 0) * CFrame.Angles(0, 0, math.rad(shape[11] * side))
			if form == "egg" then
				local round = Instance.new("SpecialMesh")
				round.MeshType, round.Parent = Enum.MeshType.Sphere, part
			elseif form == "tube" then
				part.Shape = Enum.PartType.Cylinder
			elseif form == "cone" then -- a pyramid of four corner wedges
				for q = 0, 3 do
					local corner = Instance.new("Part")
					corner.Shape = Enum.PartType.CornerWedge
					corner.Anchored, corner.CanCollide, corner.CanQuery, corner.CanTouch, corner.CastShadow = true, false, false, false, false
					corner.Material, corner.Name, corner.Color = Enum.Material.SmoothPlastic, part.Name, part.Color
					local w, h, d = shape[6] * k / 2, shape[7] * k, shape[8] * k / 2
					corner.Size = if q % 2 == 1 then Vector3.new(d, h, w) else Vector3.new(w, h, d)
					corner.CFrame = part.CFrame * CFrame.Angles(0, q * math.pi / 2, 0) * CFrame.new(-corner.Size.X / 2, 0, corner.Size.Z / 2)
					corner.Parent = model
				end
				part:Destroy()
				continue
			end
			part.Parent = model
			if part.Name == "Body" and not model.PrimaryPart then
				model.PrimaryPart = part
				part.PivotOffset = part.CFrame:Inverse() -- the pivot stands at the feet and looks to -Z, as Bodies and PivotTo expect it
			end
		end
	end
	model:SetAttribute("Figure", name)
	return model
end

----------------------------------------------------------------------------------------------- talking

local bubbles: { [Instance]: { gui: BillboardGui, leave: () -> () } } = {}

local function top(model: Model): (Instance, number)
	local head = model:FindFirstChild("Head", true)
	if head and head:IsA("BasePart") then
		return head, head.Size.Y / 2 + 1.6
	end
	local _, size = model:GetBoundingBox()
	return (model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)) :: Instance, size.Y / 2 + 1
end

-- A bubble over the head. Short: at most two lines of about 24 letters, people read it while running past.
function Figures.say(model: Model, words: string, seconds: number?, over: (() -> ())?)
	local before = bubbles[model]
	if before then
		before.leave()
	end
	local at, high = top(model)
	local gui, box, round, line, pad, label = Instance.new("BillboardGui"), Instance.new("Frame"), Instance.new("UICorner"), Instance.new("UIStroke"), Instance.new("UIPadding"), Instance.new("TextLabel")
	gui.Name, gui.Size, gui.StudsOffsetWorldSpace, gui.LightInfluence, gui.MaxDistance = "SpeechBubble", UDim2.fromOffset(250, 90), Vector3.new(0, high, 0), 0, 60
	gui.Adornee, gui.ResetOnSpawn = at :: any, false
	box.AnchorPoint, box.Position, box.Size, box.AutomaticSize, box.BackgroundColor3 = Vector2.new(0.5, 1), UDim2.fromScale(0.5, 1), UDim2.fromOffset(0, 0), Enum.AutomaticSize.XY, Color3.fromHex("#FFFCF4")
	round.CornerRadius, round.Parent = UDim.new(0, 14), box
	line.Thickness, line.Color, line.Parent = 2.5, Color3.fromHex("#3A2E28"), box
	pad.PaddingLeft, pad.PaddingRight, pad.PaddingTop, pad.PaddingBottom, pad.Parent = UDim.new(0, 14), UDim.new(0, 14), UDim.new(0, 8), UDim.new(0, 9), box
	label.BackgroundTransparency, label.AutomaticSize, label.TextWrapped, label.TextSize = 1, Enum.AutomaticSize.XY, true, 20
	label.TextColor3, label.FontFace, label.Text, label.MaxVisibleGraphemes = Color3.fromHex("#3A2E28"), Feel.font, words, 0
	local most = Instance.new("UISizeConstraint")
	most.MaxSize, most.Parent = Vector2.new(214, 120), label
	label.Parent, box.Parent, gui.Parent = box, gui, Players.LocalPlayer:WaitForChild("PlayerGui")
	local body = Motion.on(model)
	body:hold("talk", true)
	Feel.pop(box, 0.12)
	local began, letters, sung = Clock.real, utf8.len(words) or #words, 0
	local stay = letters / LETTERS + (seconds or math.clamp(letters / 12, 2.4, 6))
	local leave: () -> ()
	local done = false
	local stop = Clock.each(function()
		local t = Clock.real - began
		local shown = math.min(letters, math.floor(t * LETTERS))
		if shown > label.MaxVisibleGraphemes then
			label.MaxVisibleGraphemes = shown
			if shown - sung >= 3 then
				sung = shown
				Sounds.play("type", at, { speed = 0.92 + 0.16 * ((#model.Name * 7) % 5) / 4 }) -- everybody has a voice of his own
			end
		end
		if shown >= letters then
			body:hold("talk", false)
		end
		if t > stay or not model:IsDescendantOf(Workspace) then
			leave()
		end
	end, 14)
	leave = function()
		if done then
			return
		end
		done = true
		stop()
		body:hold("talk", false)
		gui:Destroy()
		bubbles[model] = nil
		if over then
			task.spawn(over)
		end
	end
	bubbles[model] = { gui = gui, leave = leave }
end

----------------------------------------------------------------------------------------------- people of the world

type Person = { model: Model, options: NpcOptions, met: boolean, near: boolean, line: number, last: number, gestures: { AnimationTrack }?, gesture: number, habit: number, held: string? }
local people: { [Model]: Person } = {}
local peopleRun = false

local function nearest(at: Vector3): (Player?, number)
	local best, far = nil, math.huge
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local d = if character then (character:GetPivot().Position - at).Magnitude else math.huge
		if d < far then
			best, far = player, d
		end
	end
	return best, far
end

-- People from Kit/People bring numbers of Roblox's own animations: Idle for standing, Hold for a raised arm, Gestures for now and then.
-- When Roblox does not deliver them, the motions of the kit take over.
local function perform(model: Model, body: Motion.Body): { AnimationTrack }
	local animator = body.rig.animator :: Animator
	local function load(id: string, priority: Enum.AnimationPriority, looped: boolean): AnimationTrack?
		local animation = Instance.new("Animation")
		animation.AnimationId = "rbxassetid://" .. id
		local ok, track = pcall(animator.LoadAnimation, animator, animation)
		if not ok then
			return nil
		end
		track.Priority, track.Looped = priority, looped
		return track
	end
	local quiet = load(tostring(model:GetAttribute("Idle")), Enum.AnimationPriority.Idle, true)
	if quiet then
		quiet:Play(0.3, 1, 0.9 + math.random() * 0.2) -- not everybody in step
		body.playing = "idle"
	end
	local hold = model:GetAttribute("Hold")
	local arm = hold and load(tostring(hold), Enum.AnimationPriority.Movement, true)
	if arm then
		arm:Play(0.3)
	end
	task.delay(4, function()
		if model.Parent and (not quiet or quiet.Length == 0) then
			if quiet then
				quiet:Stop(0)
			end
			body:play("idle")
			if arm then
				body:hold("hold", true)
			end
		end
	end)
	local gestures = {}
	for id in string.gmatch(tostring(model:GetAttribute("Gestures") or ""), "%d+") do
		local one = load(id, Enum.AnimationPriority.Action, false)
		if one then
			table.insert(gestures, one)
		end
	end
	return gestures
end

-- What one sees of the story of somebody: the cat that plays parcel when nobody is there, the crab that shuts its lid. A habit is a
-- pose of the creature or a motion of the kit.
local CLOSE, AWAY = 8, 26 -- studs
local function habit(person: Person, body: Motion.Body, far: number)
	local model = person.model
	local poses = body.rig.creature
	local near, alone, often = model:GetAttribute("HabitNear"), model:GetAttribute("HabitAlone"), model:GetAttribute("HabitOften")
	if poses then
		local wish: string? = if near and far < CLOSE and not bubbles[model] then near :: string elseif alone and far > AWAY then alone :: string else nil
		if wish ~= person.held then
			if person.held then
				body:hold(person.held, false)
			end
			if wish then
				body:hold(wish, true)
			end
			person.held = wish
		end
		if wish then
			return
		end
	end
	local every = tonumber(model:GetAttribute("HabitEvery")) or 12
	local what: any = often or (if not poses and near and far < CLOSE then near else nil)
	if what and Clock.real > person.habit and far < 60 and not bubbles[model] then
		person.habit = Clock.real + every * (0.8 + math.random() * 0.4)
		if poses or Motion.loops(what) then
			body:hold(what, true)
			task.delay(if poses then 1.4 else 3, body.hold, body, what, false)
		elseif Motion.has(what) then
			body:play(what)
		end
	end
end

local function watchPeople()
	for model, person in people do
		if not model:IsDescendantOf(Workspace) then
			if model.Parent == nil then
				people[model] = nil
			end
			continue
		end
		local ok, body = pcall(Motion.on, model)
		if not ok then
			continue -- not all parts are here yet
		end
		local at = model:GetPivot().Position
		if body.playing == "" then
			local idle: any = person.options.idle or model:GetAttribute("Idle")
			if idle and tonumber(idle) and body.rig.animator then
				person.gestures = perform(model, body)
				continue
			end
			body:play((if idle and Motion.has(idle) then idle else nil) or (if model:FindFirstChild("Torso", true) or model:FindFirstChildOfClass("Humanoid") then "idle" else "breathe"))
		end
		local player, far = nearest(at)
		habit(person, body, far)
		local reach = person.options.near or NEAR
		local mine = player == Players.LocalPlayer
		if far <= reach then
			body:look(player and player.Character)
			local gestures = person.gestures
			if gestures and #gestures > 0 and Clock.real > person.gesture then
				person.gesture = Clock.real + 9 + math.random() * 11
				local one = gestures[math.random(#gestures)]
				if one.Length > 0 then
					one:Play(0.25)
				end
			end
			if not person.near and mine then
				person.near = true
				if not person.met and not model:GetAttribute("Quiet") then
					body:play(person.options.greet or "wave")
				end
				person.met = true
				local lines = person.options.lines
				if lines and #lines > 0 and Clock.real - person.last > 12 then -- not every time somebody runs past
					person.last = Clock.real
					person.line = person.line % #lines + 1
					Figures.say(model, lines[person.line], nil, person.options.talk)
				end
			end
		else
			body:look(nil)
			if far > reach * 1.4 then
				person.near = false
			end
		end
	end
end

function Figures.npc(model: Model, options: NpcOptions?)
	local o: NpcOptions = options or {}
	local words = model:GetAttribute("Lines")
	if not o.lines and type(words) == "string" then
		o.lines = string.split(words, "|")
	end
	people[model] = { model = model, options = o, met = false, near = false, line = 0, last = -100, gestures = nil, gesture = Clock.real + 3 + math.random() * 6, habit = Clock.real + 2 + math.random() * 5, held = nil }
	if not peopleRun then
		peopleRun = true
		local looked = 0
		Clock.each(function()
			if Clock.real - looked > 0.2 then
				looked = Clock.real
				watchPeople()
			end
		end, 9)
	end
end

-- The tag Npc in the world is enough. Attributes: Lines = "Hello!|Nice day", Idle = "sad", Front = "back" when it looks backwards,
-- Quiet = true for somebody who only looks: no greeting. HabitNear, HabitAlone, HabitOften = "nod" with HabitEvery = 9: what
-- somebody does when a player stands close, when nobody is there, or every so many seconds.
function Figures.start()
	local function add(model: Instance)
		if model:IsA("Model") and not people[model] then
			Figures.npc(model)
		end
	end
	CollectionService:GetInstanceAddedSignal("Npc"):Connect(add)
	for _, model in CollectionService:GetTagged("Npc") do
		add(model)
	end
end

----------------------------------------------------------------------------------------------- ways

local filter = RaycastParams.new()
filter.FilterType = Enum.RaycastFilterType.Exclude

local function ground(at: Vector3, high: number?): number?
	local characters: { Instance } = { home() }
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(characters, player.Character)
		end
	end
	filter.FilterDescendantsInstances = characters
	local hit = Workspace:Raycast(at + Vector3.new(0, high or 4, 0), Vector3.new(0, -24, 0), filter)
	return hit and hit.Position.Y or nil
end

Figures.length, Figures.along = Sums.length, Sums.along

type Walker = { model: Model, place: (now: number) -> (Vector3?, Vector3?, number), y: number?, asked: number, face: CFrame, over: (() -> ())? }
local walkers: { Walker } = {}
local walking = false

local function everyPicture(dt: number)
	local now = Workspace:GetServerTimeNow()
	local camera = Workspace.CurrentCamera
	local eye = if camera then camera.CFrame.Position else Vector3.zero
	for i = #walkers, 1, -1 do
		local one = walkers[i]
		if one.model.Parent == nil then
			table.remove(walkers, i)
			continue
		end
		local at, way, speed = one.place(now)
		if not at or not way then
			table.remove(walkers, i)
			if one.over then
				task.spawn(one.over)
			end
			continue
		end
		local far = (at - eye).Magnitude
		if far > 300 then
			continue
		end
		if Clock.real - one.asked > (if far < 60 then 0.1 else 0.4) then
			one.asked = Clock.real
			one.y = ground(at) or at.Y
		end
		local flat = way * Vector3.new(1, 0, 1)
		local spot = Vector3.new(at.X, Sums.lerp(one.face.Position.Y, one.y or at.Y, Sums.follow(14, dt)), at.Z)
		local turn = if flat.Magnitude > 0.01 then CFrame.lookAlong(Vector3.zero, flat.Unit) else one.face.Rotation
		one.face = CFrame.new(spot) * one.face.Rotation:Lerp(turn, Sums.follow(9, dt))
		local ok, body = pcall(Motion.on, one.model)
		if ok then
			body:walk(speed)
			if body.rig.kind == "parts" then
				body:put(one.face)
			else
				local human = one.model:FindFirstChildOfClass("Humanoid")
				local root = body.rig.root
				one.model:PivotTo(one.face * CFrame.new(0, (if human then human.HipHeight else 0) + root.Size.Y / 2, 0))
			end
		end
	end
end

local function send(model: Model, place: (now: number) -> (Vector3?, Vector3?, number), over: (() -> ())?)
	for i = #walkers, 1, -1 do
		if walkers[i].model == model then
			table.remove(walkers, i)
		end
	end
	local pivot = model:GetPivot()
	table.insert(walkers, { model = model, place = place, y = nil, asked = -1, face = CFrame.lookAlong(pivot.Position - Vector3.new(0, 3, 0), pivot.LookVector), over = over })
	if not walking then
		walking = true
		Clock.each(everyPicture, 8)
	end
end

-- Walks a closed round and rests at each point. Nothing is sent: place = f(server time).
function Figures.stroll(model: Model, points: { Vector3 }, options: { speed: number?, wait: number?, shift: number? }?)
	local o = options or {} :: any
	local speed, rest = o.speed or 6, o.wait or 2.5
	local round = table.clone(points)
	table.insert(round, points[1])
	local starts, total = {}, 0
	for i = 1, #points do
		starts[i] = total
		total += (round[i + 1] - round[i]).Magnitude / speed + rest
	end
	send(model, function(now)
		local t = (now + (o.shift or 0)) % total
		for i = #points, 1, -1 do
			if t >= starts[i] then
				local step = round[i + 1] - round[i]
				local needs = step.Magnitude / speed
				local k = (t - starts[i]) / math.max(needs, 1e-3)
				return round[i]:Lerp(round[i + 1], math.min(k, 1)), step, if k < 1 then speed else 0
			end
		end
		return points[1], -Vector3.zAxis, 0
	end)
end

-- Once along a way. began = server time of the start (Workspace:GetServerTimeNow()), so every device draws the same place.
function Figures.march(model: Model, points: { Vector3 }, began: number, speed: number, done: (() -> ())?)
	local long = Figures.length(points)
	send(model, function(now)
		local far = (now - began) * speed
		if far >= long then
			return nil, nil, 0
		end
		local at, way = Figures.along(points, far)
		return at, way, if far < 0 then 0 else speed
	end, done)
end

function Figures.halt(model: Model)
	for i = #walkers, 1, -1 do
		if walkers[i].model == model then
			table.remove(walkers, i)
		end
	end
end

----------------------------------------------------------------------------------------------- pets

type Follower = Pet & { owner: Player, place: number, at: Vector3, face: CFrame, y: number, asked: number, goal: Vector3, speed: number, still: number, float: boolean }
local pets: { Follower } = {}
local petRun = false

-- 3 studs behind, 2 beside, 1.6 between two pets.
local function seat(index: number): Vector3
	local side = if index % 2 == 1 then 1 else -1
	local row = (index - 1) // 2
	return Vector3.new(side * (2 + (row % 2) * 0.6), 0, 3 + row * 1.9)
end

local function movePets(dt: number)
	local camera = Workspace.CurrentCamera
	local eye = if camera then camera.CFrame.Position else Vector3.zero
	for i = #pets, 1, -1 do
		local pet = pets[i]
		if pet.model.Parent == nil or pet.owner.Parent == nil then
			pet.model:Destroy()
			table.remove(pets, i)
			continue
		end
		local character = pet.owner.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if not root or not root:IsA("BasePart") or (root.Position - eye).Magnitude > 160 then
			continue
		end
		local look = root.CFrame.LookVector * Vector3.new(1, 0, 1)
		local frame = CFrame.lookAlong(root.Position, if look.Magnitude > 0.05 then look.Unit else -Vector3.zAxis)
		local wish = frame * seat(pet.place)
		if (wish - pet.goal).Magnitude > 1.2 or (root.AssemblyLinearVelocity * Vector3.new(1, 0, 1)).Magnitude > 3 then
			pet.goal = wish -- it does not dance around when its owner only turns a little
		end
		local way = (pet.goal - pet.at) * Vector3.new(1, 0, 1)
		local far = way.Magnitude
		if far > 45 then
			pet.at = pet.goal -- after a teleport
			far = 0
		end
		local before = pet.at
		if far > 0.15 then
			pet.at += way * Sums.follow(if far > 8 then 7 else 4.2, dt)
		end
		local speed = if dt > 0 then ((pet.at - before) * Vector3.new(1, 0, 1)).Magnitude / dt else pet.speed
		pet.speed = Sums.lerp(pet.speed, speed, 0.3)
		if Clock.real - pet.asked > 0.1 then
			pet.asked = Clock.real
			pet.y = ground(Vector3.new(pet.at.X, root.Position.Y, pet.at.Z), 6) or (root.Position.Y - 3)
		end
		local y = Sums.lerp(pet.face.Position.Y, pet.y, Sums.follow(12, dt))
		local goalTurn = if pet.speed > 1.5 and way.Magnitude > 0.05 then CFrame.lookAlong(Vector3.zero, way.Unit) else CFrame.lookAlong(Vector3.zero, frame.LookVector)
		pet.face = CFrame.new(pet.at.X, y, pet.at.Z) * pet.face.Rotation:Lerp(goalTurn, Sums.follow(8, dt))
		local body = Motion.on(pet.model)
		if pet.float then
			body:play("float")
		else
			body:walk(if pet.speed > 1 then math.max(pet.speed, 5) else 0)
		end
		pet.still = if pet.speed > 1 then 0 else pet.still + dt
		if pet.still > 1.5 then
			body:look(if pet.still % 9 < 5 then character else nil)
		else
			body:look(nil)
		end
		body:put(pet.face)
	end
end

function Figures.pet(name: string, owner: Player, place: number?): Pet
	local model = Figures.make(name)
	model.Parent = home()
	local mine = 0
	for _, pet in pets do
		if pet.owner == owner then
			mine += 1
		end
	end
	local character = owner.Character
	local start = if character then character:GetPivot().Position else Vector3.zero
	local pet: Follower = {
		name = name, model = model, owner = owner, place = place or mine + 1, at = start, face = CFrame.new(start - Vector3.new(0, 3, 0)), y = start.Y - 3, asked = -1, goal = start, speed = 0, still = 0,
		float = name == "ghost",
		happy = function(self: any) -- found something, was stroked, a new level
			Motion.on(self.model):play("nod")
			Feel.squash(self.model, 0.2)
			Effects.play("heal", self.model, { radius = 1.6, color = Color3.fromHex("#FF7FA5"), sound = false })
			Sounds.play("pop", self.model)
		end,
		leave = function(self: any)
			Effects.play("puff", self.model, { radius = 1.8 })
			self.model:Destroy()
		end,
	}
	table.insert(pets, pet)
	if not petRun then
		petRun = true
		Clock.each(movePets, 9)
	end
	return pet
end

-- All pets of all players from the attribute "Pets" of the player ("cat,slime"), at most four for each, fewer on weak phones.
function Figures.pets()
	local shown: { [Player]: { Pet } } = {}
	local function draw(player: Player)
		for _, pet in shown[player] or {} do
			if pet.model.Parent then
				pet.model:Destroy()
			end
		end
		shown[player] = {}
		local words = player:GetAttribute("Pets")
		if type(words) == "string" and words ~= "" then
			for i, name in string.split(words, ",") do
				if (List[name] or Creatures.has(name)) and i <= (if Comfort.light and player ~= Players.LocalPlayer then 1 else 4) then
					table.insert(shown[player], Figures.pet(name, player, i))
				end
			end
		end
	end
	local function follow(player: Player)
		player:GetAttributeChangedSignal("Pets"):Connect(function()
			draw(player)
		end)
		draw(player)
	end
	Players.PlayerAdded:Connect(follow)
	Players.PlayerRemoving:Connect(function(player)
		for _, pet in shown[player] or {} do
			pet.model:Destroy()
		end
		shown[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		follow(player)
	end
end

-- For tests and for measuring.
function Figures.count(): { people: number, walkers: number, pets: number }
	local n = 0
	for _ in people do
		n += 1
	end
	return { people = n, walkers = #walkers, pets = #pets }
end

return Figures
