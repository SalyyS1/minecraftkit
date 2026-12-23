---
name: rbx-money
description: "Roblox: Robux and prices. Bán vật phẩm bằng robux, gamepass, kiếm tiền từ game, giá bao nhiêu. Game passes, developer products, VIP, donations, private servers, what to charge; how much a maker can earn, payout (DevEx), real money and tax; paid eggs or wheels and their rules; prices of the game's own coins that are too cheap or too slow, how long the game lasts. A shop for game coins that does not exist yet: rbx-features. Buying adverts: rbx-grow. What the kit or the AI costs: rbxkit."
---

# Money

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything; the person hears plain words in their own language.

Read `KIT/references/money.md`. It separates coins of the game, Robux and the question about earning.

## The way for something that costs Robux

1. Is there something worth buying? A game nobody plays twice sells nothing. Say this kindly, once.
2. Choose with the person: one look, one comfort, one support. No power in fights against others.
3. Build it with `Passes` (for ever) or `Purchases` (again and again), with the number 0. The window is `Screens/Offers`.
4. `rbx check --only rules`, then `rbx play --only forger`: nobody gets it without paying, nobody gets it twice.
5. The person makes the pass or product in Creator Hub. Say which page, which name, which price. They give you the number; a number is no secret.
6. The person buys the cheapest one once, in the private game. This spends real Robux: only after a yes, and never by you.

## The way for prices of the game

`rbx balance`, then `rbx balance --hours N`. Tell the person in time, not in numbers: "The good rod comes after twelve minutes, then nothing for forty." Change the table in `Shared/Config` or `Shared/Content`, run it again.

## What they say

| They say | Say or do |
|---|---|
| "how much will I earn?" / "kiếm được tiền thật không?" | the honest sentence at the end of `KIT/references/money.md`. Never a forecast |
| "Robux to my bank account" | only through the payout of Roblox: at least 30,000 earned Robux, 13 years or older, the real name. `rbx ship rules payout`. Never through people who "exchange" Robux |
| "how much for a double jump" | no official price. The lower half of what similar small games take; can be changed at any time |
| "egg for Robux", "wheel" | every chance with its percentage before the purchase, another offer where it is not allowed. `KIT/references/money.md`, part "Chance" |
| "casino", "slot machine", "bet coins" | forbidden, also with play money. Offer a wheel that costs nothing, once a day |
| "I live in Vietnam" | `KIT/references/vietnam.md`, part "Money, later" |
| "donation game", "please donate" | an own kind of game with own rules: `rbx ship rules money` first |

## Rules that hold always

- No offer in the first five minutes, no window that opens by itself, no false discount, no countdown that begins again.
- Prices on the screen come from Roblox for this player, never from a text.
- The goods and the receipt are saved in one step. `Purchases` does it: do not write an own `ProcessReceipt` beside it.
- A pass is asked for each time, never written into the save.
- The kit never spends Robux. Neither do you.

## Hand over

What can be bought, what it does, what it costs (or that the number is still missing), and that no real purchase has been tried. One next step for the person.
