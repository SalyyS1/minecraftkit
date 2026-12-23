--!nonstrict
-- The globals of a script inside the stand-in server of the kit, for scripts/luau/play-rules.luau. It is loaded there once per side.
return {
	game = game, workspace = workspace, task = task, typeof = typeof, type = type, os = os, print = print, warn = warn, Instance = Instance,
	Vector3 = Vector3, CFrame = CFrame, Enum = Enum, Random = Random, RaycastParams = RaycastParams, OverlapParams = OverlapParams,
	Color3 = Color3, UDim2 = UDim2, UDim = UDim, Vector2 = Vector2, NumberRange = NumberRange, NumberSequence = NumberSequence, ColorSequence = ColorSequence,
	BrickColor = BrickColor, Region3 = Region3, PhysicalProperties = PhysicalProperties, Font = Font, Ray = Ray,
}
