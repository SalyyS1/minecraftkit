# From a wish to a finished game: rule, stations, cards

Read this when a game begins, when somebody asks for a character, a skill or a story, and when a game "has no soul". `rbx status` names the station and the next step.

## The rule comes first

`rbx cards new heart` asks:

1. What may the player **not** do, or what does he not have?
2. What happens when he **fails**?
3. What does a **friend** do that he cannot do alone?

`rbx games KIND` has questions that help. Write ten answers and strike the first three: everybody has those. A wish of two kinds has its best rules where both meet. Then one sentence that begins with "You" and names the things: "You search the desks for pages, and when the bell rings you sit down on a chair." Place, owner and trouble come last, chosen so that one can **see** the rule.

If each new thing needs an excuse of its own, change the rule, not the things. "With my friends" binds you: something must take two.

## Seven stations

| Station | You do | To go on |
|---|---|---|
| picture | heart, then three pictures with one sentence each (`rbx look --mood`) | the person picks one |
| action | first alone, without looks: the one action with what it needs to be felt, for horror darkness, one lamp and three sounds, for a race wind and speed (`rbx games KIND`), until the test players show that the rule is needed. Then the first playable version, see below | the person says "again" |
| first set | the cards of the first set: action, answer **and reward** | `rbx cards` has nothing to repair |
| corner | one of each kind in final quality; the rest stays grey | the person says: this is my game |
| sets | one set after the other, then the weakest thing goes | `rbx cards close SET` |
| numbers | prices, waves and ways as sums | nobody is stuck, one person has played it beside you |
| show | page and pictures from the heart, `rbx cards release`, `rbx ship` | a clear yes |

The person meets **three moments**: which picture, play it, is this your game. The rest is your work and is not announced; the list is there when he asks (`rbx cards list`). Write what he said under Shown in `PROGRESS.md`: `- action: Lan played nine times and said "again"`.

Nobody says "again"? Back to the rule. No figures and no second set before that.

## What the first playable version must have

A person plays it as a player and not as a tester. "It is only a trial" excuses nothing. All four, or it is not shown:

1. **Others.** Something to do with another player that one enjoys, helpers when one is alone, and a way to try it with a friend at once.
2. **Money.** One kind, with a picture everybody knows. The first coin within 15 seconds, the first purchase within 90, and what is bought is seen by the others.
3. **Seen.** Real light, real colours, figures that stand out from the ground on a phone. No grey boxes, no fog that hides the way.
4. **Understood.** One line says what to do now, in at most six words. Show the first picture to somebody who knows nothing: what do I do, what do I get, who is with me? If he guesses wrong, repair the picture and not the text.

Small is fine: one place, one round, three things to buy.

## Is the rule needed?

This check is worth more than all others. One test player keeps the rule, one ignores it: he never carries, never sits down at the bell. If he gets nearly as far, make fewer of what is scarce, or punish earlier.

- A sum is enough at first: `tests/rule.luau` plays both with the numbers of the cards and ends with the line `rule: keeps 8 lamps, ignores 3`. `rbx cards rule` runs it.
- Played by hand: `rbx cards rule --keeps 8 --ignores 3 --of lamps`.
- Again at the station numbers: the kit notices when they have changed.

## The card

One small file for each thing: `rbx cards new KIND ID`, with person, foe, ability, thing, place, screen, sound. Crowd gets none.

| Field | What stands there |
|---|---|
| `name`, `set` | what people there call it; what it is finished together with |
| `without` | what the game **loses** when it is gone: a decision, a way, something one has to know |
| `see` | what the eye sees, without a word |
| `needs` | one to three names, one way, down to `rule`; `friend` when it takes two players |
| `make` | what is still a stand-in; `[]` when nothing is |
| a table | what the game reads: `tower`, `foe`, `ability`, `screen` |

A person has two more: `wants`, one line, and spoken `lines`.

```json
{
  "name": "Classroom Chair", "set": "the first bell",
  "without": "nobody would have to hurry when the bell rings",
  "see": "a name carved into each back; at one desk only dust in the shape of a chair",
  "needs": ["rule"], "make": ["chair with a name in its back"],
  "chairs": { "fewer": 1 }
}
```

- **What cannot say `without` is not made.** It is the line the person hears.
- Each fact stands once. No biography, no page beside the cards. A number gets a reason only after a test has changed it: `"tried": { "foe.speed": "at 14 nobody got away" }`.
- An opponent has fields by kind (`rbx cards new hunter ID`, `new guest ID`). A hunter: what it senses, reach, speed, what stops it, what happens to who is caught.
- An ability has a price one can see: the thing in his hand is busy, crooked, dark.
- `rbx make` writes the tables into `Shared/Config/Cards.luau`; scripts read `Cards.foes.potling.speed` there.

## One evening

For "just make me a fishing game": one rule, one set, about six cards, and the corner is the set. Then say what one can play, what is grey, what comes next.

## Before a release

`rbx cards release` keeps the game back while a stand-in is left or nobody has played it. What no person has tried is called "not felt by anybody".
