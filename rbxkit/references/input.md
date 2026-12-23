# Input: one action for keyboard, gamepad and finger

Read this when the player should do more than walk, jump and touch things: dash, swing, reel, place, open the map.

## First ask whether an action is needed

Most games of beginners need none. Touching a thing works on every device by itself:

| Wish | Take | Why |
|---|---|---|
| pick up, step on a pad, reach a goal | touch zones (tags `Coin`, `Checkpoint`, `Goal`) | nothing to press |
| use a thing in the world: shop, door, tree | `ProximityPrompt` (tag `Prompt`) | shows the right key, works with a finger |
| press something on the screen | `UI.button` | works with mouse, finger and gamepad |
| do something at any place, again and again | `Controls.bind` | this page |

More than three buttons beside the jump button are too many for a thumb.

## Binding

```lua
local Controls = require("@game/ReplicatedStorage/Kit/Client/Controls")
Controls.bind("dash", { "LeftShift", "ButtonX" }, { icon = "bolt", text = "Dash" }, function()
	dash()
	Controls.cooldown("dash", 4)            -- the button on the screen counts down
end)
Controls.bind("reel", { "E", "ButtonY" }, { icon = "rod", text = "Reel" }, function() pull(true) end, function() pull(false) end)   -- hold, let go
```

Order: name, keys (one for the keyboard, one for the gamepad), touch button or nil, what happens on press, what happens on release.
The touch button appears on phones and tablets only, in an arc around the jump button of Roblox, wherever that stands. `order = 1` puts it nearest to the thumb.

| Keys | Free | Taken by Roblox, the kit refuses them |
|---|---|---|
| Keyboard | E Q F R G C V X Z, LeftShift, LeftControl, left mouse button | W A S D, arrows, Space, I O, Tab, slash, Escape, F9, F11, F12 |
| Gamepad | ButtonX ButtonY ButtonB, ButtonL2 ButtonR2, ButtonL3, DPad | ButtonA (jump), ButtonStart, ButtonSelect, ButtonR3, both sticks |

Habits players bring along: E uses, Q or LeftShift moves fast, F and R belong to tools, M opens the map, the right trigger strikes.

## Showing the right key

```lua
Controls.hint("dash", 28).Parent = frame     -- a small key cap: Shift, the sign of the X button, or the word of the touch button
label.Text = `Press {Controls.text("dash")} to dash`
```

Both change by themselves when the player takes a gamepad or changes his keys. Never write a key into a text by hand: on a phone there is no E.

## Pausing, hiding, other keys

- `Controls.pause(true)` while a window is open, the camera flies or the player is dead; every true needs its false.
- `Controls.show("reel", false)` until a fish bites. A button that does nothing now should not be there.
- `Controls.change("dash", function(key, other) ... end)` waits for the next key. When another action has it, both swap. `Controls.saved()` goes into the save, `Controls.load(...)` brings it back.

## The server decides

A key only says what the player wants. The client answers at once (motion, sound, effect), sends one message, and the server checks: may he, has the rest passed, is the target near enough? A cheater presses a hundred times a second; `rate` in `Messages` stops that, the rest time must be counted on the server too.

## What it is built on

The Input Action System: `InputContext`, `InputAction`, one `InputBinding` per device ([page](https://create.roblox.com/docs/input/input-action-system), 2026-12-18). `ContextActionService` is being ended and is not used.
The device comes from `UserInputService.PreferredInput`, never from `TouchEnabled`: a laptop with a touch screen has both.
Roblox has a label of its own for keys, `InputActionLabel`. It is still a beta feature of Studio, so the kit draws its own.

Not tested by us: a real gamepad and a real phone. The place of the touch buttons is calculated from the jump button. Ask the person to press each one once on his phone.
