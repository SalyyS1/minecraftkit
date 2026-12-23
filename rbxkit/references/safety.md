# Safety: cheaters, foreign things, talk between players, thieves

Read this when somebody cheats, when a thing of others comes in, when players can write something, or before a release. Every message of `rbx check` about safety is explained in `checks.md` under "Safety".

## Which of the four is it?

| They say | Part |
|---|---|
| "somebody has a million coins", "speed hackers", "make it harder for cheaters" | Cheaters |
| "is this from the Toolbox safe", "my game does strange things since I added a tree" | Things of others |
| "players should name their pet", "a sign to write on" | Words of players |
| "somebody wants to buy my game", "they sent me a file" | Thieves |

## Cheaters

A cheater can read every script on their device, send every message with any value at any speed, and touch any part from anywhere. They cannot see or change what is only on the server.

1. Run `rbx check` and read the row `messages`. Then `rbx play --only forger`: it sends wrong values, foreign prices and a hundred messages at once.
2. Every message is a line in `Shared/Messages.luau` with a kind for each value and a limit. No `RemoteEvent` by hand.
3. The service asks the one thing no list can know: may **this** player do **this now**? Do they own it, do they stand near it, have they the money, is it their turn?
4. The message holds an id. Price, damage, reward and place are looked up on the server.
5. Touching: `Touch.on` measures the distance again. Hits: `Combat`. Hurting: only through `Damage`.
6. Secrets (codes, hidden roles, what comes next) never lie in ReplicatedStorage or in an attribute.

Running too fast: let it be until it spoils the game for others. When it does, put the player back to the last good place, without a word and without a ban. Never throw somebody out automatically: a bad connection looks like cheating.

A whole anti-cheat from the store is no help. It runs on the device of the cheater, who switches it off, and it often brings a back door along.

## Things of others

1. First ask whether the kit has it: `rbx parts --world WORD`, `rbx find WORD`.
2. `rbx find get NUMBER` takes a free model in: all scripts out, checked, the author written into CREDITS.md. A file that came another way: `rbx check FILE.rbxm`.
3. **A model needs no script.** A tree, a car to look at or a house with scripts in it is thrown away or emptied.
4. Signs of a back door: `require` with a number, `loadstring`, code far to the right behind blanks, "anti lag" or "vaccine" as a name.
5. Something foreign is in the game already: `rbx check FILE.rbxl` on the whole place names the scripts. Take them out, publish, change nothing else that day.

More: `free-assets.md`.

## Words of players

**Best is none.** In 2026 many games were taken down for signs, pet names and notes that others could read.

- Talking is the job of Roblox's own chat. Never make another way (`text.chat-only`).
- A name from a list ("Brave" + "Otter") needs no filter and sounds better.
- When free text must be: `TextFilter.shareAsync`, on the server, one change a minute (`text.signs`), and show only what comes back.
- Drawing that others see makes the game 16+ (`rating.drawing`).
- Many players cannot read each other because of the age rules. Build the game so that it works without chat.

## Helpers and partners

In a shared game everybody with edit rights can also destroy. Give rights only to people the person knows outside of Roblox, one by one, and take them back when the work is done. Copies: `rbx undo --list` for the files, `release/copies` for what went out, the version history of Roblox for the place. More: `account.md`, "A game together".

## Thieves

- Offers to buy the game, "join this group first", "transfer it, then I pay": a fraud, nearly always. A game that is transferred is gone.
- No file, no program and no browser extension from a stranger.
- Nobody needs the password, the login cookie or a key. RBXKit does not ask for them either.
- It happened already: change the password, log out everywhere, switch on two-step login, write to Roblox support. Details: `account.md`, "Thieves".

## Before the release

`rbx ship safety` asks ten questions. They come from the reasons for which games disappeared.
