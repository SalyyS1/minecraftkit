# Motion and characters: people, pets, enemies that live

Read this when a figure stands like a doll, when a player should do something with his body, or when pets, shopkeepers and enemies come into the game.

## What kind of body

| Body | Take it for | Motion |
|---|---|---|
| the avatar of the player | players, always. They bring it themselves, never replace it without asking | Roblox plays walking, jumping, climbing. The kit lays waving, carrying, swinging on top |
| dressed person (`People`, mark `Npc` with `Id`) | shopkeepers, guides, everybody one talks to | Roblox's own animations; `Motion` turns the head and talks |
| creature (`People`, `Figures.make`) | pets, guests, enemies with a joke | `Motion`: gait, blinking, own poses |
| figure of parts (`w:put("person", ...)` of the world kit) | crowds, people far away | everything by `Motion` |
| rig with a Humanoid | an enemy that must climb or be pushed | server moves it, `Motion` for the pose. Expensive: we stay below 20 at once |

An enemy that only follows a way needs no Humanoid. See "Many of them".

## Put somebody into the world

One way for people and creatures: a mark in the world, one line on the server, one on the device.

```lua
w:mark("Npc", { x = 12, z = -4, turn = 180, Id = "bram" })                -- ./world/make.luau; Quiet = true: only looks, says nothing
People.start()                                                              -- server, Kit/People: dresses or makes who belongs to each mark
Figures.start()                                                             -- device: they breathe, look at players within 14 studs, greet, say their line
local cat = People.placeAsync("postcat", cframe, { size = 1.2 })            -- the same by code
```

People of a harbour town: `mags` fishmonger, `bram` baker, `fern` greengrocer, `ode` pilot, `tobb` keeper of the lamp, `ruk` smith, `pim` tailor, `ilse` curator, `sol` explorer, `kit` deckhand. They wear what Roblox gives away, so they work today. In a village of old times only `fern` and `sol` pass; the others wear jeans and prints until our own clothes are uploaded.

Creatures: `postcat` sleeps as a parcel, `gull` with a stolen sock, `teapot` with a crab in it, `snuff` soot under a candle snuffer, `wader` with the lamp of a ship for a head, `potling` and `doorram` for enemies, `plim`, `grumbolt`, `tray` for a diner in space, `dora` and `sulk` for a garden. Things to hold: `fish`, `loaf`, `lantern`, `spyglass`, `hammer`, `carrots`, `scissors`, `glass`, `chart`, `bell`.

Each of them has a story in `data/people.json` and `data/creatures.json`: what they want, what they do all day, what they hold and why, where they belong. Read it before you place somebody, and build the place from it: the pilot stands at the end of the pier because he waits for ships. The habit is what players see of it, and it happens by itself: the postcat plays parcel when nobody is there, the crab shuts its lid when somebody comes too close, the baker nods over his bread.

Until their meshes are uploaded they stand there in eggs, cans and boxes. That is good enough to play and not good enough for a store page.

An own person is one entry like those in `data/people.json`: `People.start({ people = { … } })`. Write the story first, in five lines: wants, day, holds and why, habit (`often = "nod", every = 9`, or for creatures `near = "hide"`, `alone = "sleep"`), one line nobody else would say. Clothes, thing, pose and place follow from it; what contradicts it goes. The outline has to tell the job: a hat or hair, one big thing in the hand, two strong colours, nobody dressed like his neighbour. Put people behind or beside something, a table or a barrel; on empty ground they look lost. Take only clothes whose author is the account Roblox, no film or brand items, none of other players.

```lua
Figures.npc(marta, { lines = { "Fresh fish!", "New rods today." }, talk = openShop })     -- or the attribute Lines = "Fresh fish!|New rods today."
Figures.say(marta, "The perch are back.", 3)                                                -- a bubble, letter by letter
```

Attributes: `Lines`, `Idle` (another standing motion: `sad`, `sit`, `hold`), `Front = "back"` when the figure looks the wrong way.
Longer talks with answers belong into the window `Screens/Talk`. One bubble has at most two lines of 24 letters.

A face for a window: `Talk.say{ name = "Marta", who = marta, mood = "happy", words = … }`, or `Portrait.make("teapot", { mood = "shy", size = 76 })` anywhere else. It is the figure itself through a small camera, always the same light and cut. Moods: `calm`, `happy`, `sad`, `angry`, `surprised`, `shy`. Creatures move lids and brows, dressed people only the head: their face is a picture.

What makes a person believable: he breathes, he notices you, his feet fit his speed, and he says something that fits this place.

## Motions

```lua
local Motion = require("@game/ReplicatedStorage/Kit/Client/Motion")
local body = Motion.on(model)            -- a figure of parts, a character, an animal
body:play("wave")                        -- once, on top; the legs go on with what they do
body:hold("carry", true)                 -- until hold("carry", false)
body:walk(12)                            -- studs per second; 0 = stands
body:look(player.Character)              -- never further than a neck can turn
```

Creatures obey the same words. `body:hold("sleep", true)` takes a pose of their own: `sleep`, `leap` (postcat), `hide`, `peek` (teapot), `whisper` (dora), `away` (sulk), `charge` (doorram), `reach` (wader). `play("swing")` strikes, `play("hurt")` throws them back. From the server to everybody: the attributes `Pose`, `Talking`, and `Hit`, `Strike`, `Fallen` with the server time.

