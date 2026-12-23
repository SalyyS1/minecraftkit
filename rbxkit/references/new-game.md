# A new game: from one sentence to something one can play

Read this when a game begins, and when somebody asks for ideas or a name. A character, a skill, a story: skill `rbx-design`.

## 1. Hear the wish

`rbx games --say "their words"` says which kind is meant, what the kit lacks for it, and what to ask. `rbx games KIND` shows minute 1, 3 and 10 of this kind. You understand the person better than the list: when it names the wrong kind, give the right one with `--kind` (`rbx games --kinds`).

- **A known name** ("like Blox Fruits", "giống Grow a Garden") says how it plays. Name, map, figures and pictures of others stay out; a game that looks like another one is recommended less (`page.no-copies`) and can be taken down. Ask or choose: what is the one thing that is different here?
- **Brands and films** (anime heroes, Pokemon, Shrek, a football club) need a licence. Offer your own figure with the same role.
- **Large kinds** (fighting, shooter, RPG, battle royale, town): say in one sentence that this takes many weeks, and begin with the smallest part that is fun alone: one arena, one strike, one opponent.
- **No idea at all:** three ideas in one sentence each, very different from each other. For each what one does every ten seconds and what one may **not** do. The person picks one.

Ask at most three things, and only what changes the result: what do you do every ten seconds, alone or together, which look. "You choose" is a good answer. A wish that already says kind and mood needs no question: begin, and say what you chose.

## 2. Make it

```
rbx new "Heron Bay" --say "their words" --kind fishing --style island
```

- **A name** of two words with a place, a person or a thing in it. Not the kind of game and not "Simulator". Look with the person whether a game of this name exists already.
- Style: `rbx styles`. It decides world and screens together.
- The folder is made where you stand: choose a place the person finds again.
- There may be no starter of this kind. Then the project begins as a small finished collecting game: ten coins, a landmark, saving. It is a base to change, not the game that was wanted. Say so when you show it.

The place is made already. Then `cd` into the folder, `rbx look --only first`, and show this picture: "This is the place. The fishing comes next." The questions that `rbx new` prints are proposals; when you gave `--kind`, take those of `rbx games KIND`.

## 3. The rule, then the stations

Read [From a wish to a finished game](factory.md) now. `rbx cards new heart` asks for the rule of the game before anything else, and from there the game goes by stations: picture, action, first set, corner, sets, numbers, show. `rbx status` names the next step.

GAME.md keeps the minutes, what the player comes back for tomorrow, and what the person has decided. The idea stands only in the heart.

## 4. Turn the base into the game

The first set, in this order. After each step `rbx make`, `rbx check --fast`, `rbx play --fast`:

1. **The one action** the person has said "again" to: its rules in `Shared/Rules` with a test, then the service, the controller (`server-core.md`, `input.md`, `feel.md`). Its numbers come from `Cards`.
2. The coins of the base go, or become what is earned: fish, wood, points.
3. What the reward is good for (`rbx add shop`, `money.md`), the goal line (`first-minute.md`), the place around the action (`world-building.md`).

Something for tomorrow comes with a later set: `Growth`, `Quests`, `Daily`.

### Taking the old game out

Write the new action beside it first. Then:

| File | What to do |
|---|---|
| `Services/Coins`, `Services/Light`, `Controllers/Coins`, `Controllers/Light`, `Config/Coins`, `Rules/Round`, `tests/round.test.luau` | delete, and their names in `Main.server.luau` and in `ORDER` of `Main.client.luau` |
| `Services/Data.luau` | the names in `Steps.start`: the first steps of the new game |
| `Data/Template.luau` | `coins` and `steps` stay. `found`, `rounds`, `best` go, as long as nobody has played it |
| `Shared/Content/Texts.luau` | new sentences. `Shared/Messages.luau`: `notice` stays |
| `Screens/Hud.luau` | money, buttons and `notice` stay, the counting of coins goes. The goal line belongs to **one** file: here, or `Guide.start` |
| `./world/plan.luau`, `./world/make.luau` | `coins` in the plan, and in `make.luau` everything between the sign and `w:mood`: there you put what the new game needs |

`rbx check` names what still asks for a deleted file, and every mark in the world that nobody listens to (`mark-deaf`): some arrangements bring `Coin`, `Bounce`, `Checkpoint` or `Goal` along. For each of them start its service (`Touch.on("Coin", ...)`, `Checkpoints.start`, `Movers.start` on both sides), or take the mark out.

`rbx add shop` sells boots, a lantern and spring shoes. For other goods change `Content/Goods`, then `Rules/Goods` (what a thing is good for), the service, which gives the body what was bought, and `tests/shop.test.luau`.

### The place for it

- `place` in `./world/plan.luau` names the arrangement. `rbx parts --world` lists them at the end: `obby-tower` for an obby, `arena` for fights, `harbour` for fishing. Take the one that fits before you move single things.
- To put something at the right spot, look from above: `rbx look --eye 0,90,75 --at 0,5,74` shows the place around x 0, z 74. On a dock or a floor give the height, `y = w.start.y`; without `y` a thing stands on the ground, and in the sea that is the bottom. When `rbx make` says "hangs in the air", it stands beside the boards.
- The arrow (`Guide`) leads to the next thing at every moment: the next flag, the buyer, the goal. It points to where the way **begins**, not straight at a goal behind lava or water: people walk along the line.
- **One prompt at one place.** Two that overlap are pressed in turn. Put the people who sell some 15 studs away from the place where one works, or let one prompt do both.
- **The same key goes on.** Cast with E, pull with E: the prompt changes its word. While one has to wait, it is gone. A prompt that does nothing for five seconds counts as broken.
- The first time must succeed: the first bite comes after a second and waits.
- In the first two seconds the save is still opening. Show the answer on the device at once, and let the server wait with `PlayerData.readyAsync(player)` instead of saying nothing.
- A changed walk speed, jump or gravity changes which jumps are possible. Write a test that compares the reach with the widest gap; the arrangements use up to 62 of 100 of the usual reach.

## 5. Show it

The action first, not the finished set. Then one sentence and one question about the game, not about technique: "The line pulls when a fish bites, and you have to let go at the right moment. Quicker, or calmer?"

## How long it takes

`rbx status --plan` shows stations and days. A small game is about ten sittings, a normal one about thirty. The first thing to play is there on the first day.
