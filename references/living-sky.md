# A living sky

Sky, fog, sunrise, clouds, stars, light, air particles, weather and music that change over the whole day, in plain Minecraft Java 1.21.11, 26.3 and 26.4. The tool is `scripts/sky_kit.py`. Data pack plus an optional resource pack with an own sun and eight moons. No mod, no plugin, no shader; works on Paper and vanilla for everybody in the dimension.

Read this for: "make the sky more beautiful", "morning mist", "red evening", "aurora", "storm when the boss comes", "every day another weather", "a dead / underwater / festival world".
Painted nebulae, planets or a moving aurora curtain need a core shader: `references/core-shader-effects.md`, `sky_moods`.

## Pick the way

| The user wants | Use | Restart |
|---|---|---|
| One mood for a whole world | `make OUT --moods ember_dusk` | once |
| Several, switched by command or event | `make OUT --moods a,b,c` | once, switching is live |
| Another mood in one district, the rest normal | `"areas"` in a config | once, on and off are live |
| A lobby or arena dimension with its own sky | `"create": "void"` or `"flat"` | once |
| The sky of an own map dimension | `attach` on its dimension type, then `make` with `"dimension"` | once |
| Two dimensions with different moods | run `make` twice, other `--namespace` and dimension | once |

A sky is part of the world registries. **`/reload` never loads or changes it**: restart, and players join again. Test on a copy of the world first; Mojang marks timelines as experimental.

## Work

1. `sky_kit.py list` shows the finished moods. Choose from the words of the user; ask nothing that a picture answers better.
2. `sky_kit.py look day.png --moods NAME` draws the day from midnight to midnight, `--at 17:50` the view of a player: towards the sun, at night towards a strong glow or the moon; `--face west` turns him. **Look at it**, then change colours. The preview follows the game's renderer, only the land is a stage set.
3. `sky_kit.py make OUT --moods NAME`, with `--language vi` when the players are Vietnamese (menu, tooltips, messages). Copy `OUT/sky-datapack.zip` to `world/datapacks`, send `OUT/sky-resourcepack.zip` as server pack, restart.
4. In the game: `/function sky:menu` opens a menu with all moods and hours.

**Version.** `make` writes for 1.21.11. For another server add `--mc 26.3`, or `--mc all`: one pair of packs for 1.21.11 and everything after it. The old form stops a server of 26.1 or later at the start, because timelines need a clock there. From 26.1 on lamps and the dark have a colour of their own, and every mood uses it: gold lanterns in the festival, cold ones in the storm, blue-green light under water. 1.21.11 does not know this and never sees it.

| Mood | Show hour | What it is |
|---|---|---|
| `jade_morning` | 06:40 | mist over rice fields that lifts at nine, jade sky, fireflies in the evening |
| `monsoon` | 14:00 | bright humid morning, heavy rain from one to five, apricot evening |
| `ember_dusk` | 17:50 | an evening that starts at three, vermilion to wine, ash |
| `aurora_winter` | 22:15 | short pale day, long blue night with a green and violet glow **low on the horizon**: west before midnight, east after it. Not a moving curtain; say so before the user expects one |
| `moon_festival` | 20:30 | honey-coloured day, indigo night, huge golden moon with the banyan in the east |
| `storm_front` | 13:00 | sick yellow morning, thunder from 12:30 to 18:00, rain until 20:00 |
| `dead_world` | 15:30 | brown-black sky, bone horizon, stars at noon; at night the broken moon |
| `sunken_city` | 11:00 | under water without water: near blue fog, light that ripples |
| `clear_day` | 09:00 | the ordinary day, to return to after an event |

## Commands in the game (operator, console, command block, or a plugin through the console)

| Command | Does |
|---|---|
| `/function sky:scene/NAME` | **for events**: the mood changes behind mist, then the sun runs to the show hour of the table; eight to seventeen seconds, at any time of day |
| `/function sky:mood/NAME` | only the mood: mist closes, it changes, mist opens; seven to nine seconds; the hour moves on by up to twenty minutes on the clock |
| `/function sky:now/NAME` | at once, for scenes that are hidden anyway |
| `/function sky:hour/dusk` | the sun runs there, two to nine seconds (dawn, morning, noon, dusk, night, midnight) |
| `/function sky:hold`, `sky:go` | stop the hour, let it run; may be said during a change |
| `/function sky:menu` | all moods at their show hour, all hours, stop and go; a second page keeps the hour |
| `/function sky:random`, `sky:every_day/on` | a random mood now, or a new one after every night |
| `/function sky:area/NAME/on`, `off` | an area; it force-loads its chunks for about a second and releases them, so nobody has to stand there |
| `/function sky:remove` | gives clock and weather back; then take the pack out and restart |

