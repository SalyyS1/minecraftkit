# A Living Sky

Nine skies for plain Minecraft Java 1.21.11, each with its own whole day: colours of sky and fog, sunrise, clouds, stars, light, particles in the air, music and weather. Switched by one command while the server runs. One data pack, one small resource pack for the sun and the moons. No mod, no plugin, no shader.

## Cài nhanh (tiếng Việt)

1. Sao lưu world. Chép `sky-datapack-vi.zip` vào `world/datapacks`. Chỉ dùng một trong hai bản `vi` và `en`.
2. **Khởi động lại server.** `/reload` không nạp được bầu trời.
3. Cho người chơi tải `sky-resourcepack.zip` (`resource-pack=` trong `server.properties`). Không có cũng chạy, chỉ là mặt trời và mặt trăng vẫn như cũ.
4. Gõ `/function sky:menu` để chọn trời. Boss ra thì cho plugin gọi `function sky:scene/storm_front` rồi `function sky:hold`; boss chết thì gọi `function sky:go` và `function sky:mood/jade_morning`.

## Install

1. Make a copy of your world. Copy `sky-datapack-en.zip` into `world/datapacks`. The `vi` file is the same sky with a Vietnamese menu; use one of the two.
2. **Restart the server.** `/reload` is not enough, the game reads skies only when the world starts.
3. Give `sky-resourcepack.zip` to the players (`resource-pack=` in `server.properties`). Without it everything works, only sun and moon stay the ordinary ones.

## Use

| Command | What happens |
|---|---|
| `/function sky:menu` | a menu with all moods and hours |
| `/function sky:scene/storm_front` | the mood **at its best hour**: mist closes, the sky changes behind it, then the sun runs there. For events |
| `/function sky:mood/ember_dusk` | only the mood changes, the hour stays |
| `/function sky:now/ember_dusk` | the same at once, without mist |
| `/function sky:hour/dusk` | the sun runs to that hour; also dawn, morning, noon, night, midnight |
| `/function sky:hold` and `sky:go` | stop the hour, let it run |
| `/function sky:every_day/on` | another mood after every night |
| `/function sky:mood/clear_day` | back to an ordinary day |

| Mood | `scene` runs to | You see |
|---|---|---|
| `jade_morning` | 06:40 | mist over the fields |
| `monsoon` | 14:00 | heavy rain, from one to five |
| `ember_dusk` | 17:50 | a red evening |
| `aurora_winter` | 22:15 | a green and violet glow low in the west, not a moving curtain |
| `moon_festival` | 20:30 | the golden moon with the banyan in the east |
| `storm_front` | 13:00 | thunder until six, rain until eight |
| `dead_world` | 15:30 | a brown sky with stars by day; the broken moon stands there at night |
| `sunken_city` | 11:00 | the bottom of the sea |
| `clear_day` | 09:00 | an ordinary day; with all nine moods in one pack its nights share the festival moon, the game has room for eight |

`preview.png` shows the whole day of each one.

## A storm for a boss

From a plugin, a command block or the console. It works at any hour, also at night:

```
function sky:scene/storm_front
function sky:hold
```

It takes 8 to 17 seconds until the storm stands. `hold` keeps it: without it the thunder ends when the sky's clock reaches six in the evening, about four minutes later. When the boss is dead:

```
function sky:go
function sky:mood/jade_morning
```

Do not use `mood/storm_front` for this: it keeps the hour, and storm front has thunder only from 12:30 to 18:00.

## One district only

`fields-datapack.zip` is an example for a world that keeps its normal day: two areas of 80 blocks beside the point 0 0. Change the corners in `areas.json`, build again, restart. Then run `/function fields:area/festival/on` (it loads the area by itself, two seconds); `off` gives the biome back that `restore` names. Grass, leaves and water change their colour too. Do not combine it with the first pack in the same dimension: the big sky covers the small one.

## Good to know

- Rain falls only where the biome has rain. In a desert or savanna the storm is dark and thunders, but stays dry.
- Storm front brings real thunder. Lightning can set wood on fire: set `"weather": false` in `sky.json` for a wooden town. The sky then darkens at the same hours, without rain.
- The pack counts days in its own way. Plugins that read the day number will see it jump.
- On Paper every world has its own clock. The plain Mojang server has one for all dimensions.
- To remove it: `/function sky:remove`, take the file out of `datapacks`, restart.

## Change it

The configs are `sky.json` and `areas.json`; the tool is part of MCKit, not of this zip. In the MCKit repository run `python3 -B scripts/sky_kit.py make OUT --config sky.json` for the two packs, or `python3 -B showcase/sky/make.py` to build this whole zip again. `references/living-sky.md` explains every value.
