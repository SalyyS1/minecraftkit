# Play tests: what they prove, and what only people can say

Read this after `rbx play`, when a test finds a fault you do not see, and before you write "it works".

## Which test when

| When | Command | Time on a quiet computer |
|---|---|---|
| after every small change | `rbx check --fast`, then `rbx play --fast` | under 15 seconds |
| before you show something | `rbx check`, `rbx play` | about a minute |
| something about saving | `rbx play --only returner` | seconds |
| something about messages, shops, prizes | `rbx play --only forger` | seconds |
| an ability, something that is carried | `rbx play --only abilities` | seconds |
| rounds, enemies, many players | `rbx play --only crowd` | |
| "is it clear?" | `rbx play --step new --player tim` | as long as you play |
| the rules of the game | `tests/NAME.test.luau`, run by `rbx check` | a moment |

`rbx play` needs the helper r-engine, a free program made by others. Ask once: "May I download a small free program that plays the game for me? It is a separate program called r-engine." Then `rbx doctor --fix --with r-engine`. Without it only rules and server scripts are tried, and the report says so.

## Reading the report

1. The first line tells one visit in a sentence: "After 5 seconds the first reward, then from second 20 to 69 nothing new." This is the most useful line of all.
2. `BAD` with file and line: repair it.
3. `look`: may be meant so. Decide, and say why.
4. `skipped`: did not run. Never count it as passed.
5. **A busy computer** is no fault of the game: what was cut off is `skipped`, with the second it came to. Close other programs and run the part again, or let `rbx play` without `--fast` take its time. "A script never lets go" is something else: the same place stopped the game twice, so there is a loop without `task.wait()`.
6. "The mark points to a place that I cannot reach": go there with `rbx look --stand X,Z --at X,Z`, and look what stands in the way.

The page `out/play/index.html` shows the visits with pictures and is good to show to the person.

## The first minutes, by the clock

| Until | Good | When not |
|---|---|---|
| second 10 | the newcomer moves towards something | turn the start, one arrow (`first-minute.md`) |
| second 30 | the first reward | move it nearer |
| minute 1 | the first choice or purchase | cheaper |
| never | more than 60 seconds without anything new | something small in between, a second goal in view |

## Playing with a mind of one's own

`rbx play --step new --player tim`, then one act for each call: `walk 3`, `press "Buy"`, `use 3`. The answer says in words what the player sees. `rbx play --step --help` lists the acts.

It is honest only when the one who plays does not know the code. Start a helper of your own for it, give them this help and the sentence "play for three minutes and say what you expected and what happened", nothing about the game.

## Tests of the rules

Everything that calculates lies in `Shared/Rules` and can be played without Roblox. `tests/round.test.luau` of a new project shows the form: a `check(name, right)`, and `process.exit(1)` when something is wrong. Test what costs trust: prices, chances, who wins, what a save looks like after an update. When you repair a fault, first write the test that shows it.

## What no test here can say

Say it each time, in one line: how it feels in the hand, whether it is fun, sound, the speed of a real phone, a real purchase, and saving on the servers of Roblox.

The word "works" is for what was played by the test players or by a person. For the rest: "calculated", or "not tried yet".

## With people

One person, on a phone, who has never seen it. Say nothing. Write down the first moment at which the thumb stops, and what the person says without being asked. Three people show more than a hundred test players.
