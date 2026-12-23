# {{title}}: for every assistant that works here

Read GAME.md (what the game is) and PROGRESS.md (where it stands) before you touch anything.
`rbx` stands for `node FOLDER-OF-RBXKIT/scripts/rbx.mjs` or `npx rbxkit`, run in this folder.

## Every change goes this way
1. Say in one sentence what you are going to change. Look whether it exists already.
2. Change the files, then `rbx make` (about a second).
3. `rbx check`, and repair everything it names.
4. `rbx play` and `rbx look`. Look at the pictures yourself and name the weakest thing.
5. Tell the person: what is new, how to try it, one question, one next step.

`rbx status` names the one next step. `rbx undo` brings back the files from before. `rbx parts` lists what is ready to use, `rbx add` puts a whole feature in.

## Where things go
- What each thing is for: `cards/`, when the game has this folder. A new person, enemy, skill, thing or window gets its card first (`rbx cards new KIND ID`), then it is made. `cards/heart.json` holds the rule of the game; after the action was played only the person changes it.
- Numbers: `src/ReplicatedStorage/Shared/Config`. `Config/Cards.luau` is written by `rbx make` from the cards. Items and texts: `Shared/Content`. Calculations: `Shared/Rules`. None of the three touches `game` or `workspace`.
- What server and players say to each other: `Shared/Messages.luau` and nowhere else.
- Server: `src/ServerScriptService/Services/NAME.luau` with `start()`, and NAME in the list of `Main.server.luau`.
- What is saved: `src/ServerScriptService/Data/Template.luau`. Saves that exist already are changed by a new step in `Migrations.luau`; old steps stay as they are.
- The player's side: `src/ReplicatedStorage/Client/Controllers` and `Screens`, and their names in `Main.client.luau`.
- Own pictures, sounds, models: `assets/`, one entry each in `assets.json` (`rbx make --help` shows one). Code uses names: `Assets.crown`.
- The world: `world/make.luau`. What a place does comes from its mark or tag (Coin, Goal, Shop ...), not from its name.

## Never
- Edit a Kit folder (`src/ReplicatedStorage/Kit`, `src/ServerScriptService/Kit`, `world/kit`), `gen/` or `out/`. They are replaced.
- Believe a number, a price or a place that a player sends. Keep a secret in ReplicatedStorage or in an attribute.
- Use foreign code or assets without a line in CREDITS.md, `require` with a number, `loadstring`, or free models with scripts in them.
- Write keys, passwords or cookies into a file or the chat.
- Say "done" when `rbx check` was not run on these very files. Say what was not tested.
- Spend Robux, publish, or open the game to others without a clear yes of the person in this conversation.
