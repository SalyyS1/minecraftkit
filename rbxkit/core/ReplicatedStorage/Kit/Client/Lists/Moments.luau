--!strict
-- The answers to the most frequent actions as data. Feel.moment plays them.
-- Made from rbxkit/data/feel.json by "rbx effects --write". Change the table there, not here.
return {
	take = { effect = "coin", number = "gain", rumble = "click" },
	hit = { effect = "hit", stop = 0.03, shake = 0.22, flash = { "#FFF0D6", 0.035 }, push = { 0.6, 0.06, 0.12, 0.18 }, number = "plain", rumble = "soft" },
	crit = { effect = "hit", radius = 4.4, sound = "crit", stop = 0.045, shake = 0.32, flash = { "#FFF0D6", 0.05 }, push = { 1.1, 0.06, 0.12, 0.18 }, number = "crit", zoom = -1.5, rumble = "strong" },
	hurt = { sound = "hurt", shake = 0.4, tint = { "#D8262C", 0.55, 0.45 }, rumble = "strong" },
	block = { effect = "shield-hit", stop = 0.09, shake = 0.42, rumble = "strong" },
	work = { stop = 0.025, shake = 0.12, squash = 0.12, rumble = "soft" },
	finish = { effect = "rock-break", stop = 0.045, shake = 0.3, number = "gain", rumble = "strong" },
	place = { effect = "build", pop = 0.22, shake = 0.1, rumble = "soft" },
	harvest = { effect = "harvest", pop = 0.25, number = "gain", rumble = "click" },
	buy = { effect = "buy", pop = 0.2, rumble = "notice" },
	denied = { sound = "deny", shy = 0.35 },
	["level-up"] = { effect = "level-up", zoom = 4, dim = { 0.35, 0.9 }, shake = 0.2, rumble = "notice" },
	open = { effect = "chest", wobble = { 0.9, 0.3 }, zoom = -4, dim = { 0.3, 1.2 }, rumble = "notice" },
	land = { effect = "land", shake = 0.28, rumble = "soft" },
	boom = { effect = "explosion", stop = 0.04, shake = 0.75, near = 90, zoom = 3, rumble = "strong" },
	win = { effect = "win", zoom = 3, shake = 0.15, rumble = "notice" },
	lose = { effect = "lose", dim = { 0.4, 1.6 } },
} :: { [string]: any }
