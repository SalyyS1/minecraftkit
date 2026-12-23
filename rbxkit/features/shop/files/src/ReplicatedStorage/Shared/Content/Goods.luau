--!strict
-- What the shop sells. Both sides read this table, but only the server decides: the player sends nothing than the id.
-- Prices grow by about 2.7 each, so the next thing is always in reach: count how long a player needs for it, not how it looks.
-- walk: studs a second   jump: height in studs   light: reach of a lantern in studs. The best one a player owns counts.
export type Good = { id: string, name: string, about: string, price: number, icon: string, walk: number?, jump: number?, light: number? }

return table.freeze({
	{ id = "boots", name = "Quick Boots", about = "You walk a third faster", price = 15, icon = "boot", walk = 24 },
	{ id = "lantern", name = "Hip Lantern", about = "Light wherever you go", price = 40, icon = "fire", light = 22 },
	{ id = "springs", name = "Spring Shoes", about = "You jump twice as high", price = 110, icon = "jump", jump = 14 },
} :: { Good })
