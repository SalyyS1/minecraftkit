# Free things of others: taking only what is really free

Read this before a model, a sound, a picture or a piece of code of somebody else comes into the game. Commands: `rbx find`, `rbx check FILE.rbxm`, `rbx assets`.

## First ask: is it needed?

The kit makes houses, trees, lamps, windows, icons and effects itself (`rbx parts`), in one style, and brings 322 meshes that Roblox gives away (trees, rocks, cars, castle walls, food signs), named by their number. A foreign model in its own colours is the first thing that looks wrong. Good reasons for foreign things: sounds, one special landmark, animations, a figure.

## The rule

**No named licence, not free.** "Free to download" is not a licence. "Everybody uses it" is not a licence. Every foreign thing gets a line in CREDITS.md: what, who and licence, where, from.

| Source | May be used |
|---|---|
| Creator Store of Roblox, free things | in games on Roblox (`store.free-assets`). Outside, for example in a film on YouTube, is another question |
| Meshes of the kit (Synty packs and others of the account Roblox) | in games on Roblox only. The kit names numbers and never holds the files; no file of them goes outside Roblox |
| Kits of Roblox for weapons, NPCs, Battle Royale | only inside games on Roblox (`store.official-licence`) |
| CC0 packs (Kenney, most of Quaternius, Poly Haven, ambientCG) | everywhere |
| MIT, Apache-2.0, BSD | with the licence text and the name of the author |
| CC BY | with the name of the author, in CREDITS.md |
| Everything else, and everything without a word about it | no |

**A free pack can go grey.** In July 2024 one picture of the city pack was blocked for a while and every model lost its colours. Before a release `rbx look` once more: a grey thing there needs another piece. The file that Studio calls `rbxasset://` must lie in every Roblox; `rbx check` stops at one that does not (`mesh-nowhere`).

Never: figures, logos, music and pictures from films, series, games and brands, also not as a joke or a meme. Never a copy of somebody else's place without his word. The person answers for everything he uploads, also when an assistant made it (`ai.maker-answers`, compare the terms in a browser).

## Finding

`rbx find low poly tree` looks into the list of the kit (official kits and CC0 packs) and, with a key that has the right "store", into the Creator Store: free things of verified makers, with votes, scripts and triangles.
In Studio the same search is in the Toolbox.

What to take: a verified maker, 20 votes or more, 85 % likes or more, **no scripts**, a prop below 1,500 triangles, a house below 10,000. These lines are the kit's own. On 23 December 2026 we looked at the first free hits: of 25 NPCs 21 had scripts, one had 793; of 26 cars 20 had scripts.

## Taking a model in

`rbx find get NUMBER` asks once, loads the model, takes **every script** out, lets go of what moves, checks it, puts it into `assets/foreign`, and writes the credit line and the entry in `assets.json`. Free models with a passenger are common: a clean model is uploaded again with a hidden script that loads foreign code or shows false windows. The store forbids it (`store.no-hidden-load`), and it still happens.

By hand, from Studio: insert it into an **empty** place, save it as a file, `rbx check FILE.rbxm`. In the game itself nothing foreign is ever started before it was read.

`--keep-scripts` only when the script is the reason for taking it. Then read each one completely, explain to the person what it does, and say no to: `require` with a number, `loadstring`, `getfenv`, unreadable text, calls to the web, windows for buying.

Then make it fit:

1. Anchored, no touch, simple collision.
2. Colours from the style of the game, one or two materials.
3. Beside a figure of 5 studs: is the size right?
4. `rbx look`: does it still look like one world?

## Sounds and pictures by their number

A sound of the store is used by its number and needs its line all the same: `rbx find credit NUMBER` writes it into CREDITS.md and into `assets.json`. After `rbx make` the code finds it by name in `Shared/Config/Assets`, never by a number in the middle of the code. Listen to it to the end before you take it: some have a voice or a loud end.

## Own things

`rbx assets upload FILE` brings an own picture, sound or model to Roblox, after a yes, and writes its number into `assets.json`. For a thing of somebody else whose licence allows it: `--author "Kenney" --licence cc0 --from https://kenney.nl/assets`. An upload stays with the account for good (`upload.permanent`). Roblox looks at each; until then only the owner sees it. `rbx assets` shows how far that is.

- One file may be 20 MB (`upload.mb`), a sound 7 minutes long (`upload.sound-minutes`).
- Sounds are counted by the month, and the pages disagree about the number. `rbx assets quota` asks the account itself.
- Refused? Look at it with the eyes of a stranger: a weapon, a word, a sign of somebody else. Change it. Sending the same file again and again counts against the account.
- An own recording is the best sound a small game can have: the door at home, a spoon on a glass, steps in the sand.
