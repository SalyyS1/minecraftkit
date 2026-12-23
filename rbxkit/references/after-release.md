# After the release: the first weeks

Read this when the game is open, when nobody comes, or when the person asks "is this good?". Command: `rbx numbers`.

## The first days

| Day | The assistant | The person |
|---|---|---|
| 1 and 2 | Looks at errors (Creator Hub > the game, error report), repairs, publishes | Is in the game, greets, asks two questions, plays with |
| 3 | Switches nothing on by itself: reminds the person of "Exclude from recommendations" (`release.quiet`) | Lets the home page in when 20 strangers played without a bad fault |
| 7 | `rbx numbers` for the first time | Tells what he saw while watching |
| 14 | One change, written down: `rbx numbers --change "..."` | |
| every week | One small repair update, three lines of news | One hour in the game with the players |

## Reading numbers without fooling oneself

Below 100 new players `rbx numbers` says "too early" and nothing else. Of 50 people two friends who left early would turn everything around. From 200 on the next day can be read, from 500 on the next week. The kit always says between which two values the truth probably lies.

It names **one** weak step, in the order of a visit, because nobody comes back who left in the first minute:

| What the numbers say | What it usually means | The one change |
|---|---|---|
| Visits crash | Too much memory on weak phones (`speed.android-memory`) | Fewer different pictures and meshes. Nothing else first |
| Many gone within 60 seconds | Long loading, a window over everything, a picture that promised something else | Away with the first window, first reward within 30 seconds |
| Half gone after three minutes | They understood it and were not moved | Sound, a visible jump of the number, a second goal in sight |
| Short visits | A door in the first ten minutes at which people give up | Look at the steps (Analytics > Funnels), repair one door |
| Few come back the next day | Finished after one visit | One reason for tomorrow that is seen before leaving |
| Few come back after a week | Nothing left to grow | A second thing that takes a week, an update with a date |
| Many come back, few buy | Healthy | Two or three small honest offers |

Then change this one thing, write it down, wait a week, read again. Two changes at once teach nothing.

**Compare honestly.** With a key the kit asks Roblox for the band of similar games (`numbers.compare`). Else it uses an open report about the most played games (`numbers.good-sample`): there 10.3 % come back the next day in the middle game (`numbers.next-day`) and one visit lasts 9.8 minutes (`numbers.session`). These are winners. The old rule "20 % is good, 40 % excellent" does not fit Roblox; do not repeat it.

Without a key: Creator Hub > the game > Analytics, the export button of a chart saves a table (`numbers.table-file`), then `rbx numbers --file FILE.csv --people 180`. All charts open only from about ten players a day on, for a week (`numbers.dashboard-from`).

## How games are found

- A few plays from anywhere, friends, a link, a video, make a game a candidate for the home page. From then on only people who came **through the home page** count, as an average per person (`found.average`). Friends and adverts neither lift nor harm the ranking (`found.ads-do-not-rank`).
- What counts most: starting after seeing the picture, not leaving at once (`found.leave-soon`, `found.leave-early`), days played, minutes played up to 60 a day (`found.minutes-counted`).
- There is no punishment for a bad start: the numbers are a moving window. An improved game is tried again.
- A game that looks like another one in name, pictures or place is recommended less (`page.no-copies`). So a starter game of this kit must be changed visibly before it is released: another world, another name, one own idea.

## Free ways to the first hundred

1. Ten friends, one after another, each alone, on a phone.
2. The link in chats where the person is already at home. One honest sentence, not a slogan.
3. A diary in short films: one strange, true sentence about the game each. Reports are uneven; do not promise anything.
4. The search: a name and a first sentence that say what one does.
5. An event with a date and the button "Notify me".

Never: bought visits, bought likes, programs that play or vote (`ai.no-robots-that-play`, compare the page in a browser). That can end the account.

**Adverts.** No money before 100 strangers have played and the first ten minutes hold. Then at most a small amount for a few days, only for the age group the game is open to, and only to learn something. The person decides and pays himself. More money is never the advice for a game that people leave.

## When to stop

After three honest rounds with one change each, and next-day return still below 5 %: say it kindly. "This one has taught us a lot. These parts were good: ... Shall we take them into the next small game?" Most makers of successful games made several before.

A game for ten friends is a success, too.
