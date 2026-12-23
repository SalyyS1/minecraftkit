---
name: rbx-design
description: "Roblox: what a character, a skill or a story is for. Thiết kế nhân vật, kỹ năng, cốt truyện, boss, luật chơi. Invent or repair a character, NPC, villain, enemy, monster, ability, power, skill set, story, quest giver or the rule of a game; 'it has no soul', 'looks AI', 'boring', 'like every other game', 'game không có hồn', 'nhìn như AI làm', 'chán'. Writing the script that makes it work: rbx-features. Its movement, sound and effects: rbx-feel. The map: rbx-world. A whole new game: rbxkit."
---

# What it is for

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person sees pictures and hears one sentence in their own language.

No project yet and a whole game is wanted: load the skill `rbxkit` first.

## The way

1. **Read the heart**: `rbx cards show heart`. None there: `rbx cards new heart`, the rule first. `KIT/references/factory.md` has the stations and the card.
2. Which sentence of the player does it answer? "I came too late." "I cannot be in two places." No sentence, no thing.
3. Write down the first three ideas that come to mind and strike them: everybody has those. Take one that follows from the rule or from what the place has.
4. `rbx cards new KIND ID`, and answer its questions. What cannot say what the game loses without it is not made.
5. `rbx cards`: repair what it names. Then make it, look at it, and empty `make`.

## What they say

| They say | Do |
|---|---|
| "a character" / "thêm nhân vật" | what does he **want** today, and what are his hands busy with? One large shape for his work, one small thing nobody expects. No tall white hat for the cook. `KIT/references/motion-and-characters.md` |
| "a skill" / "thêm kỹ năng" | it comes from what he carries, and costs something one can see: the thing in his hand is busy, crooked, dark. Not a fireball, a dash, a heal. It grows by a new use, never by ten percent |
| "a monster", "a boss" / "thêm quái" | which one thing does it make the player stop doing? `rbx cards new foe ID` asks for the fields of its kind. `KIT/references/enemies-and-fights.md` |
| "a story" / "viết cốt truyện" | one wish of one person, one thing in the way, one place that changes. Three signs in the world before the first word, then short lines (`Screens/Talk`). No wall of text |
| "it has no soul", "boring" / "game không có hồn", "chán" | ask the rule: may one ignore it? `rbx cards rule`. Often nothing is scarce. Then `rbx cards list`: what goes without loss, goes |
| "looks AI" / "nhìn như AI làm" | read the texts and the row of figures: do all smile, does everybody make the same joke, does each name hold the job? Change the sameness, not the details. Light and world: skill `rbx-world` |
| "like X, but mine" | keep the pace of X, change what one may not do |

## Three tests, one sentence each

- Put it into another game. Does it still fit without a change? Then it belongs to no game.
- Put his line into the mouth of somebody else. Does it sound wrong? It should.
- Look at a picture without his name. What does he want?

## Hand over

The picture, and one sentence that begins with what the game would lose without it. Not the card, not its fields. One question: "Is he the one, or shall he be more stubborn?" Say what nobody has played yet.
