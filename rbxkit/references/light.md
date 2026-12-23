# Light

Light decides more than all pieces together. A new Roblox place has one known light, grey and flat, and players recognise it in a second. So every world here has a mood: `w:mood("golden")`. It writes `gen/light.json`, and `rbx make` puts it into the place.

## Choose by the story, not by beauty

| Mood | What one sees | For |
|---|---|---|
| `toy-day` | bright day, sky blue shadows, strong clean colours | collectors, tycoons, obbies |
| `clear-noon` | high sun, short shadows, sharp far edges | races, building, maps that must be read fast |
| `bright-jump` | pale sky, mint shadows, everything readable against the air | obbies, sport |
| `storybook` | cream light, low contrast, pale distance | pets, farms, cosy games |
| `candy-dusk` | pink and lilac sky, peach light | lobbies, dress-up, parties |
| `village-afternoon` | late sun from the side, thick cool air, first warm windows | fantasy villages, tower defence |
| `golden` | low sun, warm faces, blue shadows | islands, villages, the end of a day |
| `sea-morning` | fresh light from the side, turquoise air | fishing, boats |
| `pink-dawn` | rose shadows, haze that hides the horizon | the first minute of a story |
| `village-morning` | clear, gentle sun, soft hills | villages, farms, roleplay |
| `story-dusk` | orange edge of the sky, first lit windows | taverns, tower defence at nightfall |
| `snow-morning` | cold clean light on white ground | winter events, mountains |
| `blue-hour` | deep blue air, every lamp counts | harbours and villages by night |
| `storm` | grey green sea light, no sun | weather, survival at sea |
| `desert-heat` | white sun, ochre dust, violet shadows | western towns, canyons |
| `misty-forest` | green grey morning, trunks dissolve | survival by day |
| `campfire-evening` | violet evening, the fire is the warmest thing | the calm before the night |
| `lantern-night` | blue night, warm pools of light, fog | survival, camps |
| `moon-fog` | large moon, silver fog, black trunks | hide and seek, ghosts |
| `dark-rooms` (inside) | nearly black, only lamps | horror, escape rooms |
| `cave-glow` (inside) | blue black rock, crystals and lava light it | mines, dungeons |
| `neon-night` | violet night, two sign colours | city fights, races |
| `neon-rain` | low clouds that glow, everything mirrors | chases, detectives |
| `city-sundown` | orange between the houses, violet streets | modern cities, driving |
| `show-night` | dark blue sky, the lamps do the painting | stages, arenas |
| `clean-station` (inside) | white rooms, cool shade | stations, laboratories |
| `orbit-night` | stars, one hard sun from the side | decks and moons |
| `red-alert` (inside) | dark blue rooms, red lamps | escapes, boss rooms |
| `bright-shop` (inside) | soft light from everywhere | shops, dress-up |
| `warm-room` (inside) | lamps and fire paint, windows are blue | taverns, houses |

The styles name the moods that fit them; `rbx styles island` lists them. A game with rounds should have two: one for waiting, one for the danger. Move between them in 2 to 6 seconds on the client.

Single values change in place: `w:mood("golden", { Lighting = { ClockTime = 16.8 }, Atmosphere = { Density = 0.38 } })`. All values stand in `data/moods.json`.

## What each value does

