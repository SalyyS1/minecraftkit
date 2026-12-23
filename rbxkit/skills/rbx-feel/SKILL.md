---
name: rbx-feel
description: "Roblox: how it feels, sounds and moves. Hiệu ứng, âm thanh, nhạc, animation, chém không đã tay, phim cắt cảnh. Effects such as smoke, sparks, explosions and slashes; hits without impact, bigger skills, game juice, screen shake; sound, music, menu music, and whether a song may be used; animations for walking, attacking, waving; camera, first person, cutscenes, a boss entrance or death. Light and fog of the map: rbx-world. The rules of a fight: rbx-features."
---

# Feel, sound, motion, camera

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person hears plain words in their own language.

A game made in Studio: `KIT/references/game-from-studio.md`.

## The way

1. Which moment is it? One action has one answer. Name it: "the sword hits", "the fish is landed", "the boss falls".
2. Read `KIT/references/feel.md`. Often one call is enough: `Feel.moment("take", place)` brings effect, sound, movement and number together.
3. The single parts, when needed:

| Part | Guide | Look or listen |
|---|---|---|
| effect | `KIT/references/effects.md` | `rbx effects NAME`, read the picture |
| sound, music | `KIT/references/sound.md` | `rbx sounds WORD`, `rbx sounds --page --open` for the person |
| motion of figures | `KIT/references/motion-and-characters.md` | `rbx effects --page` shows the motions moving |
| camera, film, first person | `KIT/references/feel.md`, part "Camera" | `rbx play --pictures 3` |

4. `rbx make`, `rbx check`, `rbx effects --check`: too much for a phone, too bright, flashing?
5. Change **one** number at a time and let the person compare two variants.

## What they say

| They say | Do |
|---|---|
| "hitting feels like nothing" / "đánh không đã tay" | in this order: sound at the moment of the hit, stop of 0.05 s, push of the enemy, a flash of its body, a number. Only then more sparks |
| "smoke when the sword comes down, bigger" | an effect at the place where the blade touches the ground, wider than high, gone after half a second; the camera shakes a little for the one who strikes |
| "music that fits" | `rbx sounds music`: pieces for each style. The kit cannot compose; say so |
| "is this song allowed?" / "nhạc có bị bản quyền không" | only from the store of Roblox, CC0 or own. A song from the radio, from YouTube or TikTok: no, also with the name of the singer. `KIT/references/sound.md`, part "Rules" |
| "AI should make the animation" | ready motions of the kit first. With Studio: its own generator, a beta of Roblox that puts things into the account, so ask first. `rbx studio tools generate_animation` |
| "a cutscene when the boss dies" | at most four seconds, can be skipped, one thing in the picture: the boss falls, the light changes, the door opens. `CameraMoves.fly` |
| "first person" | `CameraMoves`; then hands and tools must look good from close by, and doors be 8 studs wide |
| "weak phones" / "tối ưu hiệu ứng cho máy yếu" | `Effects` gets lighter by itself on weak phones; `KIT/references/performance.md` for the rest |

## Rules that hold always

- The answer comes on the player's own device at once. The server confirms.
- What happens often is small, what happens seldom may be large.
- No flashing over the whole screen. Shaking can be switched off (`Screens/Settings`).
- Never lock the player for longer than three seconds.
- No `Motor6D` on the figures of players: from 18 February 2027 such code breaks.

## Hand over

The page in the browser for effects and sounds, or the picture. **Say that you cannot hear or feel it**: "Please listen to it and tell me whether it is too loud." One question with two variants.
