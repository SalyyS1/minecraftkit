# Sound: what plays when, where it comes from, who hears it

Read this when a game is silent, when music or the sound of a place is missing, or before the first upload of sounds.
103 sounds are ready, among them steps for eight grounds, the sound of six places and eight pieces of music. Listen: `rbx sounds --page --open`.

## Say this honestly

Nobody has listened to these sounds inside Roblox yet. They were chosen by name, length and tags, or made by code and measured. The person hears them in two ways:
the page in the browser plays the versions made by code, at once and without an account; Studio plays what the game will really take.

## Where a sound comes from

The game takes the first source that is there.

| | Source | Needs | Good to know |
|---|---|---|---|
| 1 | own upload | an account | its number stands in `src/ReplicatedStorage/Shared/Config/Sounds.luau` |
| 2 | free sound of the Creator Store | nothing | 123 sounds of Roblox and its partners (Pro Sound Effects, APM). Roblox: "free-to-use audio assets [...] for creators to use within their games" ([page](https://create.roblox.com/docs/audio/assets), 2026-12-18). Only inside Roblox, not in a trailer |
| 3 | file that ships with Roblox | nothing | eleven files, played faster or slower. Older names from the internet do not exist any more |
| 4 | silence | | `rbx check` and `rbx sounds --check` name those |

`rbx sounds --check` lists the sounds this game uses and their source. A sound of the store can disappear one day; then the game falls back to the next source by itself.

## Playing

```lua
local Sounds = require("@game/ReplicatedStorage/Kit/Client/Sounds")
Sounds.play("coin", position)                  -- in the world, softer far away
Sounds.play("click")                           -- in both ears
local fire = Sounds.play("fire", torchPart)    -- goes on ... fire:stop(0.4)
Sounds.music("music-island")                   -- fades over from the piece before; nil = silence
Sounds.place("place-island")                   -- the sound of the place, with quiet phases
Sounds.mute("music", true)                     -- groups: music, ambience, effects, interface, voice
```

Most sounds come without a line of yours: effects bring theirs, `Feel.moment` too, buttons and windows take them from the style, steps come from `Footsteps.start()`.
So look first whether the sound is there already. The same sound twice in one picture is played once.

## Which one

| Moment | Sound |
|---|---|
| button, switch, window | from the style (`./world/ui.json`, "sounds"); by hand `press`, `click`, `toggle`, `open`, `close` |
| not possible | `deny` |
| numbers run up, wheel turns, last ten seconds | `tick` |
| 3, 2, 1, go | `beep` three times, then `go` |
| picked up, bought, reward, level, rare | `coin`, `buy`, `reward`, `level-up`, `rare` |
| won, lost, stage saved | `win`, `lose`, `checkpoint` |
| hit, weak point, hurt, blocked | `hit`, `crit`, `hurt`, `block` |
| danger in a moment | `warn`, always together with `danger-zone` |
| the boss comes, thunder far away | `boom` |
| work | `dig`, `chop`, `mine`, `break`, `harvest`, `grow`, `pour`, `build` |
| fishing | `bite`, then `reel` while the button is held |
| letters of a dialogue | `type`, every third letter |

| Style | Place | Music |
|---|---|---|
| sunny | `place-sunny`: light wind, birds | `music-sunny` |
| island | `place-island`: slow waves | `music-island` |
| hearth | `place-hearth`: village by day | `music-hearth` |
| lantern | `place-lantern`: crickets, wind, an owl | `music-lantern`, or none: silence is stronger in the dark |
| neon | `place-neon`: far away streets | `music-neon` |
| orbit | `place-orbit`: deep hum, a signal now and then | `music-orbit` |

## Rules

1. **Loud and soft.** Effects 0.45 to 0.7, music about 0.3, a place 0.3 and less. Music never covers a warning: explosions and voices push it down by themselves.
2. **Never the same twice.** Frequent sounds have three or four versions and change a little in pitch and loudness. Steps without that sound like a machine.
3. **Rows climb.** Coins in a row get 5 percent higher each time, back after one second. This makes picking up a melody.
4. **Phones have small speakers.** They play nearly nothing below 350 Hz. A boom needs a crack on top. The test of the kit measures it for each sound.
5. **The first minute is quiet.** Music fades in after the first own action, not on the loading screen.
6. **Many players play without sound.** Nothing important may be only a sound.
7. **A sound that annoys is worse than none.** Loops need 20 seconds and more, places have quiet phases, music can be switched off in the settings.

## Own sounds

The versions made by code belong to whoever runs the command: no recordings, no licence questions, also for trailers.

1. `rbx sounds --files` writes the ones this game uses into `out/sounds` as .wav.
2. The person uploads them: https://create.roblox.com, Creations, Development Items, Audio. Free: 100 in 30 days, 2,000 with a verified identity; at most 20 MB and 7 minutes, mp3, ogg, wav or flac ([page](https://create.roblox.com/docs/audio/assets), read 2026-12-23). Roblox listens to each one first, that takes minutes to hours.
3. The numbers go into the config, and the client reads it once:

```lua
-- src/ReplicatedStorage/Shared/Config/Sounds.luau
return {
	coin = { 1234567, 1234568, 1234569 },                                             -- one number for each version
	roar = { ids = { 1234570 }, group = "effects", volume = 0.7, far = 200 },          -- a new sound of this game
}
-- in the client, before the first sound:  Sounds.start(require("@game/ReplicatedStorage/Shared/Config/Sounds"))
```

Never upload music from a film, a chart or another game. Roblox compares every file, a strike hits the account of the person.
Voices, animals and real instruments cannot be made by code. Take the store for them: Studio, Toolbox, Creator Store, Audio, filter by verified creators.

## How it is built

AudioPlayer, Wire, fader of the group, compressor (music and place only), master, ears; sounds in the world through an AudioEmitter with a distance of 10 to 90 studs.
The old `Sound` object is discouraged by Roblox and is not used. At most 28 voices at once; of twenty torches only the three nearest are heard.
`SoundService.DefaultListenerLocation` must be `Character` or `Camera` in `default.project.json`; the template sets it, otherwise the kit makes a listener itself.
