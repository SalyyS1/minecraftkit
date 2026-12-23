--!strict
-- What ONE player notices: words on the screen, buttons, things in view, signs, the way. Never ids, paths or coordinates.
--	local eyes = Eyes.new(player, body, { reads = 120, phone = false })
--	local moment = eyes:look()          the moment, ready for JSON (format of the test player of MCKit)
--	eyes.things[3]                      what stands behind number 3, only for the hands
-- It asks the running game: layout of the screen, camera, rays against real parts. It does not judge anything.
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local PromptService = game:GetService("ProximityPromptService")

export type Thing = {
	root: Instance, kind: string, looks: string, words: string, center: Vector3, size: Vector3, far: number, side: number,
	big: number, glow: boolean, moving: boolean, seen: boolean, prompt: ProximityPrompt?, click: ClickDetector?, n: number,
}
export type Button = { object: GuiButton, words: string, about: string, grey: boolean, x: number, y: number, w: number, h: number, covered: string?, off: boolean, window: boolean }
export type Window = { object: GuiObject, title: string, reads: { string }, buttons: { Button }, fields: { TextBox }, x: number, y: number, w: number, h: number, share: number }

local Eyes = {}
Eyes.__index = Eyes

Eyes.STEP = 3 -- studs of one step

local SIDES = { "ahead", "ahead to the right", "to the right", "behind to the right", "behind you", "behind to the left", "to the left", "ahead to the left" }
function Eyes.sideWords(degrees: number): string
	return SIDES[math.floor(((degrees % 360) + 22.5) / 45) % 8 + 1]
end

---------------------------------------------------------------- words

function Eyes.plain(text: string): string
	local clean = string.gsub(text, "<[^<>]*>", "")
	clean = string.gsub(clean, "%s+", " ")
	return (string.match(clean, "^%s*(.-)%s*$")) or ""
end

local function split(name: string): string
	local words = string.gsub(name, "([%l%d])(%u)", "%1 %2")
	words = string.gsub(words, "[_%-%.%d]+", " ")
	return string.lower((string.match(words, "^%s*(.-)%s*$")) or "")
end

local GENERIC = {
	part = true, model = true, ["mesh part"] = true, union = true, block = true, wedge = true, cylinder = true, ball = true, handle = true, folder = true, group = true, object = true,
	thing = true, instance = true, mesh = true, primary = true, main = true, body = true, root = true, hitbox = true, ["union operation"] = true, marks = true, mark = true, [""] = true,
}
local function colorWord(c: Color3): string
	local h, s, v = c:ToHSV()
	if v < 0.2 then
		return "black"
	elseif s < 0.16 then
		return if v > 0.82 then "white" else "grey"
	elseif h < 0.03 or h > 0.93 then
		return "red"
	elseif h < 0.11 then
		return if v < 0.6 then "brown" else "orange"
	elseif h < 0.18 then
		return "yellow"
	elseif h < 0.45 then
		return "green"
	elseif h < 0.55 then
		return "light blue"
	elseif h < 0.72 then
		return "blue"
	end
	return if h < 0.83 then "purple" else "pink"
end
local function sizeWord(size: number): string
	return if size < 3 then "small" elseif size < 9 then "" elseif size < 25 then "big" else "huge"
end

local KINDS: { { any } } = {
	{ "pickup", { "coin", "gem", "crystal", "orb", "star", "pickup", "loot", "chest", "gift", "present", "egg", "fruit", "crate", "apple", "berry", "shell", "treasure", "ticket", "key" } },
	{ "figure", { "npc", "shopkeeper", "keeper", "merchant", "villager", "guard", "zombie", "monster", "enemy", "boss", "dummy", "creature", "ghost", "dragon", "chicken", "dog", "cat", "pet" } },
	{ "sign", { "sign", "board", "poster", "banner", "billboard" } },
	{ "door", { "door", "gate", "portal", "entrance", "exit" } },
	{ "pad", { "pad", "button", "plate", "lever", "switch", "checkpoint", "trampoline", "finish", "start" } },
	{ "vehicle", { "car", "boat", "cart", "kart", "bike", "truck", "plane", "train", "ship" } },
	{ "lamp", { "lamp", "lantern", "torch", "light", "candle", "bulb" } },
	{ "plant", { "tree", "palm", "bush", "flower", "grass", "rock", "stone", "leaf", "leaves", "trunk", "plant", "fern", "log", "mushroom", "cloud", "boulder", "cliff" } },
	{ "building", { "house", "hut", "tower", "stall", "shop", "store", "castle", "barn", "market", "temple", "building", "station", "tent", "cabin", "home", "mill", "bridge", "arena", "stage", "windmill", "lighthouse" } },
	{ "floor", { "floor", "ground", "path", "road", "plank", "base", "terrain", "wall", "edge", "fence", "stair", "step", "beam", "pile", "water", "sea", "border", "barrier", "roof", "sidewalk", "street", "dock", "ceiling" } },
}
local TAGS: { [string]: string } = {
	Coin = "pickup", Shop = "building", Npc = "figure", Door = "door", Goal = "goal", Landmark = "landmark", Lamp = "lamp", Checkpoint = "pad", Bounce = "pad", Kill = "danger",
	Conveyor = "floor", Mover = "platform", Spawn = "floor", Zone = "zone", View = "zone", Prompt = "thing",
}
local function kindOf(name: string): string?
	for _, row in KINDS do
		for _, word in row[2] do
			if name == word or string.find(name, "%f[%a]" .. word .. "s?%f[%A]") then
				return row[1]
			end
		end
	end
	return nil