- **`ClockTime` and `GeographicLatitude`** place the sun. In our moods the latitude is about 50 to 64, because then the sun comes from the side of the visitor (+z) and lights the fronts that look at him. With latitude 0 it passes straight overhead and every front lies in shade. Hours near 6 and 18 give long shadows. From about 18.2 to 5.8 it is night and the moon lights.
- **`Ambient` and `OutdoorAmbient`** are the colour of the shadows, inside and outside. Shade keeps half to two thirds of the light on the same ground, and only a hint of blue: strong blue in `OutdoorAmbient` turns lawns sea green. Two equal greys are what makes a place look unfinished. Too dark: raise `Ambient` by 15.
- **`ColorShift_Top`** colours the sunlight, **`Brightness`** is its strength (1 to 3). Do not lift dark rooms with `Brightness`; use `ExposureCompensation` (each whole step doubles) or `Ambient`.
- **`Atmosphere`** makes depth. `Density` 0.3 to 0.4 outside; `Haze` 1.2 to 2.3; `Color` is the colour of the sky just above the horizon, else a grey band lies over the sea. It switches the old fog values off. An `Atmosphere` made by script without colours is brown, so always set all values.
- **`Bloom`**: `Threshold` stays above 1.5 by day, otherwise white walls glow. At night 1.1 to 1.3, so that only lamps do.
- **`ColorCorrection`**: contrast up by 0.04 to 0.1, saturation by 0 to 0.06. Published games are paler than one thinks: 44 % in the middle.
- **`Clouds`** at most 0.2 `Cover` by day, or solid clouds (`clouds`) in the toy style; above 0.9 for storm.
- **`LightingStyle`** `Realistic` with `PrioritizeLightingQuality` on is what finished official templates use (ten of eleven we opened). The old names are gone: Future is Realistic, ShadowMap and Voxel are Soft ([announcement](https://devforum.roblox.com/t/3401512), 23 July 2025).

On weak phones shadows are off ([docs](https://create.roblox.com/docs/performance-optimization/improve), 18 December 2026). A place must also work without them: the shapes have to come from colour too.

## Lamps

A glowing part (`Neon`) gives no light. A light without a glowing part looks like a mistake. So every lamp piece of the kit has both, in one colour: `lamp`, `campfire`, `torch`, `wall-lantern`, `string-lights`, `neon-sign`, `candles`, `ceiling-lamp`. `light = 3` changes the brightness, `range = 40` the reach, `off = true` leaves the light away.

- At night the pools of light almost touch along the main way. Everywhere else leave dark gaps: they make the light worth something.
- One or two lights with `shadows = true` per place, a large fire or the reactor. The others without.
- Warm light where people may rest, cold light where they should not.
- Windows that glow (`inside = false`) make a house look lived in for the price of one part.
- **Dark is a colour**: walls, ground and air in one hue, the darkest twentieth of the picture at 0.03 to 0.14 (city 0.02 to 0.06), one lamp colour. Two sign colours are enough for a whole city; one shop in three has a neon sign, the others a painted board.
- A shop shines by its room, not by a glowing pane: a room of six studs behind the glass with its own lamp.

## Inside

Walls and roofs at least 1 stud thick, or the sun shines through the corners. Rooms 12 to 14 high, or the camera sits in the neck of the player. Light comes from lamps one can see, and from windows. The kit leaves houses open at the door, so daylight falls in.

## Measure the picture

`rbx look` tells you the shares; these are good values. Brightness from 0 to 1.

| Place | darkest 5 percent | middle | brightest 5 percent |
|---|---|---|---|
| sunny outside | 0.10 to 0.16 | 0.45 to 0.64 | 0.75 to 0.97 |
| dusk and dawn | 0.06 | 0.24 to 0.34 | 0.87 to 0.92 |
| warm room | 0.01 to 0.03 | 0.12 to 0.21 | 0.40 to 0.57 |
| horror | 0.04 | 0.08 | 0.24 |

Outside of horror not more than 5 percent of a picture is nearly black and not more than 3 percent is burnt white. These numbers were measured by us in official pictures of Roblox and in frames of known games, December 2026.

## When it does not look right

| What disturbs | Change |
|---|---|
| flat, like a drawing | larger difference between `OutdoorAmbient` and the colour of the sun, not more contrast |
| milky | `Haze` -0.5 or `Density` -0.05 |
| hard edge where the world ends | `Density` +0.08, a `backdrop`, `Haze` +0.5 |
| fronts of the houses are dark | more latitude, or another hour, or turn the place |
| everything glows | `Threshold` up, fewer Neon parts |
| the night is black | `ExposureCompensation` +0.2, then more lamps, then `Ambient` +15 |

The kit draws its pictures with its own renderer. It is close, but real Roblox has softer light and its own sky. When Studio is there, look once with `rbx studio`.
