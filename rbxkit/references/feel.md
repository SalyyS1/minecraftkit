# Feel: the answer to every action

Read this when an action works but feels dead, and before you call any action finished. Also for the camera: flights, shop view, boss entrance.

## One action, one call

```lua
local Feel = require("@game/ReplicatedStorage/Kit/Client/Feel")
Feel.moment("hit", enemy, { number = 12 })        -- effect, sound, stop, shake, flash, push, number, vibration in one picture
```

| The player ... | Moment | What comes |
|---|---|---|
| picks something up | `take` | small sparkle, coin sound that climbs with each one in a row, "+5" |
| hits | `hit` | stop 0.03 s, shake 0.22, flash 0.035 s, enemy jumps back 0.6 studs, number |
| hits hard or a weak point | `crit` | stop 0.045 s, shake 0.32, 1.1 studs, golden number a quarter bigger |
| is hit | `hurt` | shake 0.4, red edges for 0.45 s, no stop |
| blocks in time | `block` | stop 0.09 s, shake 0.42, ring of the shield |
| works: pickaxe, axe, hoe | `work` | the thing is pressed flat a little; effect of the tool beside it |
| gives the last blow | `finish` | stop 0.045 s, everything bursts, "+3 stone" |
| places or upgrades | `place` | dust, hammer, the house grows out by a fifth and back |
| harvests, pulls out a fish | `harvest` | snap, leaves, "+1" |
| buys | `buy` | ring in the colour of the thing, till |
| may not | `denied` | the button shakes its head for 0.35 s, dull tone; never a window |
| climbs a level | `level-up` | view opens 4 degrees, background darkens for 0.9 s |
| opens a chest or an egg | `open` | it shakes 0.9 s, harder and harder, then it opens; `effect = "egg"` for eggs |
| lands hard | `land` | dust ring, shake 0.28 |
| stands near an explosion | `boom` | everything weaker with the distance, gone at 90 studs |
| wins, loses | `win`, `lose` | a big sign, or a quiet one |

Options: `number`, `color`, `radius`, `to`, `target` (the thing, when you give only a place), `from` (where the blow came from), `strength` (0.5 = half of everything), `effect`, `after`. The table with all values is `data/feel.json`.

**Three rules decide whether it feels good.**

1. Everything starts in the picture of the press, on the device, before the server answers. The server corrects the value only. More than 0.1 s until the first answer is a fault.
2. The more often something happens, the smaller its answer.
3. With shake 0 and without sound the action must still be clear. Try both.

## Single parts

| Wish | Call |
|---|---|
| counter jumps | `Feel.pop(label)`; number runs up: `Feel.count(label, 40, 90)` |
| coins fly to the counter | `Feel.fly({ from = position, to = counter, count = 6, icon = "coin" })`, at most 10 |
| new thing grows out of nothing | `Feel.appear(model)` |
| jelly, button, box | `Feel.squash(model)` |
| before the egg opens | `Feel.wobble(egg, 0.9, 0.3, open)` |
| hit stop | `Feel.stop(0.03)`, never above 0.2; other players see nothing of it |
| number over a head | `Feel.number(model, 250, { kind = "heal" })`: plain, big, crit, gain, heal, hurt |
| screen edges, darker background | `Feel.tint(red, 0.5, 0.4)`, `Feel.dim(0.35, 0.8)` |
| vibration | `Feel.rumble("soft")`: click, soft, strong, notice. Phones and gamepads |

`Feel.squash`, `wobble`, `push` are for things that stand still. Characters get motions, see `motion-and-characters.md`.

**People who feel sick from motion.** `Comfort` asks the system of the player and the settings window (`Screens/Settings`: shake full, half, off). Shake, kicks, zoom and flights obey by themselves. Never move the view in another way, or it will not obey. A flash comes at most three times a second.

## Camera

| Wish | Call | Take it for |
|---|---|---|
| first look at the world | `CameraMoves.tour({ done = start })` | the first visit only; remember it in the save. It flies along the `View` marks of the world, far places first |
| a flight of your own | `CameraMoves.fly({ points = { { at = a, look = b, text = "The harbour" }, ... }, time = 9 })` | new area, end of a season; 2 to 5 points, below 12 s |
| in front of a counter, pet, wardrobe | `CameraMoves.show(stall, { shift = 0.3 })`, then `CameraMoves.back()` | shops, eggs; shift leaves room for the window |
| the boss comes | `CameraMoves.entrance(boss, { name = "The Tide King" })` | once per boss and round, 3.5 s |
| other angle | `CameraMoves.view("top")` | see below |
| pictures for the store page | `CameraMoves.photo({ at = a, look = b }, 40)` | hides the whole screen; `back()` ends it |

| Kind of game | View |
|---|---|
| collecting, farming, tycoon, obby, survival | `normal`: the camera players know. Change it only with a reason |
| shooter, archery | `shoulder` |
| party games on one field, football | `top` |
| tower defence, board | `iso` |
| jumping game that goes only to the right | `side` |
| horror | `first`, or normal in narrow rooms |

The player can always leave a flight: after one second by walking off or with the button "Skip". The camera comes back after a skip, a death, a lost target and a limit of time; all of it is tested. While a flight runs, stop the actions with `Controls.pause(true)` and give them back in `done`.

## Try it

1. `rbx play` finds actions without any answer.
2. Record five actions in Studio and count the pictures until each part of the answer starts. More than six at 60 per second is too late.
3. Ask one question: would I do this again just because it feels good? If not, make the answer clearer, not louder.
