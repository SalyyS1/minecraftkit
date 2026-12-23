--!strict
-- The cards of the test: lift, put down, slam. Server and both players read them.
return {
	lift = { name = "Lift", button = "Lift", keys = { "E", "ButtonY" }, order = 1, against = "nobody", time = { tell = 0.2, active = 0, rest = 0.3, again = 0 }, show = { motion = "lift", tell = { effect = "", sound = "cloth" }, fail = { sound = "deny" } } },
	put = { name = "Put down", button = "Put down", keys = { "E", "ButtonY" }, order = 1, against = "nobody", time = { tell = 0.1, active = 0, rest = 0.3, again = 0 }, show = { land = { effect = "land", sound = "wood" }, fail = { sound = "deny" } } },
	slam = {
		name = "Slam", button = "SLAM", keys = { "F", "ButtonX" }, order = 2, big = true, against = "enemies", time = { tell = 0.35, active = 0.1, rest = 0.4, again = 0 }, shape = { kind = "ring", reach = 9 },
		does = { { what = "sit", seconds = 1.2 }, { what = "push", studs = 6 } }, cost = { { what = "leans", seconds = 2.5 } },
		show = { motion = "slam", tell = { sound = "whoosh" }, land = { effect = "slam", shake = 0.4 }, fail = { sound = "deny" } }, icon = "box 12 11 10 10 1 a | line 2 18 22 18 2.4 b",
	},
	kick = { name = "Kick", against = "players", time = { tell = 1.2, active = 0.1, rest = 1, again = 1 }, shape = { kind = "cone", reach = 9, angle = 100 }, show = { motion = "swing", land = { effect = "hit" } } },
}
