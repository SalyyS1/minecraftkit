# RPG Feature Design

How to design and build combat, skills, quests and events for a Paper server so that they feel good and survive real
players. The working example is `showcase/rpg`: SeasonBlades (combat) and SeasonQuests (quests, boss). Paths like
`GroundWarnings` name classes there.

Facts are for Paper 1.21.11 and were checked in the game unless marked otherwise.

## Contents

- [Choose the approach](#choose-the-approach)
- [Combat loop](#combat-loop)
- [Damage and stats](#damage-and-stats)
- [Input, mana, cooldowns](#input-mana-cooldowns)
- [Visuals without a resource pack](#visuals-without-a-resource-pack)
- [Telegraphs](#telegraphs)
- [Hit feedback](#hit-feedback)
- [Mobs and bosses](#mobs-and-bosses)
- [Quests](#quests)
- [Saving](#saving)
- [Balancing](#balancing)
- [Minimal example](#minimal-example)
- [Pitfalls](#pitfalls)
- [Testing](#testing)
- [Building on other RPG plugins](#building-on-other-rpg-plugins)

## Choose The Approach

| Need | Do |
|---|---|
| The server already runs MMOItems, MythicMobs or similar | write an addon, see the last section |
| A few special weapons | one listener, one config file, no classes or levels |
| Classes, skills, levels | the structure on this page |
| Skill numbers that owners tune | numbers in YAML, behaviour in code |
| Skills that owners invent without code | a skill language; that is a project of its own, use MythicMobs |
| Own weapon looks, no resource pack | `item_model` with the id of another vanilla item, and a config switch for the ids of a pack |
| Skill effects | display entities for shapes, particles for dust and sparks |

Before the code, write one line for each: what the player presses, what they see, what it costs, what the enemy can do
about it, what is saved.

## Combat Loop

A loop that works: **melee gives mana, skills spend it, enemies announce, players move.**

- Give each class one job. Three skills are enough: one to get in, one to change the situation, one that pays off.
- Skills of one class should help each other: pull enemies together, then hit the area.
- An enemy without an announced attack is only a health bar. A player without a reason to move only clicks.

## Damage And Stats

Put the formula in one class without Bukkit types. Melee, skills, healing and tests call it.

```text
damage = base * power * (1 + perLevel * (level - 1)) * (1 + treeBonus) * critical * 100 / (100 + defense)
```

- `100 / (100 + defense)` never reaches zero and never turns negative. A plain subtraction does both.
- Bonuses of the same kind are added, different kinds are multiplied. Otherwise ten small bonuses explode.
- Roll the critical hit outside and pass it in, so the formula stays testable.

Hand the result to the game in one of two ways:

| Hit | How |
|---|---|
| Weapon swing | change `EntityDamageByEntityEvent` when the damage type is `PLAYER_ATTACK` |
| Skill | `target.damage(x, DamageSource.builder(DamageType.MAGIC).withCausingEntity(p).withDirectEntity(p).build())` |

`MAGIC` skips vanilla armour, so your formula decides alone. It also keeps skill hits apart from swings without a flag.
Call `setNoDamageTicks(0)` before a skill hit, or the half second of vanilla immunity swallows it.

Vanilla scales a swing by its attack charge before the event. Give the weapon a known attack damage, for example 10;
then `event.getDamage() / 10` is the charge, and spam clicking stays weak.

## Input, Mana, Cooldowns

Combos of clicks need no key and no mod. Let them **start with a right click**, so normal fighting never casts.

- Use an item without its own right-click action (blaze rod) and set `item_model` to `minecraft:trident`. A real
  trident, spear, bow or shield starts its own use and the clicks are lost.
- `PlayerInteractEvent` does not fire for a left click that hits an entity. Count that click in the damage event.
- One press on a block reaches the server twice: first with the block, then as a click into the air. Drop only an air
  click that follows a block click of the same button within
  60 ms. A filter for every fast repeat also drops real clicks of laggy players, which arrive in bundles.
- Do not use `ignoreCancelled = true` on `PlayerInteractEvent`: a click into the air counts as cancelled.
- Forget a combo after about 1.2 seconds, and also offer a command such as `/blades cast <skill>`.

Cooldowns are a map from name to "ready at". Inject the clock. `tryStart` checks and starts in one call. Check in this
order and always say why it failed: profile loaded, right weapon, alive, level, cooldown, mana.

The action bar is the right place for mana and cooldowns. Send it every 5 ticks; the client hides it after about two
seconds.

## Visuals Without A Resource Pack

Block, item and text displays with interpolation give smooth shapes for a few packets. `DisplaySpawner` does this:

1. Spawn with `setPersistent(false)`, brightness 15/15, the start pose, and yaw and pitch 0. A display inherits the
   rotation of its location.
2. At least one tick later set `interpolationDelay = 0`, `interpolationDuration = n` and the end pose. A move in the
   spawn tick is not animated.
3. Remove it after a fixed lifetime. Keep all of them in a set and clear the set when the plugin stops.

Good to know:

- A block display grows from its corner, an item display from its centre. To turn a block around its middle, use
  `offset - rotation * (scale / 2)` as translation.
- To move something 15 blocks, change only the translation. One packet, perfectly smooth, no teleport.
- To follow a player, teleport every 2 ticks with `setTeleportDuration(2)`.
- A see-through flat rectangle is the background of a text display with one space: scale `(8 * x, 4 * z)` blocks, turned
  -90 degrees around X. `GroundWarnings.drawRectangle` has the exact offsets.
- Water and other fluids are invisible in a block display. Use stained glass.
- Leaves in a block display have the default green, not the biome colour. `TINTED_LEAVES` particles take any colour.
- Use 20 to 60 displays for a skill. Particles alone look thin; displays alone look like toys.

## Telegraphs

A telegraph answers two questions: where, and when. The outline is the area. A second ring grows inside and touches the
outline at the moment of impact.

- Draw and test with the **same numbers** (`ShapeMath.inCircle`, `inLane`, `inCone`).
- The attacker stands still while it announces.
- 20 ticks for a small area, 26 to 32 for a big one. Under 15 ticks people with 150 ms ping cannot react.
- One colour means danger everywhere. Player skills use other colours.
- Decide the hit when the time is over, with the positions of that moment.

## Hit Feedback

| Layer | Light hit | Heavy hit |
|---|---|---|
| Damage number | white, small | bigger; gold when critical |
| Particles | a few `CRIT` | more, plus one `SWEEP_ATTACK` |
| Sound | one, high | two, low (`ITEM_MACE_SMASH_GROUND`) |
| Pause | none | hold the target 3 ticks, then throw it |
| Knockback | small | away from the centre, a little up |

The short pause (hitstop) makes a hit heavy. Set the target's velocity to zero for 3 ticks and only then apply the push.
Do not switch the AI off for it: if something interrupts you, the mob stays frozen.

## Mobs And Bosses

- Mark custom mobs with a string in the `PersistentDataContainer`. Other plugins and quests read that id.
- Set health, damage, speed, `SCALE` and armour colour from a config. A wither skeleton at scale 2.4 with a crown of
  displays is a boss without any model.
- The health bar is a text display that rides on the mob. Its own timer removes it when the mob is gone.
- `setPersistent(false)` for all of them. A crash then leaves nothing in the world.
- `setShouldBurnInDay(false)` for zombies and skeletons.
- Monsters do not exist on peaceful difficulty: they vanish in the next tick.

Boss attacks follow a **fixed order**, not a dice roll. Players learn it, and that is the fun. Change the order and
shorten the pauses at half health. Keep the order in a small class and test it.

Run an event as a state machine that gets two numbers per second, living players and living enemies, and answers with
the phase that begins (`EventRun`). Cover the ugly paths: everybody leaves, time runs out, a mob falls out of the arena.

## Quests

Separate three things: the definition (YAML), the state (`QuestLog`, no Bukkit) and the world (listeners).

| Objective | How to count |
|---|---|
| kill | `EntityDeathEvent` with `getKiller()`; match the custom id and the entity type |
| collect | compare with the inventory and take the items at hand-in. Counting pick-ups pays for dropping an item twice |
| reach | check the distance twice per second. Do not listen to `PlayerMoveEvent` |
| talk | click on the NPC |

- Status: locked, available, active, ready, finished. `finish()` returns true once; pay only then.
- Daily quests: use the day number as random seed. Everyone gets the same list and nothing has to be stored. Let the
  owner set the time zone.
- NPC: the `Mannequin` entity (1.21.9 and later) looks like a player. `setImmovable(true)`, `setInvulnerable(true)`,
  `setDescription(null)` or the client prints "NPC" below the name. `PlayerInteractEntityEvent` comes once per hand.
- Quest text: native dialogs, see [Dialogs and client actions](dialogs-and-client-actions.md). A dialog can stay open
  for minutes, so check every rule again when the button is pressed.
- Sidebar: one scoreboard per player, `Score.customName(...)` for the text and `NumberFormat.blank()` to hide the
  numbers. No teams, no invisible colour codes. Send only when a line changed.

## Saving

Details and code are in [Database, configuration, and runtime](database-config-and-runtime.md). For RPG data:

- Save what the player earned: class, level, experience, tree, quests, currency. Mana and cooldowns may reset.
- Save quest state and reward in one transaction.
- No profile yet means no skills. Never invent an empty one.
- Ranks of a tree node that no longer exists are ignored and the points come back.

## Balancing

Decide seconds first, numbers second. Values of the showcase at level 1 (base 6, no tree):

| Thing | Value | Reason |
|---|---|---|
| Melee | 6 per hit, 1.8 hits per second, about 11 per second | the baseline for everything |
| Normal mob | 40 health | about 4 seconds of melee |
| Quick skill | power 1.6 to 2.1, 4 s, 18 to 20 mana | like two hits, but it moves you or reaches far |
| Area skill | power 2.6 to 3.2, 6 to 14 s | pays off with two or more targets |
| Lasting skill | power 0.5 to 0.7 per half second | best on enemies that cannot leave |
| Mana | 100, 5 per second, 6 per full hit | three or four skills, then you must fight |
| Elite | 180 health, defense 40, ground slam | about 23 seconds alone, one thing to learn |
| Boss | 900 health, defense 30, 7 damage, attack every 4.2 s, then 2.8 s | measured: 113 s for one level 20 player without tree points. With 420 health it was 34 s, too short to see every attack |
| Level | 60 * level^1.5 experience | level 2 after 3 mobs, level 10 after about 330 |

Defense 40 multiplies health by 1.4. Growth of 6 percent per level doubles the damage near level 18; let mobs grow in
the same step or keep the maximum level low.

## Minimal Example

One skill with a telegraph, damage and clean-up. `tasks`, `stage`, `telegraphs` and `combat` are the classes above.

```java
static void sunFlare(Cast cast) {
    Location center = cast.aim();                       // ray trace, then down to the ground
    double radius = cast.spec().radius();               // from YAML
    cast.telegraphs().circle(center, radius, 16, Material.YELLOW_CONCRETE, Color.fromARGB(90, 0xF2, 0xCC, 0x8F));
    cast.tasks().later(center, 16, () -> {              // region scheduler
        Pose thin = Pose.at(0, 8, 0).scaled(0.05, 16, 0.05);
        BlockDisplay beam = cast.stage().block(center, Material.OCHRE_FROGLIGHT, thin, 18);
        cast.stage().glide(beam, 1, 2, thin.scaled(radius * 0.5, 16, radius * 0.5));
        cast.stage().glide(beam, 8, 8, thin);
        cast.sound(center, Sound.ITEM_FIRECHARGE_USE, 1.2, 0.6);
        cast.strikeCircle(center, radius, Impact.HEAVY, 0.6, 0.55);   // same radius as the drawing
    });
}
```

## Pitfalls

| Symptom | Cause and fix |
|---|---|
| Combo never completes on the ground | the double event of a block click; see Input |
| Skill hits once, then nothing | damage immunity; `setNoDamageTicks(0)` |
| Effect appears at the end position at once | the pose was changed in the spawn tick |
| Shape is turned by a strange angle | the display inherited the yaw of the player |
| Health bars float around after a reload | their timer died with the plugin; remove passengers directly |
| A crown or aura stays after the boss died | its timer belonged to the boss and died with it; let the decoration own the timer and check `isValid()` of the boss |
| The boss is dead but the event goes on | minions were still alive; let them fall with the boss |
| A thin projectile is invisible to the caster | the camera is right behind it; leave a trail on the ground |
| A wave never ends | one mob is outside the arena; bring it back when it is too far away |
| Reward twice | the button of an old dialog; `finish()` must return true only once |
| Mobs vanish at once | peaceful difficulty |

## Testing

1. **Without a server**: formula with a table of expected values, combo reader and cooldowns with a fake clock, level
   curve, tree rules, quest state, event machine, boss order, storage, and the shipped config and language files.
2. **On a server with a client**: cast every skill by real clicks, once in the air and once looking at the ground. Look
   from the third person; `/attribute @s minecraft:camera_distance base set 8` moves the camera back.
3. **Interrupts**: reload, quit, die and `/kill` the mobs in the middle of each skill. Then count what is left:
   `execute if entity @e[type=block_display]`.
4. **Soak**: ten minutes of repeated casts and events. The entity count returns to its start value, the log is empty,
   `/mspt` stays flat. Count **before** any reload: a reload cleans up and hides a leak.
5. **Restart** and check level, quests and currency.

## Building On Other RPG Plugins

For addons to MMOItems, MMOCore, MythicMobs, ModelEngine and similar plugins:

- Find a symbol with `scripts/query_api.py` before you use it. Label each claim `VERIFIED_BYTECODE`, `DERIVED_SOURCE`,
  `ORIGINAL_DESIGN` or `UNVERIFIED`. `docs/rpg-feature-catalog.md` gives ideas, not proof.
- One plugin owns each value. If MMOCore owns mana, read it there and never keep a second number.
- Put each foreign plugin behind one adapter class. Check at start that it is there and in a version you know.
- Store ids, not objects of the other plugin; its reload replaces them.
- Lore, model bones, packets and menus show state. They never decide it.
- When a value is missing, refuse trades and rewards, but let visuals fail quietly.
- Say in the design: behaviour, what is out of scope, plugin versions, who owns which value, what happens on
  disconnect, reload and a missing plugin, and how it was tested.
