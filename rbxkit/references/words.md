# Words on the screen

Players look, they do not read. Every word that can go, goes. What stays sounds like somebody who lives in this world.

## Rules

1. **One verb and one thing** for everything a player should do: *Sell the fish*, *Light the lamp*. The goal line holds at most six words.
2. **Buttons say what happens**, not yes and no: *Sell 12* and *Keep them*. `UI.ask` has places for both.
3. **A no gives the reason and the way**: *80 more to go*, *Opens at level 5*. Never *Error* and never *You can't do that*.
4. **Numbers are short**: 12.5K, 1:05, 3 of 5. `UI.short` and `UI.clock` write them. Say what a number is once, with an icon.
5. **Names have a place or a person in them**: *Marta's Stall*, *Willow Rod*, *Reed Crab*. Not *Shop*, *Epic Rod*, *Zone 2*, *Boss 1*.
6. **Characters want something**: one wish, two short sentences, one odd habit. *The perch are back! Will you bring me three before the storm?*
7. **No welcome, no praise, no hurry**: nothing begins with *Welcome to*, nothing is *amazing*, nothing runs out in 10 minutes to sell something.
8. **One voice.** Write ten texts of the game under each other and read them aloud. Those that could stand in any other game are written again.

| Seen everywhere | Written for a game by the sea |
|---|---|
| Welcome to Fishing Simulator! | *(nothing: the first goal says what to do)* |
| Click here to open the shop! | Marta buys fish |
| Insufficient funds! | 80 more to go |
| Are you sure you want to sell all items? | Sell 12 fish for 340 coins? The golden carp stays. |
| LEGENDARY ITEM OBTAINED!!! | A golden carp! |
| Loading, please wait... | Your save |
| Quest 3: Collect 5 Items (0/5) | Bring five eggs back to the heron |
| VIP Gamepass - 2x Coins!!! | Second Net: two casts at once |

## Signs of a machine

Players find them within seconds and say so: three adjectives in a row, *Embark on an epic journey*, a dash in every sentence, an emoji before every line, the same sentence twice in other words, names like *Mystic Forest* and *Crystal Cavern*, English mixed with another language. `rbx check` names what it finds. Reading aloud finds the rest.

## Where the words stand

All sentences a player can read stand in `Shared/Content/Texts.luau`, one line each, with `{coins}` and `{name}` for what changes. That way they can be read in one go, corrected and translated without touching code. Names and descriptions of things stand with the things in `Shared/Content`.

## English first, then others

The kit writes English, because the players come from everywhere. Roblox translates texts by itself when the owner switches it on, so:

- `UI.text` leaves translation on. Names of players and numbers have it off (`raw = true`).
- German, French and Russian need up to 40 percent more room. `rbx screens --long` shows what breaks. Labels with width and height shrink, buttons squeeze their words.
- Never put a sentence together from pieces (*"You have " .. n .. " fish"* becomes nonsense in half of the languages). Write the whole sentence with a place for the number.
- No words in pictures.

## Not without a filter

Whatever a player has typed (a name for a pet, a sign, a message) and others can see goes through the filter of Roblox on the server first (`TextFilter`). What the kit's search field takes stays on the device.
