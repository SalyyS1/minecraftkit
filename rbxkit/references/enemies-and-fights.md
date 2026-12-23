# Enemies, bosses, weapons

Read this when something chases, bites, shoots or is hit. How figures move and look: `motion-and-characters.md`. How a hit feels: `feel.md`.

## Which way for the enemies?

| How many at once | Take | Note |
|---|---|---|
| one monster in a house, a pet, up to 30 | a figure with `Walker` | finds doors and stairs |
| 30 to 300 in the open | `Crowd` | numbers on the server, bodies on the devices |
| hundreds along a way | `Waves` | tower defence, parade |
| something that only blocks or pushes | `Movers` or a mark `Kill` | no thinking at all; right for obbies |

Take the simplest that does it. A slime that hops along a line is more fun than a clever knight who stands still.

## The chaser: one monster, follows a player

```lua
local Damage = require("@game/ServerScriptService/Kit/Damage")
local Touch = require("@game/ServerScriptService/Kit/Touch")
local Walker = require("@game/ServerScriptService/Kit/Walker")

local walker = Walker.new(model)                                  -- a model with Humanoid and HumanoidRootPart
walker:follow(function() return Touch.where(target) end)          -- nil: it stands still
-- every 0.5 s: near enough? then Damage.hit(target, 20, nil, "monster")
```

Fair, and scary: it is heard before it is seen; it is a little slower than a running player; it needs a second to turn; there is a place where it cannot go. Start protection: `Damage.start({ protect = 3 })`.

## Many enemies

`Crowd.start(ENEMIES, {...})` on the server, `Bodies.start(ENEMIES)` on the device, one table for both in `Shared/Content/Enemies.luau`: life, harm, size, speed, sight, `windup` (how long the enemy shows that it will strike). Half a second of `windup` is the difference between unfair and good.

Drops and coins are given in `defeated`, on the server.

Along a way, `Waves` can do more than walk to the end: `pace` (0 sits, 0.5 slower, 1.6 in a hurry, -1 turns round), `push` (studs back), `marks` with `passed` (it is at the shelf now), `show` (a note for all devices: it holds a loaf), `base` (life of what is guarded). A thief who takes something at a mark and runs home with it is five lines, and better than one who only vanishes at the end: he can still be caught.

An attack of its own is an ability with a card, like that of a player: `Abilities.foe(one, "hind-kick")`. Everybody sees the mark, and it lands where the mark lies. Sum for the sign, price, answer: `abilities.md`.

## A boss

Three acts, each with **one** new thing. More is not remembered.

| Act | Life | What it does |
|---|---|---|
| 1 | 100 to 60 % | one strike that is shown a second before: a mark on the ground, a sound, a raised arm |
| 2 | 60 to 25 % | the same strike and helpers, or half of the floor becomes dangerous |
| 3 | below 25 % | faster, the light changes, a longer rest after each strike: the chance to win |

- Life for a fight of 60 to 120 seconds: damage of one player per second x 90 x number of players, raised when somebody joins.
- The bar at the top: `Screens/World`. The entrance: `CameraMoves`, at most three seconds, once per player.
- Everybody who helped gets something. `Damage.onDefeat` names the helpers.
- The end is the best moment: `Feel.stop`, a great effect, silence, then the music. Lines and a short film: `feel.md`, `Screens/Talk`.
- Who falls comes back near the door, not at the start of the map.

## Weapons

`Combat` decides on the server; the device only sends "I strike" or "I shoot there". Copy the messages from the head of `Combat.luau`, write the weapons into `Shared/Config/Weapons.luau`.

| | sword | rifle | cannon |
|---|---|---|---|
| seconds between | 0.5 to 0.7 | 0.1 to 0.2 | 2 to 3 |
| hits for a defeat | 3 to 5 | 6 to 9 | 1 to 2 |
| what it needs | `box`, `delay`, `push` | `range`, `spread`, `magazine`, `reload` | a slow ball that can be seen coming |

Everybody near sees a blow at the click, when it has a `delay`: `Client/Abilities.start({})` on the device draws the raised arm. Between players take a `delay` of 0.5 s at least; with 0.15 s nobody can step back. Who sits (`PlayerStates`) cannot strike.

A hit answers at once on the device of the one who hits: sound, number, a stop of 0.05 s, a push (`Feel.moment`). The server confirms afterwards.

Combos, blocks and grabs of a fighting game are large work: begin with one strike, one block and one dodge that feel good, and only then add a second fighter. Say this when somebody wants "a street fighter".

## Players against players

- Same weapons for all in the first version. No bought power.
- `Rounds` with `Damage.open(false)` in the lobby.
- Many devices, different delays: `History` judges a shot by what the shooter saw. For contests with prizes that is not enough; say so.
- Blood, real weapons and strong violence raise the age of the game (`rbx ship rating`). Sparks, paint and stars do not.

## Try it

`rbx play --fast` finds errors and forged hits, `rbx play --only abilities` tries every ability with two players. `Crowd` and `Waves` can be measured: `rbx play --only crowd`. Numbers of the fight: a rule test in `tests/` that lets a player strike in the best rhythm and prints the seconds until the boss falls. Whether it is exciting only a person can say.
