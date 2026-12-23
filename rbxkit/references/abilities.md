# Abilities, and things on the back

Read this when somebody wants a skill, a power, a special move, a tool that does something, a boss attack, or anything that is lifted and carried. How a hit feels: `feel.md`. Enemies and weapons: `enemies-and-fights.md`.

## Think in this order

1. **Who has it, and why he?** It comes from a thing he holds or from what happened to him. A porter carries towers, so he can let one fall. "She is a fire mage" is no reason.
2. **Which sentence of the player does it answer?** "I got here too late." "I cannot be in two places." No sentence, no ability.
3. **The sign.** What does the other one see and hear before it lands, and is that long enough?
4. **The price**, seen in the world.
5. **The answer.** What can the other one do? Two answers of different kinds: one needs timing, one needs a place or a friend.
6. **Growth is another use**, never ten percent more: the same slam, but with the soup tower they stop to lick.
7. Only now look, sound, name.

Write down the first three ideas and strike them. Then `rbx cards new ability slam`, and answer its questions.

## The sum for the sign

`sign = 0.4 s to understand + way out / 16 studs a second + 0.1 s for the line`

| Hits players | Shortest sign |
|---|---|
| ring of 6, 9, 14 studs | 0.9, 1.1, 1.4 s |
| line 4 wide | 0.75 s |
| arm's length, can be blocked (`blocked = true`) | 0.5 s |

Against enemies of the game fairness needs none; 0.1 to 0.4 s give it weight. Escapes and blocks come at once. `Abilities.start` warns when a sign is too short.

## The price, best first

1. Something in the world is worse for a while: the tower leans, the lantern glows red.
2. Something shared gets less: the oil that keeps everybody alive.
3. The thing is busy: an umbrella that hangs on the gutter cannot be opened.
4. It wears out.
5. Waiting (`again`), when nothing else fits. For a verb of every ten seconds 0 to 4 s.

One price is good, two are enough. With three nobody remembers them.

## Make it

The card holds everything that is a number, a word, a sound. `rbx make` writes it into `Shared/Config/Cards.luau`; both sides read it.

```json
"ability": {
  "button": "SLAM", "keys": ["F", "ButtonX"], "order": 2, "big": true, "against": "enemies",
  "time": { "tell": 0.35, "active": 0.1, "rest": 0.4, "again": 0 },
  "shape": { "kind": "ring", "reach": 9 },
  "does": [{ "to": "guests in the ring", "what": "sit", "seconds": 1.6 }],
  "cost": [{ "what": "the tower stands crooked", "seconds": 2.5 }],
  "show": { "motion": "slam", "tell": { "sound": "whoosh" }, "land": { "effect": "slam", "shake": 0.4 }, "fail": { "sound": "deny" } },
  "card": "Everybody near sits for {does.0.seconds} seconds.", "first": "Too late? Slam it."
}
```

The server holds the deed, a few lines:

```lua
Abilities.start({ cards = Cards.abilities, enemies = { Waves }, deeds = { slam = {
	may = function(player) return Carry.room(player) end,          -- true, or false and a sentence for him
	go = function(player, event)
		local _, _, thing = Carry.put(player)
		Carry.busy(thing, event.card.cost[1].seconds)
		for _, one in event.hits do Waves.pace(one.id, 0, event.card.does[1].seconds) end
	end,
} } })
```

The device: `Abilities.start({ cards = Cards.abilities, on = { slam = { when = carries } } })` from `Kit/Client/Abilities`. `when` shows the button only while it makes sense. At most four buttons on a phone.

What you get: the press answers in the same picture; the server asks `may` twice, takes place and look from its own record, and sends the sign to everybody within 90 studs before the wait; what it refuses is taken back quietly. A device only says which button. Never send who was hit.

- **Hold**: `"hold": { "least": 0.35, "tap": true }`; `event.tap` and `event.power` (0 to 1) tell how. **As long as it is held**: `"until": "let go"`, the longest time is `active`.
- **Once per fall**: `"once": "fall"`, then `Abilities.renew(player, id)` on the ground.
- **An enemy**: a card without a button, `Abilities.foe(one, "hind-kick")`. The mark lies where the blow will land; whoever walked out is safe.
- **States**: `Waves.pace` and `Crowd.pace` (0 sits, 0.5 slower, 1.6 in a hurry), `PlayerStates.put(player, "sits", 1.2)`. The strongest counts, they never add up.
- Shapes: `ring`, `cone` (`angle`), `line` (`width`), `target` (the nearest one). The mark on the ground is drawn from the same numbers.

## Something on the back

`Carry` for towers, parcels, crates, a friend's lantern. A model with the tag `Carry` and the attribute `Kind` can be lifted; `foot` is half its width. `rules` say where it may stand (`PlaceRules`: road, water, slope, neighbours, closed places), and the answer is a sentence: "It would stand on the road."

- The carrier is slower, and the thing does nothing meanwhile: carrying is the weak moment.
- Whoever leaves, falls or walks into the water loses nothing: it stands again on the last good ground.
- `straps = 2`: it goes up only when two hold it. That makes "with my friends" binding.
- `CarryLook.start()` on the device lets a slammed one lean and rise again. The leaning is the clock.

Few things, and more places than things: else nobody has to carry.

## Look and sound, last

- Two senses for every sign: a pose or a mark, and a sound.
- The figure stays free. The brightest point lies where it lands, for 0.1 s.
- Size follows importance: the slam of every ten seconds is no explosion.
- `show.fail` is part of it. An ability that never fails has no edge.
- The name is what somebody there would shout. Button at most 8 letters, card at most 24 words, no studs, no percent, no "cooldown".

## Signs of slop

| Sign | Test |
|---|---|
| fireball, dash, heal for everybody | swap two figures: does anybody notice? |
| Shadow Burst, Void Slash | would a person shout it? |
| the same one in blue | make the picture grey |
| 25 harm, 10 s, 15 studs | why not 12? |
| the effect hides the figure | stop at the moment it lands: where does he look? |
| everything has a clock | cover the clocks: is there still a price? |
| nobody can do anything about it | write the answer, or take it out |

## Try it

`rbx play --only abilities`: one test player uses each ability without what it needs, rightly, too early and a hundred times forged; a second one stands beside and must see the sign first. When it needs a special moment, give the deed `try = function(player) ... end`; only this test calls it. It proves the rules. Whether it is fun, only somebody who plays it can say.
