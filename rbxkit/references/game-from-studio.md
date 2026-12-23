# A game that was not made with this kit

Read this when somebody already has a game in Studio or a file `.rbxl` and wants something repaired, added or looked at. A folder with `rbxkit.json` was made with the kit: then this page is not needed.

## Get to the game

| Situation | Way |
|---|---|
| Studio is on this computer and the game is open | `rbx studio` shows the open places. `rbx studio do script_grep '{"query": "SetAsync", "datamodel_type": "Edit"}'` searches all scripts, `script_read` reads one, `multi_edit` changes one. `rbx studio tools NAME` shows what a tool wants |
| Studio, but the assistant cannot reach it | the person saves the place as a file (`.rbxl`) from the menu File, and says where it lies |
| only a file | see "Scripts out of a file" |
| only a red text or a sentence | that is enough to begin: `rbx-fix` works with it. Ask for the file when the line is not known |

**First a copy.** The person saves the place as a file with the day in its name, before anything is changed. Without a copy nothing is touched.

## Look before you change

```
rbx check my-game.rbxl --mine   what to repair, and in which order
rbx look my-game.rbxl           pictures of the world
rbx walk my-game.rbxl           a page to walk through it
```

- **`--mine` says that it is the person's own game.** Without it the file is read as one of somebody else, and the answer is about whether it may come into a game at all: right for a model from the Toolbox or a place from a stranger, wrong for the work of the person. The first line always says which reading was used. When you do not know whose it is, ask.
- `rbx play` needs a project of the kit. It cannot play this file. What was repaired here is "calculated" until the person has tried it in Studio.

## Repair small, or move over?

| The case | Do |
|---|---|
| one fault, one wish | repair exactly this in the script where it stands. Leave everything else as it is, and say what else you saw in one line |
| saving loses things | `saving.md`, "Moving an old game over": first stop the losing, then think about more |
| many faults of the same kind, a game that is still small | offer a new project of the kit beside it: `rbx new`, then world and rules one after the other. The old one stays |
| a game with players | small steps only, in a private copy first, with an old save |

Do not lay modules of the kit into a foreign game one by one: they need each other (`rbx parts` names what each one needs), and nobody would renew them.

## Scripts out of a file, and back in

```
rbx scripts take my-game.rbxl      every script as a file, in the folder my-game-scripts
rbx scripts put my-game.rbxl       the changed ones into a copy: my-game-repaired.rbxl
rbx check my-game-repaired.rbxl --mine
```

- Change the text of the files, not their names, and leave `list.json` alone: it says where each script belongs.
- The original is only read. The copy gets a new name each time, nothing is written over.
- When the person has gone on in Studio in between, the command says so: take the scripts out of the newer file.
- Only scripts that exist can be changed. A new one is made in Studio: say where (Explorer, the folder, the plus sign, Script or LocalScript) and give the text to paste.
- The person opens the copy in Studio with a double click, plays with F5, and publishes it over the old game when it is right (File > Publish As).

A rule that must not fail (loading, saving, paying) can be played before that: load the script in Lune with stand-ins for `game` and the store, once with a store that answers and once with one that fails. It must not write in the second case.

## Hand over

What the cause was, in one sentence. Which scripts were changed, by the names the person knows. What to try in Studio, in three steps. What was not tried.