**Storm for a boss.** On spawn, from the console: `function sky:scene/storm_front`, then `function sky:hold`. On death: `function sky:go`, then `function sky:mood/NAME`.
Never `mood/storm_front`: it keeps the hour, and a boss at nine in the evening gets a dull sky without a drop. Without `hold` the thunder ends about four minutes later, when the clock reaches six.

`/time set`, beds and `/time add` keep working: the hour is taken over, the mood stays.

## Config

```json
{"namespace": "sky", "dimension": "minecraft:overworld", "moods": ["jade_morning", "storm_front",
   {"name": "rose_garden", "day": ["#9fc4d8", "#ffe9dc"], "dusk": ["#a04a6c", "#ffb08a", "#ff7a5a"], "night": ["#1c1430", "#3a2748"]},
   {"name": "late_ember", "like": "ember_dusk", "haze": "00 180", "weather": {"20": "rain", "23": "clear"}, "hour": "21"}],
 "language": "en", "start": "jade_morning", "day_minutes": 40, "blend_seconds": 6, "every_day": false, "weather": true, "sun": "gold",
 "areas": [{"name": "market", "mood": "moon_festival", "at": "20:30", "from": [0, 60, 0], "to": [60, 110, 60], "restore": "minecraft:plains"}]}
```

`"language"`: `en` or `vi`. An own mood gets its button text from `"title"` and `"about"`, each a text or `{"en": "...", "vi": "..."}`.
`"hour"` is the show hour of an own mood; it must lie in the hours that show its idea. `check` warns about a rain mood with a dry show hour.

An own mood in the short form: `dawn`, `day`, `dusk`, `night`, each `[sky, horizon]` or `[sky, horizon, glow]`; `day` and `night` are required. Or start from a finished mood with `like` and replace single curves:

| Curve | Value | Good to know |
|---|---|---|
| `sky`, `horizon` | colour | horizon is the fog. Keep it lighter than the sky by day |
| `glow` | colour with percent | fan around the rising and setting sun; also tints the fog on that side. At night it can be an aurora |
| `clouds`, `cloud_height` | colour with percent, height | low clouds (118 to 140) press, high ones open. Clouds pass through mountains |
| `haze`, `near` | blocks | where the fog is solid, where it starts. 120 is mist, 300 a soft distance, 1024 none |
| `light`, `bright` | colour, 0 to 1 | light on all blocks. Below 0.2 nobody sees anything |
| `stars` | 0 to 1 | the game squares it: 0.5 looks like a quarter |
| `lamps`, `dark` | colour | **26.1 and later only.** Colour of all torches and lanterns on the screen (one part of it should be `ff`, normal is `#ffd88c`), and what is left where no light reaches (normal `#0a0a0a`; above `#303030` caves are no longer dark) |
| `particles` | `{"18": [["firefly", 0.002]]}` | chance per tried block; 0.001 to 0.01 |
| `weather` | `{"13": "rain", "17": "clear"}` | real weather, also wets farmland and puts out fire |
| `music`, `sound` | sound event | `sound` is a loop such as `ambient.underwater.loop` |
| `grass`, `leaves`, `dry_leaves`, `water`, `water_fog` | colour | areas only |
| `moon` | plain, festival, halo, torn, ripple, broken, ice_crescent, jade, blood | needs the resource pack, otherwise the player sees one of the ordinary phases |

A curve is `"06:30 #7fc2b4, 12 #63b5c0"`. The last entry blends back into the first. `sun`: gold, pale, star, ring.

## Taste

- One idea per mood, said in one sentence before the first colour. "Orange sky" is no idea; "evening starts at three and burns down slowly" is.
- Rhythm: let one part of the day be long and another quick. Six to eight entries per curve, placed at the turning points, not every hour.
- Noon must differ between moods as much as dusk does. Most players see noon.
- Two colour families per hour: the sky and its horizon. Glow repeats the warmer one. Purple nights with cyan glow by default look generated.
- Night: raise `bright` to 0.3 and colour the `light` instead of making the sky brighter.
- `check` warns about flat skies, black nights and jumps that read as a flash.

## Facts

Read out of the 1.21.11 server and client code. Seen in a running client on Paper: eight moods, four of them through a whole day, the change through the mist, `scene` with the rising moon, a storm with rain called at 21:00, two areas on and off, the menu and one click on it. On the server only: `/reload` during a change, hour kept, day length, `/time set`. **Not yet seen:** Clear Day, the present rain colours of Monsoon, the second menu page, several players at once, the plain Mojang server, a restart during a change; nobody has listened to music and loops. Try these on a copy of the world before you promise them.

