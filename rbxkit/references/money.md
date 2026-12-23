# Money: coins of the game, and Robux

Read this for shops, prices, passes, eggs and the question "can I earn with it". Facts stand in `data/platform-rules.json`; `rbx ship rules money` shows them with page and day.

## Which kind of money is meant?

| They say | It is | Go to |
|---|---|---|
| "add a shop", "coins", "make it cost 100" | money of the game | Coins |
| "for Robux", "gamepass", "VIP", "sell" | Robux | Robux |
| "how much will I earn", "real money" | a question | The honest sentence |
| "too easy", "too slow", "nobody buys" | prices | Prices |

When it is not clear, build it for coins of the game. That costs nobody anything and can be changed.

## Coins

`rbx add shop` gives a finished stall with three things, a window and saving. Then change `Shared/Content/Goods.luau`. For more: `Wallet` gives and takes, `Shop` sells and buys back, `Inventory` keeps the things.

- The price stands on the server's list. The device sends the id of the thing, never a price.
- Pay and get in one step (`PlayerData.update`): everything or nothing.
- The first thing to buy costs what one has after a minute.
- What is bought must be seen by others or felt in the hand. A number that grows is not enough.

## Prices

`rbx balance` lets a child, a usual and an eager player buy their way through the tables. It says when each thing can be bought and where nothing happens. `rbx balance --hours 10` proposes prices for a game that lasts ten hours.

Start values, from price lists of games read on 23 December 2026: the next thing costs about three times the one before, an upgrade 1.15 to 1.28 times per level (`Prices.THING`, `Prices.UPGRADE`). Aims: something new every two to three minutes in the first half hour.

## Robux

**Three offers are enough for the first version:** one look, one comfort (a larger bag), one support of the maker. No power in fights against players: that is hated more than anything else.

| What | Module | Example |
|---|---|---|
| for ever | `Passes` | VIP door, double jump, a trail |
| used up or kept, can be bought again | `Purchases` | 500 coins, a pet |

1. Write the offer with `id = 0` ("not made yet"). In Studio such a product is handed out without any window, so it can be tried.
2. The person makes the pass or product in Creator Hub and gives you the number. It needs an account and the game on Roblox.
3. The window: `Screens/Offers`. It shows the real price of this player (`money.price-by-asking`), so never write a price into a text.
4. `rbx play` tries a purchase without Robux. A real one is made by the person, once, with the cheapest thing.

The maker gets 70 % (`money.share`). What should a pass cost? No page of Roblox names a right price. Ask the person to look at five games of the same kind and size, and take the lower half of what they see. Say that this is a start, not a rule; it can be changed at any time in Creator Hub.

**Manners, and rules of Roblox at the same time** (`shop.honest`, `shop.calm-words`):

- No window that opens by itself, and no offer in the first five minutes.
- No false discount, no "almost gone", no countdown that begins again.
- "See price", not "LAST CHANCE".
- Never make something slow on purpose and sell the way round it.

## Chance: eggs, wheels, lucky boxes

- Earned only by playing: free of rules. This is the way to begin.
- Bought with Robux, **or with coins that can be bought with Robux**: every result with its percentage before the purchase, together 100 % (`chance.percent`). Ask for each player with `Policy.may(player, "paidChance")`, and offer the thing itself where the answer is no.
- No result may be nothing.
- Betting is forbidden at every age, also with play money (`rating.gambling-played`). No slot machine, no roulette, no coin flip against another player.

`Loot` with `Chances` does this: one table rolls, is shown and is tested.

## The honest sentence

"A first game is not an income. The smallest payout is 30,000 earned Robux, that is about 114 dollars, and most first games never reach it. What you get for sure is a game your friends can play, and the next one goes faster."

Facts: `money.payout-least`, `money.payout-rate`, `money.payout-age`. From Vietnam read `vietnam.md`. Adverts: `after-release.md`.
