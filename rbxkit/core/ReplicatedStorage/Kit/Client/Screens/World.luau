--!strict
-- @part screens/worldui | signs in the world and big enemies: a plate over a head, the bar of a boss, a price at a thing | needs ui
--
--   World.plate(model, { name = "Marta", title = "Fishmonger", icon = "fish" })                   -- a character with a name
--   local bar = World.plate(model, { name = "Reed Crab", health = 1 })   UI.set(bar, 0.4)         -- an enemy: its bar shows after the first hit
--   local boss = World.boss{ name = "Old Pike", value = 1, marks = { 0.33, 0.66 } }   UI.set(boss, 0.7)   UI.set(boss, nil)
--   World.price(part, { icon = "coin", price = 120 })
-- Answers: who is this, how strong is it still, and what does that cost?
-- Plates are never seen through walls and vanish with distance, names at 40 studs, prices at 25.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Skins = require("../Interface/Skin")

local make = Core.make

local World = {}

export type Plate = { name: string?, title: string?, icon: string?, color: any?, health: number?, far: number?, up: number? }

function World.plate(on: Instance, plan: Plate): BillboardGui
	local gui: BillboardGui = make("BillboardGui", {
		Name = "NameTag", Size = UDim2.fromOffset(200, 62), StudsOffsetWorldSpace = Vector3.new(0, plan.up or 3.2, 0), MaxDistance = plan.far or 40, LightInfluence = 0,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling, ClipsDescendants = false,
	})
	local column = Core.box(nil, nil, { Parent = gui }, { Core.list("down", 2, "center", "end") })
	if plan.name then
		Core.box(nil, 24, { Name = "Name", LayoutOrder = 1, Parent = column }, {
			Core.list("across", 5, "center", "center"), if plan.icon then Basic.icon(plan.icon, 20) else nil,
			Basic.text(plan.name, { voice = "button", size = "lead", color = plan.color or "light", outline = "ink", raw = plan.title == nil }),
		})
	end
	if plan.title then
		Basic.text(plan.title, { size = "small", strong = true, color = "light", outline = "ink", props = { LayoutOrder = 2 } }).Parent = column
	end
	local set = function(_: any) end
	if plan.health then
		local bar = Basic.bar({ value = plan.health, width = 96, height = 9, color = "bad", name = "Health" })
		bar.LayoutOrder, bar.Visible, bar.Parent = 3, plan.health < 1, column
		set = function(now: any)
			bar.Visible = now < 1 and now > 0
			Core.set(bar, now)
		end
	end
	Core.unscaled(gui)
	gui.Adornee = (if on:IsA("Model") then on:FindFirstChild("Head") or on.PrimaryPart else on) :: any
	gui.Parent = on
	return Core.settable(gui, set)
end

export type Boss = { name: string, value: number?, marks: { number }?, title: string? }

-- At the upper edge, below the goal. The pale part shows what the last seconds took. UI.set(boss, nil) takes it away.
function World.boss(plan: Boss): Frame
	local layer = Core.layer("Hud")
	local old = layer:FindFirstChild("BossBar")
	if old then
		old:Destroy()
	end
	local width = math.min(400, Core.device.units.X - 400) -- the bars of the player stand to the left of it
	local frame: Frame = make("Frame", { Name = "BossBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 6), Size = UDim2.fromOffset(width, 50), Parent = layer })
	Core.box(nil, 24, { Parent = frame }, {
		Core.list("across", 7, "center", "center"), Basic.icon("skull", 22, "light", "bad"), Basic.text(plan.name, { voice = "button", size = "lead", color = "light", outline = "ink" }),
	})
	local bar = Basic.bar({ value = plan.value or 1, height = 20, color = "bad", name = "Health" })
	bar.Position, bar.Parent = UDim2.fromOffset(0, 26), frame
	for _, mark in plan.marks or {} do
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(mark, 0), Size = UDim2.new(0, 3, 1, 0), BackgroundColor3 = "light", BackgroundTransparency = 0.35, ZIndex = 5, Parent = bar })
	end
	local ghost = make("Frame", { Size = UDim2.fromScale(plan.value or 1, 1), BackgroundColor3 = "light", BackgroundTransparency = 0.45, ZIndex = 0, Parent = bar }, { Core.corner(if Core.style.shape.small <= 3 then 1 else 0.5) })
	Core.pop(frame, 0.15)
	return Core.settable(frame, function(now: any)
		if now == nil then
			frame:Destroy()
			return
		end
		Core.set(bar, now)
		Core.pop(bar, 0.04)
		task.delay(0.5, function()
			Core.move(ghost, { Size = UDim2.fromScale(math.clamp(now, 0, 1), 1) }, "soft")
		end)
	end)
end

function World.price(on: BasePart, plan: { icon: string, price: number, up: number? }): BillboardGui
	local gui: BillboardGui = make("BillboardGui", { Name = "PriceTag", Size = UDim2.fromOffset(120, 40), StudsOffsetWorldSpace = Vector3.new(0, plan.up or 2.5, 0), MaxDistance = 25, LightInfluence = 0, Adornee = on })
	local frame = make("Frame", { Name = "NameTag", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(80, 34), Parent = gui })
	local look = Skins.now().plate(frame)
	Core.hug(frame, make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 34), AutomaticSize = Enum.AutomaticSize.X, Parent = frame }, {
		Core.list("across", 6), Core.pad(0, 13, 0, 9), Basic.icon(plan.icon, 24, look.a, look.b), Basic.text(Core.short(plan.price), { voice = "number", size = "lead", color = look.text, outline = look.outline, raw = true }),
	}))
	gui.Parent = on
	return gui
end

return World
