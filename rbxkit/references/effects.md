# Effects: which one, how big, who sees it

Read this when something in the game should be seen: a hit, a reward, a warning, a fire, weather. 67 effects are ready. Look before you choose:
`rbx effects` lists them by use, `rbx effects coin buy` draws them by day and by night, `rbx effects --page --open` shows all of them moving in the browser.

## Which effect for which moment

Take the first line that fits. One moment gets one effect. Everything that belongs to it (sound, shake, number) comes with `Feel.moment`, see `feel.md`.

| Moment | Effect | Good to know |
|---|---|---|
| Something will hurt here soon | `danger-zone` | always, before every blow that hurts; radius = where it hurts, time = 0.8 to 1.5 s |
| A strong blow is prepared | `charge` | on the body that prepares it |
| Swing, hit, heavy blow | `slash`, `hit`, `slam` | slash on every swing, hit only when it meets something |
| Bomb, fire, ice, lightning | `explosion`, `fire-ball`, `ice-burst`, `lightning` | fire-ball flies: `{ to = enemy }` |
| Shot, laser, tower | `shot`, `laser`, `tower-shot` | from the barrel, `{ to = enemy }` |
| A state that lasts | `burn`, `poison`, `freeze`, `shield` | on the body, `{ time = 4 }` or `:stop()` |
| No harm done | `shield-hit` | parried, blocked, safe seconds |
| Healed, back in the game | `heal`, `revive` | |
| Coin, gem, food | `coin` | many at once: `coin-magnet` |
| Bought, sold, unlocked | `buy` | at the thing, not at the player |
| Level, rank, rebirth | `level-up` | |
| Rare find | `reveal` | only below one percent, otherwise it means nothing |
| Egg, chest | `egg`, `chest` | shake it first: `Feel.moment("open", chest)` |
| Round begins, won, lost | `round-start`, `win`, `lose` | lose is quiet on purpose |
| Goal of the player | `glint` on small things, `here` over a place, `guide` from him to the goal | one at a time |
| Stage saved | `checkpoint` | |
| Appears, goes away | `puff`; for people `teleport` at both places | `blink` for a short jump |
| Plant grows, is picked | `grow`, `harvest` | grow at each step |
| Digging, chopping, mining | `dig`, `chop`, `rock-hit`, last blow `rock-break` | |
| House or wall is placed | `build` | |
| Fishing, watering | `bite`, `splash`, `pour` | pour runs while the can is tilted |
| Walking, jumping, dashing | `step`, `jump`, `land`, `dash`, `bump` | steps by themselves: `Footsteps.start()` |
| Fire, smoke, engine | `torch`, `chimney`, `engine-smoke`, `nitro` | torch with radius 2.6 is a camp fire |
| Gate to the next world | `portal` | in a frame with a dark middle |
| Moving platform, rare pet, cold air | `hover`, `aura`, `breath` | aura only for one body in ten, otherwise it is noise |
| Dangerous ground | `lava`, `swamp`, `poison-cloud` | radius = half the side |
| Mood of a place | `mist`, `fireflies`, `motes`, `rain`, `snow` | see "By itself" below |

## Playing one

```lua
local Effects = require("@game/ReplicatedStorage/Kit/Client/Effects")
Effects.play("explosion", position, { radius = 12 })                 -- everything scales with the reach, the times stay
Effects.play("buy", stall, { color = Color3.fromHex("#2FA6FF") })     -- one colour becomes the four the effect needs
local fire = Effects.play("burn", enemyModel)                         -- goes on and rides along ... fire:stop()
```

`where` is a Vector3, a CFrame, a part, a model or an Attachment. In code of your own actions add `mine = true`: they are never thinned out.
`Effects.prepare({ "explosion", "level-up" })` while the world loads, so that the first one comes without a pause.

**The device draws, the server only tells.** Whoever acts sees his effect in the same picture, without waiting. After the server has accepted the action, it tells the others:

```lua
local EffectsRelay = require("@game/ServerScriptService/Kit/EffectsRelay")
EffectsRelay.start()                                                              -- once in Main.server; Effects.start() once in the client
EffectsRelay.play("explosion", position, { radius = 12, except = player })        -- he has drawn it already
EffectsRelay.play("danger-zone", spot, { radius = 9, time = 1.2 })                -- warnings go the reliable way
```

Never make a message with which a device can show an effect to everybody. A cheater would fill all screens with it.

**By itself.** `Ambient.start({ place = "place-hearth", weather = "rain" })` once in the client. Then any part or model of the world with the tag `Effect` and the attribute `Effect = "torch"` burns, without code. `EffectRadius` and `EffectColor` change it. Rain and snow stop under a roof.

