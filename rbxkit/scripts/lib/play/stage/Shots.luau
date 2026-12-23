--!strict
-- Notes everything a picture needs at chosen seconds of a visit: the camera, what has changed in the world, the people, and the whole
-- screen as boxes and texts. The tool outside draws it (stills.mjs). Context.Shots = { 0.9, 14, 61 }, seconds after the player appeared.
--	Shots.watch(context, say, player, eyes)
local Players = game:GetService("Players")

local Shots = {}

type Seen = { p: Vector3, t: number, path: string }

local function rgb(c: Color3): { number }
	return { math.floor(c.R * 1000 + 0.5) / 1000, math.floor(c.G * 1000 + 0.5) / 1000, math.floor(c.B * 1000 + 0.5) / 1000 }
end

local function round(v: number): number
	return math.floor(v * 100 + 0.5) / 100
end

local function mix(gradient: UIGradient, base: Color3): Color3
	local r, g, b, points = 0, 0, 0, gradient.Color.Keypoints
	for _, point in points do
		r, g, b = r + point.Value.R, g + point.Value.G, b + point.Value.B
	end
	return Color3.new(base.R * r / #points, base.G * g / #points, base.B * b / #points)
end

-- The items of one GuiObject, back to front, in the words of the painter for signs (lib/look/letters.mjs).
local function paint(items: { any }, object: any, alpha: number, scale: number, up: number)
	local at, size = object.AbsolutePosition, object.AbsoluteSize
	local place = { x = round(at.X), y = round(at.Y + up), w = round(size.X), h = round(size.Y) }
	local corner, stroke, gradient, pad = object:FindFirstChildOfClass("UICorner"), nil :: any, object:FindFirstChildOfClass("UIGradient"), object:FindFirstChildOfClass("UIPadding")
	for _, child in object:GetChildren() do
		if child:IsA("UIStroke") and child.Enabled then
			stroke = child
		end
	end
	local clear = 1 - (1 - object.BackgroundTransparency) * alpha
	local round_ = if corner then corner.CornerRadius.Scale * math.min(size.X, size.Y) + corner.CornerRadius.Offset * scale else 0
	local border = stroke and stroke.ApplyStrokeMode == Enum.ApplyStrokeMode.Border or (stroke and not object:IsA("TextLabel") and not object:IsA("TextButton"))
	local line = if stroke then { rgb = rgb(stroke.Color), t = 1 - (1 - stroke.Transparency) * alpha, w = stroke.Thickness * scale } else nil
	if clear < 0.98 or (border and line and line.t < 0.98) then
		table.insert(items, { k = "box", x = place.x, y = place.y, w = place.w, h = place.h, rgb = rgb(if gradient then mix(gradient, object.BackgroundColor3) else object.BackgroundColor3), t = round(clear), round = round(math.min(round_, math.min(size.X, size.Y) / 2)), turn = if object.Rotation ~= 0 then object.Rotation else nil, line = if border then line else nil })
	end
	if (object:IsA("ImageLabel") or object:IsA("ImageButton")) and object.Image ~= "" and object.ImageTransparency < 0.98 then
		table.insert(items, { k = "image", x = place.x, y = place.y, w = place.w, h = place.h, rgb = rgb(object.ImageColor3), t = round(1 - (1 - object.ImageTransparency) * alpha) })
	end
	if object:IsA("TextLabel") or object:IsA("TextButton") or object:IsA("TextBox") then
		local words = object.Text
		if object:IsA("TextBox") and words == "" then
			words = object.PlaceholderText
		end
		words = string.gsub(words, "<[^<>]*>", "")
		local see = 1 - (1 - object.TextTransparency) * alpha
		if words ~= "" and see < 0.98 then
			local box = place
			if pad then
				local l, r = pad.PaddingLeft.Offset * scale + pad.PaddingLeft.Scale * size.X, pad.PaddingRight.Offset * scale + pad.PaddingRight.Scale * size.X
				local t, b = pad.PaddingTop.Offset * scale + pad.PaddingTop.Scale * size.Y, pad.PaddingBottom.Offset * scale + pad.PaddingBottom.Scale * size.Y
				box = { x = place.x + l, y = place.y + t, w = place.w - l - r, h = place.h - t - b }
			end
			local font = object.FontFace
			table.insert(items, {
				k = "text", x = round(box.x), y = round(box.y), w = round(box.w), h = round(box.h), say = words, rgb = rgb(object.TextColor3), t = round(see),
				px = if object.TextScaled then 0 else round(object.TextSize * scale), most = 0, wrap = object.TextWrapped or object.TextScaled,
				font = string.match(font.Family, "([^/]+)%.json$") or "", bold = font.Weight.Value >= 600,
				ax = if object.TextXAlignment == Enum.TextXAlignment.Left then 0 elseif object.TextXAlignment == Enum.TextXAlignment.Right then 1 else 0.5,
				ay = if object.TextYAlignment == Enum.TextYAlignment.Top then 0 elseif object.TextYAlignment == Enum.TextYAlignment.Bottom then 1 else 0.5,
				line = if stroke and not border then line else nil,
			})
		end
	end
end

local function screen(player: Player, eyes: any): { any }
	local items: { any } = {}
	local up = game:GetService("GuiService"):GetGuiInset().Y
	local function go(parent: Instance, alpha: number, scale: number)
		local list: { any } = {}
		for i, child in parent:GetChildren() do
			if child:IsA("GuiObject") and child.Visible then
				table.insert(list, { child, i })
			elseif child:IsA("Folder") then
				go(child, alpha, scale)
			end
		end
		table.sort(list, function(a, b)
			return if a[1].ZIndex ~= b[1].ZIndex then a[1].ZIndex < b[1].ZIndex else a[2] < b[2]
		end)
		for _, row in list do
			local child = row[1]
			local grow, more = child:FindFirstChildOfClass("UIScale"), if child:IsA("CanvasGroup") then 1 - child.GroupTransparency else 1
			local own = scale * (if grow then grow.Scale else 1)
			if more * alpha > 0.02 and #items < 900 then
				paint(items, child, alpha * more, own, up)
				go(child, alpha * more, own)
			end
		end
	end
	local layers: { any } = {}
	for _, layer in (player :: any).PlayerGui:GetDescendants() do
		if layer:IsA("ScreenGui") and layer.Enabled then
			table.insert(layers, layer)
		end
	end
	table.sort(layers, function(a, b)
		return a.DisplayOrder < b.DisplayOrder
	end)
	-- signs of Roblox's own prompts lie under the screens of the game
	local camera = workspace.CurrentCamera
	for prompt: any in eyes.shown do
		local holder = prompt.Parent
		if prompt.Enabled and holder and prompt:IsDescendantOf(workspace) and prompt.Style == Enum.ProximityPromptStyle.Default then
			local at, inside = camera:WorldToViewportPoint(if holder:IsA("Attachment") then holder.WorldPosition else holder:GetPivot().Position)
			if inside then
				local x, y = at.X - 90, at.Y - 30
				table.insert(items, { k = "box", x = x, y = y, w = 190, h = 58, rgb = { 0.07, 0.07, 0.08 }, t = 0.25, round = 10 })
				table.insert(items, { k = "box", x = x + 9, y = y + 9, w = 40, h = 40, rgb = { 0.2, 0.2, 0.22 }, t = 0, round = 8 })
				table.insert(items, { k = "text", x = x + 9, y = y + 9, w = 40, h = 40, say = if eyes.settings.phone then "tap" else prompt.KeyboardKeyCode.Name, rgb = { 1, 1, 1 }, t = 0, px = 20, most = 0, wrap = false, font = "BuilderSans", bold = true, ax = 0.5, ay = 0.5 })
				table.insert(items, { k = "text", x = x + 60, y = y + 7, w = 124, h = 18, say = prompt.ObjectText, rgb = { 0.75, 0.75, 0.75 }, t = 0, px = 15, most = 0, wrap = false, font = "BuilderSans", bold = false, ax = 0, ay = 0.5 })
				table.insert(items, { k = "text", x = x + 60, y = y + 26, w = 124, h = 24, say = prompt.ActionText, rgb = { 1, 1, 1 }, t = 0, px = 20, most = 0, wrap = false, font = "BuilderSans", bold = true, ax = 0, ay = 0.5 })
			end
		end
	end
	for _, layer in layers do
		go(layer, 1, 1)
	end
	return items
end

local function pathOf(item: Instance): string -- as the scene file writes it: World/Marks/Shell
	local words, at = {}, item :: Instance?
	while at and at ~= workspace do
		table.insert(words, 1, at.Name)
		at = at.Parent
	end
	return table.concat(words, "/")
end

function Shots.watch(context: any, say: any, player: Player, eyes: any)
	local first: { [BasePart]: Seen } = {}
	local function known(part: Instance): boolean
		local ground = workspace:FindFirstChild("TestGround")
		return part:IsA("BasePart") and part.ClassName ~= "Terrain" and not (ground and part:IsDescendantOf(ground))
	end
	for _, item in workspace:GetDescendants() do
		if known(item) then
			first[item :: BasePart] = { p = (item :: BasePart).Position, t = (item :: BasePart).Transparency, path = pathOf(item) }
		end
	end
	local begun = os.clock()
	local times: { number } = table.clone(context.Shots)
	table.sort(times)
	for _, at in times do
		task.wait(math.max(0, at - (os.clock() - begun)))
		local camera = workspace.CurrentCamera
		local people, bodies = {}, {}
		for _, other in Players:GetPlayers() do
			local model = other.Character
			local root = model and model:FindFirstChild("HumanoidRootPart") :: BasePart?
			if model and root then
				bodies[model] = true
				table.insert(people, { me = other == player, name = other.Name, cf = root.CFrame, half = root.Size.Y / 2 + ((model:FindFirstChildOfClass("Humanoid") :: any).HipHeight or 2), speed = (root.AssemblyLinearVelocity * Vector3.new(1, 0, 1)).Magnitude })
			end
		end
		local changed, more, now = {}, {}, {}
		for part, was in first do
			if not part:IsDescendantOf(workspace) then
				table.insert(changed, { path = was.path, p = was.p, gone = true })
			elseif math.abs(part.Transparency - was.t) > 0.01 or (part.Position - was.p).Magnitude > 0.05 then
				table.insert(changed, { path = was.path, p = was.p, c = part.CFrame, t = part.Transparency })
			end
		end
		for _, item: any in workspace:GetDescendants() do
			if not first[item] and known(item) and #more < 250 and item.Transparency < 0.98 then
				local model = item:FindFirstAncestorOfClass("Model")
				local body = false
				while model do
					body = body or bodies[model] == true
					model = model:FindFirstAncestorOfClass("Model")
				end
				if not body then
					local mesh = item:FindFirstChildOfClass("SpecialMesh")
					table.insert(more, {
						k = if item:IsA("WedgePart") then "wedge" elseif item:IsA("CornerWedgePart") then "corner" elseif item.ClassName == "Part" and item.Shape == Enum.PartType.Ball or (mesh and mesh.MeshType == Enum.MeshType.Sphere) then "ball" elseif item.ClassName == "Part" and item.Shape == Enum.PartType.Cylinder then "cylinder" else "block",
						s = item.Size, c = item.CFrame, rgb = rgb(item.Color), m = item.Material.Name, t = item.Transparency,
					})
				end
			end
		end
		now.screen = screen(player, eyes)
		say("shot", { at = at, camera = camera.CFrame, fov = camera.FieldOfView, view = { camera.ViewportSize.X, camera.ViewportSize.Y }, people = people, changed = changed, more = more, screen = now.screen })
	end
end

return Shots