end

---------------------------------------------------------------- start

function Eyes.new(player: Player, body: any, settings: { [string]: any }): any
	local self: any = setmetatable({}, Eyes)
	self.player, self.body, self.settings = player, body, settings
	self.things, self.buttons, self.happened = {} :: { Thing }, {} :: { Button }, {} :: { any }
	self.groups, self.dirty = {} :: { [Instance]: any }, true
	self.shown = {} :: { [ProximityPrompt]: boolean }
	self.beams, self.boards, self.marks = {} :: { [Instance]: boolean }, {} :: { [Instance]: boolean }, {} :: { [Instance]: boolean }
	self.hud, self.windowNow, self.sounds = {} :: { [string]: string }, nil :: any, 0
	local function meet(item: Instance)
		if item:IsA("BasePart") then
			self.dirty = true
		elseif item:IsA("Beam") then
			self.beams[item] = true
		elseif item:IsA("BillboardGui") or item:IsA("SurfaceGui") then
			self.boards[item] = true
		elseif item:IsA("Highlight") then
			self.marks[item] = true
		elseif item:IsA("Sound") then
			item.Played:Connect(function()
				self.sounds += 1
			end)
		elseif item:IsA("AudioPlayer") then
			(item :: any):GetPropertyChangedSignal("IsPlaying"):Connect(function()
				self.sounds += if (item :: any).IsPlaying then 1 else 0
			end)
		end
	end
	local function lose(item: Instance)
		if item:IsA("BasePart") then
			self.dirty = true
		end
		self.beams[item], self.boards[item], self.marks[item] = nil, nil, nil
	end
	for _, root in { workspace, player:WaitForChild("PlayerGui"), game:GetService("SoundService") } :: { Instance } do
		for _, item in root:GetDescendants() do
			meet(item)
		end
		root.DescendantAdded:Connect(meet)
		root.DescendantRemoving:Connect(lose)
	end
	PromptService.PromptShown:Connect(function(prompt)
		self.shown[prompt] = true
	end)
	PromptService.PromptHidden:Connect(function(prompt)
		self.shown[prompt] = nil
	end)
	return self
end

function Eyes:tell(what: string, words: string, weight: number)
	table.insert(self.happened, { what = what, words = words, weight = weight })
end

---------------------------------------------------------------- the screen

type Box = { x: number, y: number, w: number, h: number }
local function cut(a: Box, b: Box): Box
	local x, y = math.max(a.x, b.x), math.max(a.y, b.y)
	return { x = x, y = y, w = math.min(a.x + a.w, b.x + b.w) - x, h = math.min(a.y + a.h, b.y + b.h) - y }
end
local function boxOf(object: GuiObject): Box
	local at, size = object.AbsolutePosition, object.AbsoluteSize
	return { x = at.X, y = at.Y, w = size.X, h = size.Y }
end

local function textOf(object: Instance): string
	if (object:IsA("TextLabel") or object:IsA("TextButton")) and object.TextTransparency < 0.9 then
		return Eyes.plain(object.Text)
	elseif object:IsA("TextBox") and object.TextTransparency < 0.9 then
		return Eyes.plain(if object.Text ~= "" then object.Text else object.PlaceholderText)
	end
	return ""
end

local function shows(object: any): boolean -- does the object itself paint something?
	return object.BackgroundTransparency < 0.95 or ((object:IsA("ImageLabel") or object:IsA("ImageButton")) and object.Image ~= "" and object.ImageTransparency < 0.95)
end