## What it costs

The kit takes care of these; know them when you write your own.

| Limit | Value | Where it comes from |
|---|---|---|
| Draw calls of one effect | 8 | one emitter is one draw call (staff, devforum 5016333, 2026-12-05); the 8 is our own careful number |
| Particles of one effect at once | 80 | our own number |
| Particles per second and emitter on phones | 100 | particle page of the docs, 2026-12-18 |
| All effects together | 48 draw calls, 500 particles | our own numbers; lasting effects get at most 60 % of it |
| Far away | full to 60 studs, light to 120, then nothing | warnings are always drawn |
| Weak phones | since August 2026 Roblox does not thin out particles there any more (devforum 4834736) | the kit plays the light version by itself when pictures take longer than 22 ms for a second |

The own numbers have not been tried on a real cheap phone yet. Say so, and ask the person to play ten minutes on the oldest phone in the house.

## Why an effect looks right

1. **Three times in one**: a flash (below 0.1 s), a body (0.2 to 0.5 s), something that stays (1 s or more: smoke, chips, cracks).
2. **It has a body by day.** Pure light disappears on bright ground. At least one layer without `LightEmission`, or a solid ring or chips.
3. **The ring ends where the harm ends.** Players learn the reach from it. `radius` is that number, so it comes from the same config as the damage.
4. **One colour per side or element**, the same everywhere. Red belongs to danger.
5. **The more often, the smaller.** A coin every second may take 0.4 s and a hand's width.
6. **Never more than three bright flashes in a second.** It can hurt people. The check measures it.

## An effect of your own

First try a ready one with another colour and radius. When the game needs its own sign (its boss, its magic), write it like those in `data/effects.json` of the kit, one layer per line:

```json
{ "effects": [ { "id": "bubble-hit", "name": "Bubble hit", "use": "water gun meets a body", "see": "blue splash with rising bubbles", "kind": "small", "group": "fight", "radius": 3, "time": 1, "sound": "bubble",
  "colors": { "pale": "#E8FAFF", "full": "#4FC3F7", "deep": "#2A7FC0", "dark": "#164060" },
  "layers": [
    { "name": "flash", "class": "ParticleEmitter", "picture": "glow", "Emit": 1, "Lifetime": 0.08, "Radius": [[0, 1], [1, 1.6]], "Speed": 0, "Color": "pale", "Transparency": [[0, 0.1], [1, 1]], "LightEmission": 0.7 },
    { "name": "drops", "class": "ParticleEmitter", "picture": "glow", "Emit": 9, "Way": "all", "Speed": [6, 12], "Lifetime": [0.4, 0.7], "Drag": 2, "Acceleration": [0, -30, 0], "Radius": [[0, 0.3], [1, 0]], "Color": "full", "Transparency": 0 },
    { "name": "ring", "class": "Ring", "Lifetime": 0.3, "Radius": [[0, 0.4], [1, 3]], "Width": [[0, 0.5], [1, 0]], "Dir": [0, 0, 1], "Color": "full", "Transparency": [[0, 0.1], [1, 1]] }
  ] } ] }
```

`rbx effects --own ./world/effects.json bubble-hit` draws it, `rbx effects --own ./world/effects.json --check` measures it. Look at the picture, name the weakest thing, repair, at least three rounds. Then give the same table to `Effects.start(own)` in the client and `EffectsRelay.start(own)` on the server.

Layers: `ParticleEmitter`, `Ring`, `Disc`, `Ball`, `Box`, `Beam`, `Arc`, `Bolt`, `Pieces`, `Cracks`, `Crystals`, `PointLight`, `Highlight`. Pictures: `glow`, `ring`, `wave`, `fire`, `flames`, `puff`, `soot`, `star`, `square`; they ship with every Roblox, nothing is uploaded. How the words are meant stands at the top of the file.

## When it goes wrong

| What one sees | Cause |
|---|---|
| Twice as big as planned | `Size` of an emitter is half the width. In our tables `Radius` is what one sees |
| Nothing at all | a flat particle with speed 0, or a curve that does not run from 0 to 1 |
| It ends with a cut | let `Transparency` reach 1 or `Radius` reach 0 |
| Good at night, gone by day | only light, no body |
| A trail tears off behind a moving thing | emitters that live must not be moved; ride along with `where = part` |
| Others see nothing | `EffectsRelay.start()` on the server or `Effects.start()` in the client is missing |
| A name is refused | `rbx check` names the line and the nearest name |

The sheet follows the light rules of Roblox as measured in the research (average error 15 of 255). It is close, not the same: look once in Studio before a release.
