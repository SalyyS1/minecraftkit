--!strict
-- People that Kit/People can dress and place.
-- Made from rbxkit/data/people.json by "rbx effects --write". Change the table there, not here.
return {
	pictures = {},
	bodies = {
		soft = { bundle = "Oakley (125)", LeftArm = 301824684, RightArm = 301825699, LeftLeg = 301825891, RightLeg = 301825492, Torso = 301826032 },
		softer = { bundle = "Claire (128)", LeftArm = 301822804, RightArm = 301823492, LeftLeg = 301823806, RightLeg = 301822975, Torso = 301824116 },
	},
	animations = {
		idle = 507766666,
		idle2 = 507766388,
		look = 507766951,
		wave = 507770239,
		point = 507770453,
		cheer = 507770677,
		laugh = 507770818,
		hold = 507768375,
		hello = 10714359093,
		shrug = 10714374484,
		shy = 10714369325,
		applaud = 10713966026,
		bored = 10713992055,
		beckon = 10713984554,
		agree = 10713954623,
		confused = 4940561610,
		salute = 10714389988,
		curtsy = 10714061912,
		fishing = 10714101749,
	},
	people = {
		{ id = "mags", name = "Mags Pollock", body = "softer", skin = "#e2ab84", face = "face-mags", shirt = "shirt-fishmonger", pants = "pants-boots", free = { shirt = 144076436, pants = 398633812 }, tint = { ["451220849"] = "#b5502f" }, idle = "idle2", hold = { { prop = "fish", hand = "Right", at = { 0, -0.35, -0.1 }, rot = { -60, 60, 90 }, size = 0.95 } }, slots = { Hair = { 451220849 } }, gestures = { "hello", "laugh", "point" }, says = { "It was swimming an hour ago. Smell it!", "That gull there owes me eleven fish. I keep a list." }, habit = { often = "drink", every = 13 } },
		{ id = "bram", name = "Bram Crumb", body = "soft", skin = "#f0c8a8", face = "face-baker", shirt = "shirt-baker", pants = "pants-baker", free = { shirt = 382538295, pants = 382537569 }, tint = { ["987022351"] = "#6b4226" }, idle = "idle", hold = { { prop = "loaf", hand = "Both", at = { 0, 0.14, -0.35 }, rot = { 0, 8, 0 }, size = 1.05 } }, scale = { width = 1.14, height = 0.98 }, slots = { Hat = { 96678446 }, Face = { 987022351 } }, gestures = { "agree", "laugh" }, says = { "Careful, it bites. The bread, I mean. It is hot.", "Friday bread is with seaweed. You look like Friday." }, habit = { often = "nod", every = 9 } },
		{ id = "fern", name = "Fern Tully", body = "softer", skin = "#9a6844", face = "face-fern", shirt = "shirt-grocer", pants = "pants-jeans", free = { shirt = 398635081, pants = 398634487 }, idle = "idle", slots = { Hat = { 116778296 }, Hair = { 376527350 } }, gestures = { "hello", "beckon", "applaud" }, hold = { { prop = "carrots", hand = "Left", at = { 0, -1.3, -0.05 }, rot = { 0, 0, 0 }, size = 0.95 } }, says = { "Three for two. Four if you smile.", "Do not look at the pumpkin. It gets nervous." }, habit = { often = "point", every = 12 } },
		{ id = "ode", name = "Pilot Ode", body = "soft", skin = "#6b4630", face = "face-harbour", shirt = "shirt-harbour", pants = "pants-smart", free = { shirt = 607785314, pants = 382537569 }, tint = { ["158066137"] = "#e9e4da" }, idle = "bored", hold = { { prop = "spyglass", hand = "Left", at = { 0, -0.1, -0.15 }, rot = { 0, 0, 0 }, size = 1 } }, slots = { Hat = { 22547651 }, Face = { 158066137 } }, gestures = { "salute", "agree" }, says = { "I bring ships home. You, you may walk.", "Seven sails. There were eight yesterday." }, habit = { often = "look-around", every = 11 } },
		{ id = "tobb", name = "Old Tobb", body = "soft", skin = "#f0c8a8", face = "face-keeper", shirt = "shirt-keeper", pants = "pants-boots", free = { shirt = 398633584, pants = 398633812 }, idle = "idle", hold = { { prop = "lantern", hand = "Left", at = { 0, -0.75, -0.05 }, rot = { 0, 0, 0 }, size = 0.95 } }, slots = { Hat = { 125886373 }, Face = { 461493477 } }, gestures = { "agree", "point" }, says = { "Fog tonight. Stay where I can see you.", "One light is mine. If you see two, come to neither until I shout." }, habit = { often = "look-around", every = 8 } },
		{ id = "ruk", name = "Ruk Anders", body = "block", skin = "#c98f63", face = "face-smith", shirt = "shirt-smith", pants = "pants-work", free = { shirt = 144076358, pants = 144076760 }, idle = "idle2", hold = { { prop = "hammer", hand = "Right", at = { 0, 0, 0 }, rot = { -90, 0, 0 }, size = 1 } }, scale = { width = 1.12, height = 1.04 }, slots = { Face = { 158066137 } }, gestures = { "shrug", "agree" }, says = { "Bent? No. Characterful.", "Tell the ram I have a hinge for its door." }, habit = { often = "chop", every = 15 } },
		{ id = "pim", name = "Pim Selvage", body = "soft", skin = "#e2ab84", face = "face-tailor", shirt = "shirt-tailor", pants = "pants-smart", free = { shirt = 382537702, pants = 382538503 }, tint = { ["4637254498"] = "#8a6a50" }, idle = "agree", slots = { Hair = { 4637254498 }, Face = { 62690529 } }, gestures = { "shrug", "applaud", "curtsy" }, hold = { { prop = "scissors", hand = "Right", at = { 0, -0.15, -0.1 }, rot = { -90, 0, 0 }, size = 0.95 } }, says = { "Arms up. No, higher. Now laugh. Perfect.", "Your left leg is braver than your right one." }, habit = { often = "give", every = 12 } },
		{ id = "ilse", name = "Doctor Ilse Quill", body = "softer", skin = "#f0c8a8", face = "face-curator", shirt = "shirt-curator", pants = "pants-skirt", free = { shirt = 398634295, pants = 398633812 }, tint = { ["451221329"] = "#cfd0dc" }, idle = "idle", slots = { Hair = { 451221329 }, Face = { 11884330 } }, gestures = { "point", "confused", "shy" }, hold = { { prop = "glass", hand = "Right", at = { 0, -0.15, 0.1 }, rot = { -90, 0, 0 }, size = 0.9 } }, says = { "Please touch nothing. Except the crab. He insists.", "This spoon is four hundred years old. That one is mine." }, habit = { near = "no" } },
		{ id = "sol", name = "Sol Marrow", body = "soft", skin = "#9a6844", face = "face-explorer", shirt = "shirt-explorer", pants = "pants-short", free = { shirt = 398633584, pants = 382537806 }, idle = "idle2", slots = { Hat = { 45941192 }, Neck = { 99860652 } }, gestures = { "point", "beckon", "hello" }, hold = { { prop = "chart", hand = "Left", at = { 0, -1.25, -0.15 }, rot = { 0, 0, 0 }, size = 0.95 } }, says = { "The map says no. I say soon.", "I was lost four times this week. My best week so far." }, habit = { often = "point", every = 14 } },
		{ id = "kit", name = "Kit", body = "block", skin = "#e2ab84", face = "face-kid", shirt = "shirt-deckhand", pants = "pants-sailor", free = { shirt = 144076436, pants = 382537806 }, idle = "idle", scale = { width = 0.84, height = 0.76, head = 1 }, slots = { Hat = { 63642258 }, Hair = { 62234425 } }, gestures = { "cheer", "hello", "laugh" }, hold = { { prop = "bell", hand = "Right", at = { 0, -0.15, 0.95 }, rot = { -90, 0, 0 }, size = 0.85 } }, says = { "Can I ring the bell? Can I? Can I?", "I was not ringing. It fell. Eleven times." }, habit = { often = "wave", every = 7 } },
	},
} :: { [string]: any }
