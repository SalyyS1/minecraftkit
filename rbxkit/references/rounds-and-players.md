# Rounds, teams, roles, and playing together

Read this for games that begin and end: hide and seek, murder mystery, races, party games, battle royale, tower defence with friends. Also for "can two people play it".

## Is it a round at all?

| The game | Take |
|---|---|
| everybody comes and goes, each on their own (obby, fishing, collecting, tycoon) | no rounds. Other players are company, not opponents |
| begins for all at once and somebody wins | `Rounds` |
| friends hold out against waves | `Waves`, without `Rounds`: whoever joins late just helps |
| two people, one task | no rounds; two buttons that must be pressed at the same time, a boat with two seats |

More players need nothing from you: every Roblox game is made for several. What needs work is the question **why it is better together**. Write the answer into GAME.md.

## The round

```lua
Rounds.start({
	lobby = 20, vote = 12, prepare = 5, play = 180, result = 8,      -- seconds
	least = 1, late = 10, last = true,
	begin = function(round) end,                                      -- hand out things, open the doors
	over = function(round, why, winners) end,                         -- pay here, once per round
})
```

Times that work: lobby at most 45 seconds, a vote 10 to 15, a round 2 to 5 minutes, the result 8. Two minutes of waiting lose the player.

- **One player is enough** (`least = 1`). A young game has one player most of the time. Fill up with `Bots.fill`, or give them something to do in the lobby. A bot is called "Bot Ada", never like a person.
- Who comes late watches (`Screens/Spectate`) and knows how long it takes.
- Who leaves is out. Nobody waits for them.
- Phase and end stand in the attributes of `ReplicatedStorage.State.Round`. The clock on the screen is `EndsAt - workspace:GetServerTimeNow()`.
- Clear up by throwing the map away, not by looking for leftovers: whatever belongs to the round goes into `round.trove`.
- A short advertising film can run before the game begins (`date.film-before-start`). `Rounds` and `Damage` wait for the player; own code asks `Arrivals.here(player)`.

## Maps

One Model for each map in `ServerStorage.Maps`, with the attributes `Title`, `Makers`, `Least`, `Most`, more parts with the tag `Spawn` than players, and one part `Field` around the playing field. `Maps.start` leaves out a map that lacks something and says which. Begin with **one** good map. The vote comes with the third.

## Teams and roles

- `Teams`: everybody may know it. Red and blue also need a second sign, a shape or a name.
- `Roles`: secret, or taking turns. `Roles.deal(round.players, { { id = "hunter", per = 6 } }, "runner")`. Whoever waited longest is next. Tell a secret with `Roles.tell`, never with an attribute, a team or a name: every device can read those.

## Playing with friends

| They want | Way |
|---|---|
| two in one team | `Teams.add`, `Teams.friends(a, b)`: no damage between them |
| a present for playing with friends | `player:IsFriendsWithAsync(id)` in a `pcall`; 10 % more coins is plenty |
| only their friends in the server | a private server, set in Creator Hub |
| two people at one device | For Roblox one device is one player. Two on one tablet needs everything written by hand, and the kit has no part for it. Say so, and offer the game for two devices |

## Try it

`rbx play --only crowd` plays with 2, 8 and 30 at once. `tests/` can play a thousand rounds in a second with `RoundMachine`: joining, leaving, dying at random. It must always come back to the lobby and pay nobody twice.

Not tested by this: whether it is fun against people. For that the person needs two friends and ten minutes.