-- Everything of the screens that can be seen, as a flat list in drawing order of the tree.
function Eyes:readScreen()
	local rows: { any } = {}
	local camera = workspace.CurrentCamera
	local view = camera.ViewportSize
	local inset = GuiService:GetGuiInset()
	local function go(object: Instance, clip: Box, depth: number, chain: { any })
		for _, child in object:GetChildren() do
			if child:IsA("GuiObject") and child.Visible and not (child:IsA("CanvasGroup") and child.GroupTransparency > 0.95) then
				local box = boxOf(child)
				local inside = cut(box, clip)
				local seen = box.w > 0 and box.h > 0 and inside.w * inside.h >= 0.35 * box.w * box.h
				local row = { object = child, box = box, inside = inside, seen = seen, text = textOf(child), depth = depth, chain = chain, button = child:IsA("GuiButton") }
				table.insert(rows, row)
				local below = table.clone(chain)
				table.insert(below, row)
				go(child, if child.ClipsDescendants or child:IsA("ScrollingFrame") then cut(clip, box) else clip, depth + 1, below)
			elseif child:IsA("Folder") then
				go(child, clip, depth, chain)
			end
		end
	end
	local layers: { any } = {}
	for _, layer in self.player.PlayerGui:GetDescendants() do
		if layer:IsA("ScreenGui") and layer.Enabled then
			table.insert(layers, layer)
		end
	end
	table.sort(layers, function(a, b)
		return a.DisplayOrder < b.DisplayOrder
	end)
	for _, layer in layers do
		local first = #rows
		go(layer, { x = 0, y = -inset.Y, w = view.X, h = view.Y }, 0, {})
		for i = first + 1, #rows do
			rows[i].layer = layer
		end
	end
	return rows, view
end

-- The words on a button: its own, else the words inside, else what its picture is called.
local function buttonWords(row: any, rows: { any }): string
	if row.text ~= "" then
		return row.text
	end
	local parts: { string }, seen: { [string]: boolean } = {}, {}
	for _, other in rows do
		if other.text ~= "" and not seen[other.text] and other.object:IsDescendantOf(row.object) then
			seen[other.text] = true
			table.insert(parts, other.text)
		end
	end
	if #parts > 0 then
		return table.concat(parts, " / ")
	end
	return split(row.object.Name)
end

-- Is this button a sheet and nothing a person would call a button? The dark veil behind a window (a tap on it closes the window), or a
-- pane without paint and words at the bottom of a window that catches taps beside its buttons. A sheet that lies there without any
-- window is no part of one: it stays a button, and what lies under it counts as covered.
local function sheet(row: any, top: Window?, view: Vector2): boolean
	if not top or row.words then
		return false
	elseif row.object:IsDescendantOf(top.object) then
		return row.box.w >= 0.9 * top.w and row.box.h >= 0.9 * top.h and not shows(row.object)
	end
	return row.box.w >= 0.98 * view.X and row.box.h >= 0.98 * view.Y
end