- 45 environment attributes exist; `sky_kit.py attributes [word]` prints type, range, default and modifiers. The list was read out of the game's own registry; names, types and defaults agree with minecraft.wiki. 26.1 added three attributes and a `clock` for every timeline, 26.3 three more, 26.4 one; the same command lists them with the version from which they are allowed. A server that does not know a name refuses to start.
- Order of layers: dimension type, then biome, then timelines in the order of the list, then rain and thunder. So **a timeline without `modifier` covers the biome**. The vanilla day multiplies sky, fog, clouds and light, and therefore darkens an area by itself, but it sets sun, moon and star angle and the sunrise colour outright.
- Timelines follow the time of day (`/time`), not the age of the world. `period_ticks` may be longer than a day: that is how one pack holds many moods. Mood n owns its own days, a switch is a `/time set` by whole days. Day numbers jump because of that; do not count days with `/time query day`.
- Between two ticks the client blends all colours and distances, so slow curves are smooth at any frame rate. Near a border between biomes it blends over about ten blocks.
- Keyframes must be in order. Colours blend per channel; angles, distances and strengths as numbers; particles, music, sound and moon phase jump.
- Rain mixes 75 % grey into the sky and halves the fog colour, thunder takes 94 % and three quarters. Colours for wet hours must be much brighter than the picture you want. The kit's rain moods already are; with `"weather": false` and in areas, where no rain comes, the kit darkens these hours itself.
- Rain and thunder need five seconds to come up. While the sun runs to an hour, the kit already sends the weather of that hour, so a storm stands when the sun arrives.
- Rain also shortens the haze to `max(96, haze - 256)` blocks for players under the open sky.
- Sun and moon are added to the sky: black in the texture is invisible, and a pale sky washes them out. The moon texture is drawn mirrored. Fog never covers them; only rain hides them.
- `ambient_particles` are tried at about 1300 places around each player per tick, in every block that is not a full cube, also indoors.
- Grass, leaf and water colours belong to the biome and cannot follow the day.
- `fillbiome` changes at most 32768 blocks per command and works in steps of four blocks; the kit cuts areas into such boxes.
- A dimension with `has_fixed_time: true` and no `timelines` does not move. `attach` changes both.

## Pitfalls

The first ten were met in real tests of the kit, the others follow from the code.

| Seen | Reason | Do |
|---|---|---|
| "Failed to decode registry_data", nobody can join | a client counts every timeline and biome with a quota of 2 MB, and a keyframe counts about 260 whatever its file size. 14000 keyframes in one file were too many | the kit measures it and refuses to build; in own files split a long timeline and use fewer keys |
| Green squares float in front of the camera | `spore_blossom_air` is drawn large when it is near | use `firefly`, `white_ash`, `snowflake`, `ash` |
| The storm mood is on, but no rain | the hour is dry: moods have their weather at fixed hours | `scene/NAME` instead of `mood/NAME` |
| "Confirm Command Execution" on every button of a menu | the button ran an operator command | the kit's menu sends a trigger; do the same in own menus |
| Specks of the last mood in the picture | particles live for several seconds after a change | wait ten seconds before a screenshot |
| Storm without a drop of rain | the biome has `has_precipitation: false` (desert, savanna, many custom biomes) | paint the arena with a rainy biome first, or live with a dry storm |
| Storm is olive mud, nothing to see at 50 blocks | rain moves the start of the fog 160 blocks nearer and its end 256 | in wet hours `near` about 140 and `haze` about 480; horizon nearly white with a little blue |
| Drawn moon does not appear | the game has eight moon pictures; two moods had the same | the kit gives each drawn moon its own; `plain` yields and may show the festival moon |
| Area command does nothing | `if loaded` is true only within the simulation distance of a player | `forceload` first, test, paint, release, as the kit does. It also releases chunks you had force-loaded there yourself |
| Menu labels look switched off | grey text on the grey button | white, or a light warm tone |
| Nothing changed after `/reload` | registries load at world start | restart, join again |
| An area shows grass but not its sky | the dimension has a mood of its own, which lies above the biome | areas in a normal world, moods in their own dimension |
| Area keeps its colour at the edge | the border is blended | make the box 12 blocks larger than the place, also upwards |
| No animals or monsters in an area | its biome has no spawn list | wanted for spawns; switch the area off for survival land |
| All worlds change on vanilla | vanilla has one clock for all dimensions, Paper one per world | on vanilla use one switchable dimension |
| Lightning burns a wooden town | `thunder` is real thunder | `"weather": false`, or stop fire with a region plugin |
| Pack removed, server does not start | an own dimension still names its type | keep the pack, or remove the dimension from the world first |

The nether and the End draw no blue sky: fog, light, particles and music work there, sun, clouds and sunrise do not.

Bedrock players through Geyser do not get these skies. Players on older clients through ViaVersion see what their version knows, mostly the plain day.
