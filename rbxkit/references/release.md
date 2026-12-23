# From a finished game to its first players

Read this when the person says "I want to publish it", "how do my friends play it" or "is it online now".
The list that leads through all of it: `rbx ship`. It names one next step each time. Facts in `backticks` with a point stand in `data/platform-rules.json`.

## Four words that are often mixed up

| Word | What it means | Who can play |
|---|---|---|
| save | A version lies on Roblox (`cloud.save-is-private`) | nobody |
| publish | A version can be played | as long as the game is private: only its maker, editors, invited testers (`release.private-first`) |
| release (open) | The person lets others in | age-checked players of 16 and older, and trusted friends (`release.first-audience`) |
| all ages | A second gate, later | also players below 16 (`release.all-ages-players`) |

"Published" does not mean "everybody can play". Most first-timers are afraid of the second word and should be afraid of the third.

**Who presses what.** The assistant saves, publishes after a clear yes, prepares every text. The person makes the age check, answers the question about content, opens the game, and pays if anything is to be paid. The kit has no command that opens a game and none that spends Robux.

## The way, in the order that saves work

1. **On the first day, not on the last:** the account (`account.md`, from Vietnam `vietnam.md`). Without the age check nothing can be released (`account.age-check`), and it can take weeks.
2. **Private test game.** `rbx publish --test` (with a key) or File > Publish in Studio. The person plays on his own phone. Leave, come back: is everything there?
3. **One friend, silent.** Studio: File > Invite early testers, up to ten friends of similar age (`release.early-testers`). Watch one of them and do not help. Repair the three places where the hand stops.
4. `rbx ship`. Work through the list. What the kit can read, it reads; the rest it asks.
5. **The page**: name, text, icon, four pictures (`store-page.md`).
6. **Ten questions**: `rbx ship safety`. They come from the reasons for which games disappeared in 2026.
7. `rbx publish`. It checks, plays, keeps a copy, shows what changes, and waits for one yes that belongs to exactly this file.
8. **The person opens the game.** Studio: File > Publish > Continue, answer the question about content, Publish. Or Creator Hub > the game > Publish settings > Manage Audience (`release.audience-page`).
9. For the first two days: Audience > Advanced Settings > Exclude from recommendations (`release.quiet`). So friends and the first strangers meet the first faults, not the home page. This is advice of the kit, not a rule.
10. In the first hour play it once yourself: buy the cheapest thing, leave, come back.

## The question about content

- First release: one question. Does the game contain content only for adults? "No" gives the label Content May Vary (`release.one-question`).
- The person answers, for the **strongest** thing a player can meet (`rating.worst-case`). `rbx ship rating` shows what in the files speaks for which answer.
- An update that changes an answer needs a new answer (`rating.again`). `rbx ship` says so when a new topic appears in the files.
- What raises the age for good: a place whose purpose is meeting and talking (`rating.hangout`), free drawing that others see (`rating.drawing`), talking to an AI without end (`rating.ai-talk`). Playable gambling is forbidden at every age, also with play money (`rating.gambling-played`). Decide such things before building them.

## Players below 16

Not on the first day, and never as a promise. It takes (`release.all-ages-players`, `account.adult-needs-id`, `account.two-step`, `release.all-ages-fee`, `release.all-ages-months`):

- the identity check for makers of 18 and older, and two-step login
- the whole questionnaire, 15 minutes to an hour (`rating.minutes`), with a mild result
- 1,000 Robux once for this game, **or** Roblox Plus or Premium for two months in a row
- 100 different players of the right kind within 60 days: older account, time in this game, some purchase anywhere on Roblox (`release.engaged-player`)

Older films and guides name 500 or 250 players; the bar was lowered (`release.bar-lowered`). The pages disagree on when the fee comes back: say "refundable, unless the game is removed", not more. The faster way for 50,000 Robux (`release.fast-fee`) is never suggested.

## Every later update

1. `rbx make`, `rbx check`, `rbx play`. Try it in the private game with an **old save**: an update that eats progress is remembered.
2. `rbx publish`: read the lines "what changes" to the person. One yes for this version.
3. Old servers go on with the old version (`release.old-servers`). `rbx publish --restart 5` ends them after five minutes (asks first).
4. Three lines of news in the language of the players: what is new, what was repaired, what comes next.
5. The conditions are checked at every release, also for updates (`release.checked-always`).

**Way back:** `rbx publish --list`, then `rbx publish --copy 3`. Every version lies as a file in `release/copies`. Careful: what players saved since then stays, and older code may not understand it.

Dates that break games stand in every plan of `rbx publish`, as soon as they are near. `rbx ship rules date` lists them.

## When a game disappears

1. Do not make a new account and do not upload the same game again.
2. Read the reason word for word. Look for exactly this thing in the game: a text field, a picture, a word in the description.
3. Take it out in the files. The copy in `release/copies` is there even when Roblox locks the place.
4. Write the appeal with the person, in full sentences: what the feature does, where the text is filtered, what was changed. Name the feature, not the injustice.
5. Never promise that it comes back.