| Wish | Motion |
|---|---|
| stands, looks around, bored | `idle`, `look-around` |
| goes, runs, jumps, falls | `body:walk(speed)`; `jump`, `fall` |
| sits, kneels | `sit`, `kneel` |
| greets, shows the way, agrees, refuses | `wave`, `point`, `nod`, `no` |
| talks, hands over, eats or drinks | `talk`, `give`, `drink` |
| happy, applause, party, lost | `cheer`, `clap`, `dance`, `sad` |
| carries something, holds a tool | `carry`, `hold` |
| takes something heavy onto the back, walks bent under it, slams it down | `lift`, `haul`, `slam` |
| sword, axe or pickaxe, hoe, fishing | `swing`, `chop`, `dig`, `cast`, `reel` |
| is hit | `hurt` |
| ghosts and drones, pets on the way, animals at rest, birds that eat | `float`, `hop`, `breathe`, `peck` |

All of them move in the browser: `rbx effects --page`, "Motions". The blow of `swing`, `chop`, `slam`, `dig`, `cast` lands after `Motion.hitAt(name)` seconds. That is the moment for `Feel.moment`:

```lua
Motion.on(character):play("chop")
task.delay(Motion.hitAt("chop"), function() Feel.moment("work", tree) end)
```

For real animations (a dance of ten seconds, a creature with six legs) use the Animation Editor, "Generate R15 animation" in Studio or Blender. They have to be uploaded, and they belong to the account that uploads them: a group game needs them in the group.

## Pets

```lua
player:SetAttribute("Pets", "cat,dragon")     -- the server, from his save; at most four are shown
Figures.pets()                                -- once in the client: draws the pets of all players
```

Every creature can be a pet too: `"postcat,snuff"`. Made only for this, of simple shapes: `cat`, `dog`, `bunny`, `chick`, `slime`, `dragon`, `ghost`, `robot`. They follow 3 studs behind, hop, look at their owner when he stands, need no physics and cost the server nothing.
More kinds by colour: `Figures.make("cat", { main = Color3.fromHex("#8C7BE0") })`. New ones are a list of simple shapes in `data/figures.json`.
A pet reads from ten studs away when its head is half of its height, its eyes are big and low, and one sign tells its kind (ears, crown, horns).
For the finished look take a real mesh with a free licence, see `free-assets.md`; `Motion` moves a model whose parts are called Head, Body, Leg, Tail.

## Many of them

The server keeps numbers, every device draws. For enemies that come in waves (`Waves`) or hunt players (`Crowd`) the core has the drawing part ready, it only asks for a look:

```lua
Bodies.start({ walkers = WALKERS, make = function(kind) local model = Figures.make(LOOKS[kind]) Motion.on(model) return model end,
	on = { hurt = function(one) Feel.squash(one.model) end, down = function(one) Effects.play("puff", one.model) end } })
```

For single walkers, animals, a parade:

```lua
Figures.march(model, points, began, 9, arrived)       -- place = way at (server time - began) x speed, on all devices the same
Figures.stroll(model, { a, b, c }, { speed = 6 })     -- a guard on his round, also from the server clock
```

The server calculates `march` with the same `Sums.along(points, far)` (`Kit/Client/Sums`, pure numbers, works on both sides) who is in reach of a tower. It never asks a device where an enemy is.

## The joints of 2027

From **18 February 2027** all R15 avatars have the new joints, without a way out ([post](https://devforum.roblox.com/t/5011479), 2026-12-01). Many scripts from videos and forums stop working then.

| Old | Now |
|---|---|
| `Motor6D` on avatars | `AnimationConstraint`: `limb:FindFirstChildWhichIsA("AnimationConstraint")` |
| writing `C0` or `C1` | they can only be read. Write `joint.Transform`, after the Animator, in `RunService.PreSimulation` |
| moving `Attachment.CFrame` | never: it breaks the fitting of animations to other bodies |
| sending poses to the server | send what they come from (a direction, a target); each device makes the pose itself |
| `character:BreakJoints()` for falling apart | `CharacterBreakJointsOnDeath = false`, then `IsKinematic = false` on the joints |

`Motion` does all this. `rbx check` finds the old way in scripts ([page](https://create.roblox.com/docs/animation/procedural-animation), 2026-12-18).

## When it looks wrong

| What one sees | Cause |
|---|---|
| Feet slide | the motion does not know the speed: `body:walk(speed)` instead of `play("walk")` |
| Figure looks away from people | its front is +Z without a face on it: attribute `Front = "back"` |
| Arms of a player shake or drift | a second script writes `Transform` too, or writes in `RenderStepped` |
| A creature glides stiffly | nobody called `Motion.on(model)` on this device, or `Figures.start()` is missing |
| A person never comes | Roblox did not answer for its clothes; the output of the server says `[People]`. Players without a network see the mark empty |
| Limbs of a figure do not move | parts need the names Head, Arm, Hand, Leg (LeftArm and so on work too) |
| Pet stands in a wall | the ground is not found: `CanQuery` must be on for the ground |