function Eyes:screen(): (Window?, { Button }, { string }, { any })
	local rows, view = self:readScreen()
	local all = view.X * view.Y
	-- windows: big painted boxes with something to press, lying over the middle of the screen
	local windows: { Window } = {}
	local middle = { x = view.X * 0.32, y = view.Y * 0.25, w = view.X * 0.36, h = view.Y * 0.5 }
	local pressable: { [any]: { any } } = {}
	for _, row in rows do
		if row.button and row.seen then
			for _, above in row.chain do
				pressable[above] = pressable[above] or {}
				table.insert(pressable[above], row)
			end
		end
	end
	local function inWindow(row: any): Window?
		for _, window in windows do
			if row.object == window.object or row.object:IsDescendantOf(window.object) then
				return window
			end
		end
		return nil
	end
	-- A window may paint itself, or be an empty box whose paint is a picture that fills it, with the buttons beside that picture.
	local painted: { [any]: boolean } = {}
	for _, row in rows do
		local above = row.chain[#row.chain]
		if above and row.seen and shows(row.object) and not row.button and row.box.w >= 0.9 * above.box.w and row.box.h >= 0.9 * above.box.h then
			painted[above] = true
		end
	end
	local function paints(row: any, share: number): boolean
		return shows(row.object) or row.object:IsA("CanvasGroup") or (painted[row] == true and share < 0.97)
	end
	for _, row in rows do
		local share = row.inside.w * row.inside.h / all
		if row.seen and share >= 0.09 and pressable[row] and paints(row, share) and not inWindow(row) then
			local over = cut(row.inside, middle)
			local whole = share > 0.97
			local hosts = false
			if whole then -- a dark sheet behind a window, or the root of a screen: look inside it
				for _, other in rows do
					local part = other.inside.w * other.inside.h / all
					if other ~= row and other.seen and part >= 0.09 and part < 0.97 and pressable[other] and paints(other, part) and other.object:IsDescendantOf(row.object) then
						hosts = true
						break
					end
				end
			end
			if not hosts and over.w > 0 and over.h > 0 and over.w * over.h >= 0.3 * middle.w * middle.h then
				table.insert(windows, { object = row.object, title = "", reads = {}, buttons = {}, fields = {}, x = row.box.x, y = row.box.y, w = row.box.w, h = row.box.h, share = share })
			end
		end
	end
	local front = windows[#windows]
	-- which buttons hold words or a picture of their own
	for _, row in rows do
		if row.text ~= "" or ((row.object:IsA("ImageLabel") or row.object:IsA("ImageButton")) and shows(row.object)) then
			row.words = true
			for _, above in row.chain do
				above.words = true
			end
		end
	end
	local veil: { [Instance]: boolean } = {}
	for _, row in rows do
		if row.button and sheet(row, front, view) then
			veil[row.object] = true
		end
	end
	local hud: { string }, edge: { Button } = {}, {}
	local biggest: { [Window]: number } = {}
	for _, row in rows do
		local window = inWindow(row)
		if row.button and not veil[row.object] then
			local x, y = row.box.x + row.box.w / 2, row.box.y + row.box.h / 2
			local off = not row.seen
			local clipped = false
			for _, above in row.chain do
				clipped = clipped or above.object:IsA("ScrollingFrame") or above.object.ClipsDescendants
			end
			if not off or not clipped then
				local behind = false
				local button: any = { object = row.object, words = buttonWords(row, rows), about = "", grey = row.object.Interactable == false or not row.object.Active, x = x, y = y, w = row.box.w, h = row.box.h, off = off, window = window ~= nil }
				if not off then
					local top = self.player.PlayerGui:GetGuiObjectsAtPosition(math.clamp(x, 1, view.X - 1), y)
					for _, object: any in top do
						if object == row.object or object:IsDescendantOf(row.object) then
							break
						elseif object.Active and not row.object:IsDescendantOf(object) then
							-- What lies behind an open window is behind it, as everybody can see; it comes back with the closing.
							behind = front ~= nil and not window and (object:IsDescendantOf(front.object) or object == front.object or veil[object] == true)
							button.covered = if behind then nil else object:GetFullName()
							break
						end
					end
				end
				-- the words around it, up to the box that holds only this button
				for i = #row.chain, 1, -1 do
					if #(pressable[row.chain[i]] or {}) > 1 or (window and row.chain[i].object == window.object) then
						break
					end
					local around: { string } = {}
					for _, other in rows do
						if other.seen and other.text ~= "" and other.object:IsDescendantOf(row.chain[i].object) and other.object ~= row.object and not other.object:IsDescendantOf(row.object) then
							table.insert(around, other.text)
						end
					end
					if #around > 0 then
						button.about = table.concat(around, ". ")
					end
				end
				if not behind then
					table.insert(if window then window.buttons else edge, button)
				end
			end
		elseif row.object:IsA("TextBox") and window and row.seen then
			table.insert(window.fields, row.object)
		elseif row.text ~= "" and row.seen then
			local onButton = false
			for _, above in row.chain do
				onButton = onButton or above.button
			end
			if window then
				if row.box.h > (biggest[window] or 0) and row.box.y < window.y + window.h * 0.35 and #row.text < 40 and not onButton then
					biggest[window], window.title = row.box.h, row.text
				end
				if not onButton then
					table.insert(window.reads, row.text)
				end
			elseif not onButton then
				table.insert(hud, row.text)
			end
		end
	end
	local top = windows[#windows]
	-- a loading screen or a black sheet: painted over everything, nothing to press
	self.cover = nil
	if not top then
		for i = #rows, 1, -1 do
			local row = rows[i]
			if row.seen and row.inside.w * row.inside.h / all > 0.9 and not pressable[row] and row.object.BackgroundTransparency < 0.35 then
				self.cover = row.object
				break
			end
		end
	end
	return top, edge, hud, rows
end

-- One text for the whole screen: when it is the same before and after an act, nothing on the screen has changed.
function Eyes:signature(): string
	local _, _, _, rows = self:screen()
	local parts: { string } = {}
	for _, row in rows do
		if row.seen then
			table.insert(parts, `{row.object.Name}{row.text}{math.floor(row.box.w / 6)}`)
		end
	end
	return table.concat(parts, "|")
end

---------------------------------------------------------------- the world

local function count(models: { [Instance]: number }, part: Instance)
	local at = part.Parent
	while at and at ~= workspace do
		if at:IsA("Model") then
			models[at] = (models[at] or 0) + 1
		end
		at = at.Parent
	end
end

-- Parts become things: a house is one thing, not three hundred.
function Eyes:index()
	self.dirty = false
	local parts: { BasePart }, models: { [Instance]: number } = {}, {}
	local bodies: { [Instance]: Player } = {}
	for _, player in Players:GetPlayers() do
		if player.Character then
			bodies[player.Character] = player
		end
	end
	local ground, world = workspace:FindFirstChild("TestGround"), workspace:FindFirstChild("World")
	for _, item in workspace:GetDescendants() do
		if item:IsA("BasePart") and item.ClassName ~= "Terrain" and not (ground and item:IsDescendantOf(ground)) then
			table.insert(parts, item)
			count(models, item)
		end
	end
	local groups: { [Instance]: any } = {}
	for _, part in parts do
		local root: Instance, at = part, part.Parent
		while at and at ~= workspace do
			if bodies[at] or (at:IsA("Model") and models[at] <= 600) then
				root = at
			elseif at:IsA("Model") then
				break
			end
			at = at.Parent
		end
		local group = groups[root]
		if not group then
			group = { root = root, parts = {}, player = bodies[root] }
			groups[root] = group
		end
		table.insert(group.parts, part)
	end
	for root, group in groups do
		local old = self.groups[root]
		group.last = old and old.last
		local name = split(root.Name)
		local kind: string? = nil
		for _, tag in CollectionService:GetTags(root) do
			kind = TAGS[tag] or kind
		end
		if not kind then
			for _, part in group.parts do
				for _, tag in CollectionService:GetTags(part) do
					kind = kind or (if TAGS[tag] == "floor" or TAGS[tag] == "zone" then nil else TAGS[tag])
				end
			end
		end
		-- Workspace.World.Ground and Paths are what one stands on, whatever the parts are called
		local shelf = if world and root:IsDescendantOf(world) then root else nil
		while shelf and shelf.Parent ~= world do
			shelf = shelf.Parent
		end
		if shelf and (shelf.Name == "Ground" or shelf.Name == "Paths") then
			kind = kind or "floor"
		end
		local human = root:FindFirstChildOfClass("Humanoid")
		if group.player then
			kind = "player"
		elseif human then
			kind = "figure"
		end
		kind = kind or kindOf(name)
		local biggest, volume = nil :: BasePart?, 0
		group.glow = false
		for _, part in group.parts do
			local size = part.Size
			if size.X * size.Y * size.Z > volume and part.Transparency < 0.9 then
				biggest, volume = part, size.X * size.Y * size.Z
			end
			if part.Material == Enum.Material.Neon or part:FindFirstChildWhichIsA("Light") or part:FindFirstChildWhichIsA("ParticleEmitter") then
				group.glow = true
			end
		end
		group.kind, group.paint = kind or "thing", biggest
		group.named = if GENERIC[name] then nil else name
		group.prompt = root:FindFirstChildWhichIsA("ProximityPrompt", true)
		group.click = root:FindFirstChildWhichIsA("ClickDetector", true)
		group.words = if group.player then group.player.DisplayName elseif human and human.DisplayName ~= "" then human.DisplayName else ""
	end
	self.groups = groups
end

local function bounds(parts: { BasePart }): (Vector3, Vector3, boolean)
	local lx, ly, lz, hx, hy, hz = math.huge, math.huge, math.huge, -math.huge, -math.huge, -math.huge
	local seen = false
	for _, part in parts do
		if part.Transparency < 0.9 then
			seen = true
			local cf, s = part.CFrame, part.Size / 2
			local r, u, b, p = cf.RightVector, cf.UpVector, cf.LookVector, cf.Position
			local ex = math.abs(r.X) * s.X + math.abs(u.X) * s.Y + math.abs(b.X) * s.Z
			local ey = math.abs(r.Y) * s.X + math.abs(u.Y) * s.Y + math.abs(b.Y) * s.Z
			local ez = math.abs(r.Z) * s.X + math.abs(u.Z) * s.Y + math.abs(b.Z) * s.Z
			lx, ly, lz = math.min(lx, p.X - ex), math.min(ly, p.Y - ey), math.min(lz, p.Z - ez)
			hx, hy, hz = math.max(hx, p.X + ex), math.max(hy, p.Y + ey), math.max(hz, p.Z + ez)
		end
	end
	if not seen then
		return Vector3.zero, Vector3.zero, false
	end
	return Vector3.new((lx + hx) / 2, (ly + hy) / 2, (lz + hz) / 2), Vector3.new(hx - lx, hy - ly, hz - lz), true
end

-- Is there a free line from the eye to one of these points? Glass and invisible things do not count.
function Eyes:sees(points: { Vector3 }, root: Instance?): boolean
	local eye = workspace.CurrentCamera.CFrame.Position
	local skip: { Instance } = { self.player.Character }
	local rule = RaycastParams.new()
	rule.FilterType, rule.RespectCanCollide = Enum.RaycastFilterType.Exclude, false
	for _, point in points do
		for _ = 1, 4 do
			rule.FilterDescendantsInstances = skip
			local hit = workspace:Raycast(eye, (point - eye) * 0.995, rule)
			if not hit or (root and (hit.Instance == root or hit.Instance:IsDescendantOf(root))) then
				return true
			elseif hit.Instance.Transparency >= 0.5 then
				table.insert(skip, hit.Instance)
			else
				break
			end
		end
	end
	return false
end

function Eyes:lookAround(limit: number): { Thing }
	if self.dirty then
		self:index()
	end
	local camera = workspace.CurrentCamera
	local eye, look = camera.CFrame.Position, camera.CFrame.LookVector
	local feet: Vector3 = self.body:position()
	local yaw = math.atan2(look.X, look.Z)
	local found: { Thing } = {}
	for root, group in self.groups do
		if root:IsDescendantOf(workspace) and group.player ~= self.player and group.kind ~= "floor" and group.kind ~= "zone" then
			local center, size, visible = bounds(group.parts)
			local moving = false
			if visible then
				moving = group.last ~= nil and (group.last - center).Magnitude > 0.05
				group.last = center
			end
			local offset = center - feet
			local far = Vector3.new(math.max(0, math.abs(offset.X) - size.X / 2), 0, math.max(0, math.abs(offset.Z) - size.Z / 2)).Magnitude
			local big = size.Magnitude / math.max(4, (center - eye).Magnitude)
			if visible and big > 0.02 and far < 400 then
				local _, inside = camera:WorldToViewportPoint(center)
				if not inside then
					local _, top = camera:WorldToViewportPoint(center + Vector3.new(0, size.Y * 0.4, 0))
					local _, near = camera:WorldToViewportPoint(Vector3.new(math.clamp(feet.X, center.X - size.X / 2, center.X + size.X / 2), center.Y, math.clamp(feet.Z, center.Z - size.Z / 2, center.Z + size.Z / 2)))
					inside = top or near
				end
				local side = (math.deg(yaw - math.atan2(offset.X, offset.Z)) + 180) % 360 - 180
				if inside or (group.kind == "player" and far < 12) then
					table.insert(found, {
						root = root, kind = group.kind, looks = "", words = group.words, center = center, size = size, far = far, side = side, big = big,
						glow = group.glow, moving = moving, seen = false, prompt = group.prompt, click = group.click, n = 0, group = group,
					} :: any)
				end
			end
		end
	end
	local function weight(t: any): number
		local base = ({ pickup = 6, goal = 6, landmark = 5, figure = 5, player = 4, sign = 4, door = 3, pad = 3, building = 2.5, danger = 3, vehicle = 2, thing = 1, platform = 2, lamp = 0.3, plant = 0.15 } :: any)[t.kind] or 1
		return base * math.min(1.2, t.big) * (if t.glow then 1.6 else 1) * (if t.moving then 1.5 else 1) * (if t.prompt or t.click then 2 else 1) / (1 + math.abs(t.side) / 120) + (if t.far < 20 then 0.3 * base else 0)
	end
	table.sort(found, function(a: any, b: any)
		return weight(a) > weight(b)
	end)
	local out: { Thing }, tried = {}, 0
	for _, thing: any in found do
		if #out >= limit or tried >= limit * 3 then
			break
		end
		tried += 1
		local c, s = thing.center, thing.size
		if self:sees({ c, c + Vector3.new(0, s.Y * 0.38, 0), c + (eye - c).Unit * math.min(s.Magnitude * 0.3, (eye - c).Magnitude * 0.5) }, thing.root) then
			local group = thing.group
			thing.seen, thing.n = true, #out + 1
			local paint = if group.paint then colorWord(group.paint.Color) else ""
			if group.named then
				thing.looks = group.named
			else
				thing.looks = (string.gsub(`{sizeWord(s.Magnitude)} {paint} {if thing.glow then "glowing " else ""}block`, "^%s+", ""))
			end
			table.insert(out, thing)
		end
	end
	return out
end

-- Words in the world that can be read from here: { words, thing, far }
function Eyes:signs(): { any }
	local camera = workspace.CurrentCamera
	local eye = camera.CFrame.Position
	local out = {}
	for gui: any in self.boards do
		local holder = gui.Adornee or gui.Parent
		local place: Vector3? = if holder and holder:IsA("BasePart") then holder.Position elseif holder and holder:IsA("Attachment") then holder.WorldPosition elseif holder and holder:IsA("Model") then holder:GetPivot().Position else nil
		if gui.Enabled and place then
			local far = (place - eye).Magnitude
			local at, inside = camera:WorldToViewportPoint(place)
			local reach = if gui:IsA("BillboardGui") and gui.MaxDistance > 0 then gui.MaxDistance else math.huge
			if inside and far <= math.min(reach, 260) then
				local words: { string }, letters = {}, 0
				for _, item: any in gui:GetDescendants() do
					local text = if item:IsA("GuiObject") and item.Visible then textOf(item) else ""
					if text ~= "" then
						table.insert(words, text)
						letters = math.max(letters, item.AbsoluteSize.Y)
					end
				end
				if #words > 0 then
					local top = gui:IsA("BillboardGui") and gui.AlwaysOnTop
					-- how tall the letters are on this player's screen
					local tall = letters
					if gui:IsA("SurfaceGui") then
						local part = holder :: BasePart
						local canvas = math.max(1, gui.AbsoluteSize.Y)
						tall = letters / canvas * part.Size.Y / math.max(1, far) * camera.ViewportSize.Y / (2 * math.tan(math.rad(camera.FieldOfView / 2)))
					end
					if tall >= 7 and (top or self:sees({ place }, holder)) then
						table.insert(out, { words = table.concat(words, " / "), place = place, far = far, tall = tall, top = top, gui = gui, x = at.X, y = at.Y })
					end
				end
			end
		end
	end
	return out
end

-- Something that points: a beam from me to somewhere, a mark over everything, an outline. nil when nothing guides.
function Eyes:guide(): any
	local character = self.player.Character
	if not character then
		return nil
	end
	for beam: any in self.beams do
		local a, b = beam.Attachment0, beam.Attachment1
		if beam.Enabled and a and b then
			local mineA, mineB = a:IsDescendantOf(character), b:IsDescendantOf(character)
			if mineA ~= mineB then
				local target = if mineA then b else a
				return { how = "a line on the ground", place = target.WorldPosition, words = "" }
			end
		end
	end
	for gui: any in self.boards do
		local holder = gui.Adornee or gui.Parent
		if gui:IsA("BillboardGui") and gui.Enabled and gui.AlwaysOnTop and holder and not holder:IsDescendantOf(character) and not (holder:IsA("Instance") and Players:GetPlayerFromCharacter(holder:FindFirstAncestorWhichIsA("Model") :: any)) then
			local text = string.lower(gui.Name .. " " .. (if gui.Parent then gui.Parent.Name else ""))
			if string.find(text, "guide") or string.find(text, "arrow") or string.find(text, "target") or string.find(text, "waypoint") or string.find(text, "marker") or string.find(text, "goal") then
				local place = if holder:IsA("BasePart") then holder.Position elseif holder:IsA("Attachment") then holder.WorldPosition else holder:GetPivot().Position
				local words = {}
				for _, item in gui:GetDescendants() do
					local said = textOf(item)
					if said ~= "" then
						table.insert(words, said)
					end
				end
				return { how = "a mark that shows through everything", place = place, words = table.concat(words, " ") }
			end
		end
	end
	for mark: any in self.marks do
		local holder = mark.Adornee or mark.Parent
		if mark.Enabled and holder and holder:IsA("PVInstance") and holder:IsDescendantOf(workspace) and not holder:IsDescendantOf(character) and not Players:GetPlayerFromCharacter(holder :: any) then
			return { how = "a bright outline", place = holder:GetPivot().Position, words = "" }
		end
	end
	return nil
end

-- Steps one can walk in a direction (degrees from where one looks) until a wall or a deep edge.
function Eyes:free(degrees: number, most: number): number
	local look = workspace.CurrentCamera.CFrame.LookVector
	local yaw = math.atan2(look.X, look.Z) - math.rad(degrees)
	local way = Vector3.new(math.sin(yaw), 0, math.cos(yaw))
	local rule = RaycastParams.new()
	rule.FilterType, rule.FilterDescendantsInstances, rule.RespectCanCollide = Enum.RaycastFilterType.Exclude, { self.player.Character }, true
	local at: Vector3 = self.body:position()
	local walked = 0
	while walked < most * Eyes.STEP do
		local go = 4
		local hit = workspace:Raycast(at + Vector3.new(0, 1, 0), way * go, rule)
		if hit and hit.Normal.Y < 0.5 then
			return math.floor((walked + hit.Distance) / Eyes.STEP)
		end
		local floor = workspace:Raycast(at + way * go + Vector3.new(0, 3, 0), Vector3.new(0, -14, 0), rule)
		if not floor then
			return math.floor(walked / Eyes.STEP)
		end
		at = floor.Position + Vector3.new(0, 3, 0)
		walked += go
	end
	return most
end

---------------------------------------------------------------- the moment

local ODD = { "%f[%w]nil%f[%W]", "undefined", "%f[%a]NaN%f[%A]", "%f[%a]nan%f[%A]", "%$?{[%w_%.]+}", "%%[sd]%f[%W]", "table: 0x", "^Label$", "^TextLabel$", "^Button$", "^TextButton$", "[Ll]orem ipsum", "Instance%.", "%f[%a]inf%f[%A]" }
function Eyes.odd(text: string): string?
	for _, pattern in ODD do
		local found = string.match(text, pattern)
		if found then
			return found
		end
	end
	return nil
end

-- Texts that are clearly bigger than the box they stand in. Without the web the test engine has no fonts of Roblox and measures letters
-- up to a third too wide, so only what is far too big counts; rbx screens measures exactly.
function Eyes:tooLong(): { string }
	local list = {}
	for _, row in self.rows or {} do
		local object = row.object
		if row.seen and row.text ~= "" and (object:IsA("TextLabel") or object:IsA("TextButton")) and not object.TextScaled and object.AutomaticSize == Enum.AutomaticSize.None and object.TextTruncate == Enum.TextTruncate.None then
			local need = object.TextBounds
			if need.X > row.box.w * 1.55 or (object.TextWrapped and need.Y > row.box.h * 1.8) then
				table.insert(list, row.text)
			end
		end
	end
	return list
end

function Eyes:cutText(text: string): string
	local most = self.settings.reads or 160
	if #text > most then
		return string.sub(text, 1, most) .. " ... (long text, you stopped reading)"
	end
	return text
end

-- Looks at screen and world. full = false leaves out the free ways, which cost the most.
function Eyes:look(full: boolean?): any
	local window, edge, hud, rows = self:screen()
	self.window, self.edge, self.rows = window, edge, rows
	self.buttons = {}
	local moment: any = { around = {}, hud = {}, buttons = {} }
	-- what is new on the screen
	local now: { [string]: string } = {}
	for i, text in hud do
		now[`{i}`] = text
		table.insert(moment.hud, self:cutText(text))
	end
	local before: { [string]: boolean }, fresh = {}, {}
	for _, text in self.hud do
		before[text] = true
	end
	for _, text in hud do
		if not before[text] and next(self.hud) then
			table.insert(fresh, text)
		end
	end
	self.hud = now
	if #fresh > 0 then
		self:tell("words", `The screen shows: "{self:cutText(table.concat(fresh, " / "))}".`, 1)
	end
	local function put(button: Button): any
		table.insert(self.buttons, button)
		local row: any = { words = self:cutText(button.words) }
		if button.about ~= "" then
			row.about = self:cutText(button.about)
		end
		if button.grey then
			row.grey = true
		end
		return row
	end
	if window then
		if self.windowNow ~= window.object then
			self:tell("window", `A window opens: "{window.title}".`, 2)
		end
		local shown = { title = window.title, reads = {}, buttons = {}, things = {}, bag = {} }
		for _, text in window.reads do
			table.insert(shown.reads, self:cutText(text))
		end
		for _, button in window.buttons do
			if not button.off then
				table.insert(shown.buttons, put(button))
			end
		end
		moment.window = shown
	elseif self.windowNow then
		self:tell("window", "The window is gone.", 1)
	end
	self.windowNow = window and window.object
	for _, button in edge do
		if not button.off then
			table.insert(moment.buttons, put(button))
		end
	end
	-- the world
	self.things = if self.cover then {} else self:lookAround(if window then 5 else 12)
	self.guideNow = if self.cover then nil else self:guide()
	moment.covered = if self.cover then true else nil
	for n, thing in self.things do
		local row: any = { n = n, what = thing.kind, words = thing.words, looks = thing.looks, side = Eyes.sideWords(thing.side), steps = math.max(1, math.floor(thing.far / Eyes.STEP + 0.5)) }
		local up = thing.center.Y - thing.size.Y / 2 - self.body:position().Y
		row.height = if up > 6 then "above you" elseif up < -9 then "below you" else "same"
		if thing.moving then
			row.moves = true
		end
		table.insert(moment.around, row)
	end
	for _, sign in self:signs() do
		if sign.gui.Adornee == nil or not (self.player.Character and sign.gui:IsDescendantOf(self.player.Character)) then
			moment.signs = moment.signs or {}
			table.insert(moment.signs, self:cutText(sign.words))
		end
	end
	if self.guideNow then
		local offset = self.guideNow.place - self.body:position()
		local look = workspace.CurrentCamera.CFrame.LookVector
		moment.guide = { how = self.guideNow.how, words = self.guideNow.words, side = Eyes.sideWords(math.deg(math.atan2(look.X, look.Z) - math.atan2(offset.X, offset.Z))), steps = math.floor(Vector3.new(offset.X, 0, offset.Z).Magnitude / Eyes.STEP + 0.5) }
	end
	local prompts = {}
	for prompt in self.shown do
		if prompt.Enabled and prompt:IsDescendantOf(workspace) then
			table.insert(prompts, { words = Eyes.plain(`{prompt.ActionText}{if prompt.ObjectText ~= "" then " (" .. prompt.ObjectText .. ")" else ""}`), key = if self.settings.phone then "tap" else prompt.KeyboardKeyCode.Name, hold = prompt.HoldDuration })
		end
	end
	moment.prompts = prompts
	if full ~= false then
		moment.way = { ahead = self:free(0, 30), right = self:free(90, 30), behind = self:free(180, 30), left = self:free(-90, 30) }
	end
	local human = self.body:human()
	local tool = self.player.Character and self.player.Character:FindFirstChildOfClass("Tool")
	moment.self = { hearts = if human then math.floor(human.Health / math.max(1, human.MaxHealth) * 100 + 0.5) / 10 else 0, of = 10, hand = if tool then split(tool.Name) else "nothing" }
	if self.sounds > 0 then
		self:tell("sound", "You hear something.", 0)
		self.heard, self.sounds = (self.heard or 0) + self.sounds, 0
	end
	moment.happened, self.happened = self.happened, {}
	return moment
end

return Eyes
