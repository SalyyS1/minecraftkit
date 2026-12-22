# MCKit shader self-test (about four minutes)

The effects were tested on software rendering only. You can help with a real graphics card: run one function, film the screen, send the film and five facts.

## Before

1. Minecraft Java 1.21.11, a new creative world, cheats on, empty inventory.
2. Put `server-effects-demo.zip` into the world's `datapacks` folder and `server-effects-pack.zip` into `resourcepacks`. Switch the pack on.
3. Leave and open the world once, so that the demo's dimension loads. A yellow "experimental" question is normal.
4. Options, Accessibility: Distortion 100 %. Options, Video: GUI scale 3, Clouds on. Close other overlays.

## Run

1. Start the recording and press F3 for two seconds, so that card and driver are in the film. Close F3.
2. Type `/function seasons:fx/selftest`. You arrive in an arena. Look straight ahead and do not move.
3. The name and number of every effect are above the hotbar, for the HUD in the chat. For `armor/...` and `glow/...` press F5 twice.
4. The chat says "Self-test finished". Stop the recording.

## Look for

| Part | Right | Wrong |
| --- | --- | --- |
| Any | sharp pixels, calm edges | flicker, black or white squares, lines between tiles |
| `text/...` | readable, moves or changes colour | a line that is missing or in another place |
| `hud/on` | wooden plate lower left, two tags lower right, hammer bar on top | parts shifted by a pixel or more, torn pictures |
| `overlay/...` | middle and hotbar stay free (except wipes and fades) | whole screen covered, a coloured strip at one edge |
| `world/...` | lies on the floor or stands in front of you, one pixel size | swims when you look around, jagged noise |
| `item/...`, `armor/...` | small glowing parts | whole item bright, transparent or missing |
| `glow/...` | moving outline colour | plain black, blue or gray outline |
| `sky/...`, `mood/...` | sky and fog change together | hard line at the horizon, default sky |
| Loading the pack | no message | "Failed to load resource pack" or a purple and black screen |

## Report

- Graphics card and driver version (F3, right side), operating system
- Mods with versions (Sodium, Iris, others), or "none"; shader pack on or off
- Numbers of the steps that looked wrong, with one sentence each
- The film, or screenshots of these steps
- If the pack did not load: the lines with `mck` or `Couldn't compile` from `logs/latest.log`
