---
name: rbx-world
description: "Roblox maps and how the world looks: làm map, trang trí map, ánh sáng, xây nhà, tháp. Build or repair a map, building, interior, terrain, sky, backrooms; light, fog, night, sunset, glowing blocks; empty, plastic, blocky, bad graphics, looks like AI; 3D models, meshes and textures, and whether a free model may be used. Windows and buttons: rbx-screens. Smoke, hits and other moving effects: rbx-feel. Icon and thumbnail: rbx-release."
---

# The world

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person sees pictures and hears plain words in their own language.

No project yet and a whole game is wanted: load the skill `rbxkit` first. A map from Studio: `KIT/references/game-from-studio.md`.

## The way

1. **Look first.** `rbx look`, read `out/look/sheet.jpg`. Say to yourself what is weakest: light, landmark, empty ground, a missing edge, everything the same size.
2. Read `KIT/references/world-building.md`. It has an example to copy, all plans and all marks. For light `KIT/references/light.md`.
3. Change `./world/make.luau` or `./world/plan.luau` of the project, never something in `gen/`. Take ready pieces first: `rbx parts --world WORD`.
4. `rbx make`, then `rbx look --only first` or `rbx look --stand X,Z --at X,Z` for the changed place.
5. Three rounds: the weakest thing, change, look. Then `rbx look --compare` shows before and after. Show this to the person.
6. `rbx check`: the rows `world`, `looks` and `phone`. Marks still in place? `rbx play --fast` walks through it.

## What they say

| They say | Do |
|---|---|
| "empty" / "trống trơn" | not more trees everywhere: one landmark, three groups of things that belong together, a way between them. Leave free ground around |
| "looks like AI", "plastic", "bad graphics" | light first (`rbx look --mood all`), then ground in two shades, then fewer and larger shapes, then signs with names. The list "Signs that a place came from a machine" in `KIT/references/world-building.md` |
| "like in the afternoon, a bit of fog" / "giống buổi chiều, có sương mù" | the hour and the fog belong to the mood: `rbx look --mood golden,storm`, choose, `rbx styles --use --mood ID` |
| "glowing block" | material Neon **and** a lamp in the same colour. Neon alone gives no light |
| "remove the dark / the green night view" | the light of the place, `KIT/references/light.md`, part "When it does not look right" |
| "the way is too narrow" / "lối đi chật quá" | `width` of the path, or move the pieces. 12 studs is good, 8 the least |
| "huge", "backrooms", "endless" | `KIT/references/big-worlds.md`. One finished corner first |
| "inside it feels empty" | each room gets a purpose, one thing out of order, a lamp on a table instead of on the ceiling |
| "old Roblox with studs" | style `sunny`; `studs` is an option of many pieces |
| "put this 3D model in" | `KIT/references/free-assets.md`: licence, check, line in CREDITS.md. Studio's own generator of models: only after a yes |
| "is this from the Toolbox safe?" | `rbx find get NUMBER` or `rbx check FILE.rbxm` (without `--mine`): scripts out, checked. `KIT/references/safety.md`, part "Things of others" |

## Rules that hold always

- One style, one light, one landmark in the first view, an edge to the world.
- Parts are anchored. `CFrame`, never `Position`, in anything that is written into a file.
- Things get names a person would give: `KIT/references/names.md`.
- What a place does comes from its mark (`Coin`, `Shop`, `Kill`, `Checkpoint`), not from its name.
- No figures, logos or names from films, brands or other games.
- Something the person moved in Studio is lost with the next `rbx studio open`. Ask what was moved, and write it into the file.

## Hand over

The picture of the changed place, before beside after. One sentence about what is different. Say that the drawn light is close to Roblox but not the same. One question about taste: "Is this too dark for you?"
