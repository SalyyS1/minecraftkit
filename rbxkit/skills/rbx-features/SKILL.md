---
name: rbx-features
description: "Roblox: add something that works to a game, written as Luau scripts: thêm thú cưng, quái, boss, vũ khí, xe, trứng, bảng xếp hạng, lưu tiền. Pets, NPCs that follow or chase, enemies, bosses, weapons, cannons, vehicles, doors, buttons, traps, double jump, skills, controls, levels, quests, rounds, teams, multiplayer, trading, leaderboards, saving, a coin shop, daily reward, admin commands, a door to another game, protection against cheaters. Something that exists and is broken: rbx-fix. Robux: rbx-money. Only its look, sound or movement: rbx-feel."
---

# Something new that works

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person hears what one can do now, in their own language.

No project yet and a whole game is wanted: load the skill `rbxkit` first. A game made in Studio: `KIT/references/game-from-studio.md`.

## The way

1. Say in one sentence what the player will do and see. When the wish is large, build the smallest version that is fun, today.
2. **Is it there already?** `rbx add` lists whole features, `rbx parts WORD` the modules. The head of a module shows its use: read it and do not guess.
3. Read `KIT/references/server-core.md`: which module, which file, in which order. Then the guide for the subject, below.
4. Rules as plain functions with a test, the service, the message, the device's side, the mark in the world. Names of the engine: `rbx check --about NAME`.
5. `rbx make`, `rbx check --fast`, `rbx play --fast`. Repair everything that is `bad`.
6. Give it an answer: sound, movement, a number (`KIT/references/feel.md`). Then a picture.

## Which guide

| Subject | Guide |
|---|---|
| money and things that stay, "save when they leave" / "lưu tiền khi out game" | `KIT/references/saving.md` |
| a skill, a power, a special move; lifting and carrying something | `KIT/references/abilities.md` |
| enemies, a chaser, bosses, swords, guns, a cannon | `KIT/references/enemies-and-fights.md` |
| pets, people who stand around and talk, friends' avatars as figures | `KIT/references/motion-and-characters.md` |
| rounds, teams, hidden roles, playing together | `KIT/references/rounds-and-players.md` |
| a key, a button on the phone, dash, first person | `KIT/references/input.md`, camera: `KIT/references/feel.md` |
| shop for coins, prices, eggs, chance | `rbx add shop`, `KIT/references/money.md` |
| cheaters, "speed hack" | `KIT/references/safety.md` |
| endless ways, dungeons that change | `KIT/references/big-worlds.md` |

## Frequent wishes

| Wish | Short way |
|---|---|
| door that opens | a part with a `ProximityPrompt`; the server opens it, the device shows the swing |
| block that explodes when touched | tag and `Touch.on`; `Damage.hit` for those near by, `EffectsRelay` for the show; it comes back after some seconds |
| double jump | a controller on the device: `Humanoid.StateChanged`, one more jump until the feet touch the ground |
| pet that follows and grows | `Figures.pet` on the device; what it ate lies in the save, the size follows from it |
| "time alive" board | the server counts, `Leaderboard` for all servers |
| level 1 to 2000 | `Prices.level`, one bar in the HUD; the points lie in the save, the level is calculated |
| car, drift, garage | not ready in the kit. Say so. Begin with one car, one track and the driver's own feeling; the server compares place and speed |
| ragdoll | possible, but new joints come on 18 February 2027 (`KIT/references/motion-and-characters.md`). Begin with a throw and a fall |
| Christmas, Tết | what it looks like: `rbx-world`; when it begins and ends: `Season` |

## Rules that hold always

- The server decides about money, things, damage, winning. The device sends a wish with an id.
- Everything players and server say to each other stands in `Shared/Messages.luau`. No `RemoteEvent` by hand.
- Never edit a Kit folder. What it lacks, wrap in a file of your own.
- No code of others unless its licence allows it, with a line in CREDITS.md. No `require` with a number.

## Hand over

What one can do now, where, and how to try it in three steps. What the test players did with it. What nobody has tried. One question about the game: "Should the pet explode, or just burp?"
