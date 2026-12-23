# Mythic suite: MythicMobs, ModelEngine, Crucible, MMOItems, Nexo and friends

For servers that own these plugins. Versions looked at: MythicMobs Premium 5.14.1, ModelEngine R4.2.0, MythicCrucible 5.13.1, MMOItems 6.10.1 with
MythicLib 1.7.1, Nexo 1.28, MythicHUD 1.3.6, MythicRPG 5.14.0, MythicArmors 5.13.4, MythicDungeons 2.2.0 on Paper 1.21.11 with Java 21. MythicEnchants
5.14.2.9 is compiled for **Java 25** and does not start on 21. The kit contains none of them: it writes configs, checks them and explains the log.

```text
python3 KIT/scripts/mythic_kit.py boss boss.json boss.bbmodel --out OUT      a boss of the kit's contract, ready to fight
python3 KIT/scripts/mythic_kit.py mobs mobs.json --out OUT                   mobs, skills, drops, spawners from a few lines
python3 KIT/scripts/mythic_kit.py items items.json --for nexo --out OUT      or mmoitems, crucible; --resource-pack PACK checks the models
python3 KIT/scripts/mythic_kit.py check SERVER/plugins --log SERVER/logs/latest.log
python3 KIT/scripts/mythic_kit.py find particlering                          parameters, aliases, link to the official page
python3 KIT/scripts/mythic_kit.py install OUT SERVER/plugins                 copies, adds to MMOItems files, keeps .bak
```

`example mobs` and `example items` print small descriptions to start from. Without ModelEngine the warning marks are red dust (`"marks": "particles"`), with it
they are flat models that fill up. Run `check` before every upload and after every edit by hand.

## Which plugin does what

| Wish | Owner | Why |
|---|---|---|
| Mobs, bosses, skills, spawners, drop tables | MythicMobs | Everything else of the family plugs into its skill language |
| Models and animation of mobs | ModelEngine | Reads `.bbmodel`, plays clips through `model{}` and `state{}` |
| Weapons with rolled stats, levels, gems, sets, upgrades, stations | MMOItems (needs MythicLib) | Item generation is its strong side, editable in game |
| Items whose skills are Mythic skills, furniture with skills | MythicCrucible | An item is a Mythic config like a mob |
| Custom blocks, furniture, glyphs, one resource pack for all | Nexo | Best pack merger, simple files |
| HUD, popups | MythicHUD | Own pack part, `rendertype_text` shader |
| Classes, talents, spells, reagents, parties | MythicRPG, or MMOCore beside MMOItems | Take one of the two worlds, not both |
| 3D armour on the body | MythicArmors, or an equipment model of the pack | It replaces the `entity` core shader |
| Own enchantments with skills | MythicEnchants | Enchantment = triggers plus Mythic skills |
| Instanced dungeons, rooms, objectives | MythicDungeons | Has own Mythic conditions and targeters (`@DungeonPlayers`, `room`) |

### One owner per thing

- **Items: MMOItems or Crucible, not both for the same sword.** Both store their own data on the item and both want to compute damage. Choose MMOItems when
  players compare rolled stats; choose Crucible when the item is about its skill. Mixed servers work if each item has one home.
- **Damage numbers.** With MMOItems, MythicLib computes damage. A Mythic `damage{a=7}` is then a flat hit; use `mmodamage{}` when item stats should count.
- **Resource pack: one plugin sends it.** ModelEngine, Crucible, MythicHUD and MythicArmors all generate files, but the player gets one pack.
  With Nexo: Nexo merges and sends. Without Nexo: Crucible merges and sends.
- **Furniture: Nexo or Crucible.** A chair in both plugins is two different blocks for the world.
- **Skills live in MythicMobs.** MMOItems abilities, Crucible items, enchantments and spells call them by name.

## Folder map

```text
plugins/
  MythicMobs/packs/<Pack>/        one folder = one thing you can copy, sell, delete
    packinfo.yml  Mobs/  Skills/  Items/  DropTables/  Spawners/  RandomSpawns/  equipment-sets.yml  stats.yml
    models/                       .bbmodel files, ModelEngine reads them here too
    Assets/models|textures|sounds for the pack generator of Crucible
  ModelEngine/blueprints/         .bbmodel files (file name = model id, lower case)
  ModelEngine/resource pack.zip   written by the plugin
  MMOItems/item/<type>.yml        many items per file; item-types.yml item-tiers.yml item-sets.yml upgrade-templates.yml crafting-stations/<id>.yml
  MythicLib/skill/<any>.yml       makes a Mythic skill known to MMOItems
  Nexo/items/<any>.yml            Nexo/pack/external_packs/<your pack>.zip   Nexo/pack/pack.zip (written by the plugin)
```

The old folders `MythicMobs/Mobs`, `Skills` and so on still work. Prefer packs: nothing of yours mixes with the examples of the plugin.

## A skill line

```text
- damage{a=8;pi=true} @PlayersInRadius{r=5} ~onTimer:100 <50% 0.3 ?!stance{s=calm}
  mechanic{parameters}  @targeter{...}      ~trigger:ticks health chance ?condition (?! not, ?~ of the trigger, ?@ of each target)
```

- Triggers (`~onSpawn`, `~onTimer:20`, `~onDamaged`, `~onSignal:x`) belong into mobs and items. In a file of `Skills/` they do nothing.
- No targeter in a metaskill = the targets that were handed down. No targeter in a mob line = usually the trigger, often nobody.
- A location is handed down as well: `skill{s=Rain} @TargetLocation` fixes the spot now, everything in `Rain` can wait and still use `@targetedLocation`.
- `Conditions` test the caster, `TargetConditions` the target, `TriggerConditions` who caused it.
- Times are ticks (20 = one second), only `Cooldown` and `cooldown=` are seconds.
- The angle of `@LivingInCone{a=96}` is the whole opening, 48 degrees to each side. `@LivingInLine{r=1.3}` reaches 1.3 blocks to each side of the line.
- Lists inside a line need the spaces: `[ - delay 5 - ignite{t=20} ]`, and two spaces after `conditions=[`.

## Minimal examples

A mob that warns before it hits:

```yaml
# packs/Marsh/Mobs/brute.yml
BogBrute:
  Type: HUSK
  Display: '<#8FBF6A>Bog Brute'
  Health: 60
  Damage: 6
  Options:
    MovementSpeed: 0.22
    PreventOtherDrops: true
  Skills:
  - skill{s=BogBrute_Slam} @target ~onTimer:20
  Drops:
  - IRON_NUGGET 1to3 0.5
```

```yaml
# packs/Marsh/Skills/brute.yml
BogBrute_Slam:
  Cooldown: 8
  Conditions:
  - offgcd true
  TargetConditions:
  - distance{d=0to4} true
  Skills:
  - gcd{ticks=40}
  - particlering{p=flame;radius=4;points=40;a=1} @self
  - delay 20
  - sound{s=entity.generic.explode;v=1;p=1} @self
  - skill{s=BogBrute_SlamHit} @PlayersInRadius{r=4.3}
BogBrute_SlamHit:
  Skills:
  - damage{a=8}
  - throw{v=7;vy=3}
```

A sword in MMOItems whose right click casts a Mythic skill needs three files:

```yaml
# MMOItems/item/sword.yml
FROSTFANG:
  base:
    material: DIAMOND_SWORD
    name: '&bFrostfang'
    model: demo:frostfang             # assets/demo/items/frostfang.json of the pack
    attack-damage: {min: 10, max: 14}
    ability:
      wave: {type: FROST_WAVE, mode: RIGHT_CLICK, cooldown: 6}
# MythicLib/skill/frost.yml
FROST_WAVE:
  source: mythicmobs:FrostWave
  name: Frost Wave
  parameters:
    cooldown: {name: Cooldown, item: 6}
# MythicMobs/packs/Frost/Skills/frost.yml holds the skill FrostWave
```

A chair in Nexo that uses a model of a `pack_kit.py` pack (the zip lies in `Nexo/pack/external_packs/`):

```yaml
oak_chair:
  itemname: <yellow>Oak Chair
  material: PAPER
  Components:
    item_model: demo:oak_chair
  Mechanics:
    furniture:
      hitbox:
        interactions:
        - 0,0,0 1,1.2
      seats:
      - 0,0.4,0
```

The same chair in Crucible: `Type: FURNITURE`, `Options: ItemModel: demo:oak_chair`, and a section `Furniture:` with `Material: PAPER`,
`Model: demo:oak_chair`, `Hitbox:` and `Seats:`.

## Bosses

`mythic_kit.py boss` turns a boss of the contract in [boss-craft.md](boss-craft.md) (`.bbmodel` plus `boss.json`) into a MythicMobs pack. What it does, and
what to copy when you write a boss by hand:

1. **Blueprint.** Adds the bone `hitbox` if the model has none (cube = size, height of the pivot = eyes; without it the boss suffocates), renames `h_head` to `hi_head` so that jaw
   and horns turn along, lets `death` hold its last frame, and sets the **override** flag on every clip that plays once. Without it ModelEngine mixes the clip with `idle`,
   and effect bones that idle keeps at scale 0 (beams, rings, flames) stay invisible.
2. **Base entity.** Iron golem with `Damage: 0`, AI cleared, then only `movewithindistanceoftarget` and `lookattarget`: all damage comes from skills.
3. **One skill at a time.** `~onTimer:10` calls one `randomskill`. Every skill has the condition `offgcd`, a distance and an own cooldown, and starts with
   `gcd{ticks=length + pause}`. `randomskill` leaves out what is not ready.
4. **Lock.** `look{force=true;immediately=true} @target` first, then `aura{...;components=[ - stun{facing=false} ]}` for the length of the clip: a walking mob
   faces its path, 20 to 50 degrees beside the player, and the aura holds whatever is left of that. Without `force=true` 6 of 27 casts started by a command
   had the mark beside the player, up to 34 degrees; with it none of 27. An aura ends by itself, `setai{ai=false}` does not.
5. **Mark on the ground.** A hidden mob per size (`CrescentHorn_Warning_Cone`, its size in the comment above) with a flat model whose red floor fills up in one second. It removes itself with `remove{delay=N} ~onSpawn`,
   so nothing stays behind when the boss dies in the middle of a cast. It needs `cullconfig{blockedcull=false}`: ModelEngine hides models that lie behind
   blocks, and a flat mark on the floor counts as behind the floor.
6. **Hit.** On the tick of the clip: particles, sound, and one small skill (`CrescentHorn_TripleSwing_Damage`) on `@PlayersInRadius`, `@PlayersInRing`, `@LivingInCone` or `@LivingInLine`.
7. **Second form.** A stance. `~onTimer:5 <50%` starts it once, `defaultstate` swaps idle and walk, an aura cancels damage during the change. `partvisibility{pid=...;v=true}`
   shows the parts of the second form that a line at `~onSpawn` had hidden, and takes away what has fallen off once the clip is over. So one clip per attack is enough.
8. **Arrival and death** play by themselves: ModelEngine starts the clips `spawn`, `idle`, `walk` and `death`. Do not start them again.

Several hits less than half a second apart need `ignoreinvulnerability=true;preventimmunity=true`, otherwise every second one is swallowed.

## Load order and resource pack

1. MythicLib before MMOItems, MythicMobs before Crucible, RPG and Enchants. The plugins declare this; you only have to have them all.
2. MythicMobs loads files in two passes. Mechanics of add-ons are looked up at the end, so messages about unknown mechanics come late in the log.
3. ModelEngine imports models when the server is up, then zips its pack. Nexo waits for that and merges it by itself (`Pack.import.model_engine`).
4. Your own pack goes into `Nexo/pack/external_packs/`. Crucible has `external_packs/` and `Generation.Import.FromLocation` in `config-generation.yml` for this.
5. After a new model: `/meg reload models`, then `/nexo reload pack` (or `/mm items generate` with Crucible).
6. **Two plugins, one shader file: the last one wins.** ModelEngine and MythicArmors both bring `core/entity`; MythicHUD and Nexo's animated glyphs both bring
   `core/rendertype_text`; the kit's own shader packs may bring either. Nexo leaves out ModelEngine's shaders by default. Decide who keeps the file and test it.
7. **Two plugins put your pack on the internet by default.** MythicCrucible: `Generation.Deployment.Enabled: true` with `Type: MCPACKS` in
   `MythicMobs/config/config-generation.yml` uploads the pack to a public pack host at every start and asks every player to load it. Nexo:
   `Pack.server.type` is a server of the Nexo team. For packs with bought or private art, and on every test server, set `Enabled: false` and `type: NONE`
   (or `SELFHOST`) **before the first start with your files**. It also ends the second pack question that players get when both plugins are installed.

## Mistakes that really happen

| Seen | Cause |
|---|---|
| The whole file is missing | A tab, a line one space too deep, or `: ` inside a text without quotes. One such line removes every mob of that file |
| A skill never runs, no message | Trigger misspelled (`~onAtack`), trigger inside a metaskill, missing targeter, creative mode |
| Something does nothing, and the log is clean | MythicMobs reports unknown mechanics, conditions, targeters, skills and drops. It says **nothing** about unknown triggers, parameters, options, AI goals, potion types, bar colours, an unclosed bracket or a missing animation. `check` finds these |
| Boss dies too fast | `Health` above 1024: `settings.attribute.maxHealth.max` in `spigot.yml` caps it |
| Effects of a clip are missing, the body moves | Override flag missing on that animation (Blockbench: right click on the animation), see Bosses |
| Model stands still or is a horse armour item | Player has no resource pack, or the state name differs from the clip name |
| Mob suffocates or looks at the feet | Bone `hitbox` missing, or its pivot is not above 0 |
| Server freezes on a cast | Two skills call each other without a delay |
| Attack animation comes after the damage | `~onAttack` fires at the hit: cancel it, play the clip, wait, then damage |
| Ability unknown in MMOItems | A Mythic skill needs an entry in `MythicLib/skill/` first |
| MMOItems: `Could not find stat with ID 'ITEM_MODEL'` | The stat for the item model is called `model`, not `item-model` |
| MMOItems: `Could not register type ...: Config cannot be null` | An own type needs the section `unident-item` with name and lore |
| MMOItems: a crafting station does not load, `"config" is null` | Since 6.10.1 every station needs `gui-layout` and `preview-gui-layout`; the kit writes both |
| Item is a purple and black cube | The item model id is wrong, or the pack with `assets/<ns>/items/` is not merged |
| Spawner edits vanish | The plugin writes spawner files while it runs. Edit them with the server stopped or with `/mm spawners set` |

## Performance

- `~onTimer` 10 or higher; one timer that picks a skill instead of ten timers. For effects use an aura that ends.
- Targeters up to 32 blocks, 48 for bosses. `limit=` where one target is enough.
- 60 to 120 particles per burst, `a=1` with points instead of `a=20` on every point.
- Every bone with cubes is an entity for the client. 60 to 110 bones are fine for one boss, not for a swarm: 10 to 20 bones for common mobs.
- `Despawn: true` or `CHUNK` for everything a spawner makes, `CheckForPlayers: true`, `MaxMobs` as low as it still feels full.
- `/meg health` and `/spark profiler` tell the truth. Leave ModelEngine's culling on.

## Test

1. `mythic_kit.py check plugins/`: zero errors.
2. Start the server, read `mythic_kit.py log logs/latest.log`: nothing that is yours.
3. Survival mode, not creative: creative players are not targeted. `/mm mobs spawn Name`, then stand still, step aside, run away.
4. One skill alone: a copy of the mob with `- skill{s=Name_Slam} @target ~onSignal:slam`, then `/mm signal <uuid> slam`. `/mm test cast Name_Slam` casts it from you.
5. Damage in numbers: a survival player without armour, `gamerule natural_health_regeneration false`, more health than the whole skill takes. Four ways to
   measure nonsense, all of them happened here:
   - `effect clear` in the same tick as `effect give ... instant_health` removes the healing before it works. Wait, then read the health.
   - The player dies in the middle and comes back with full health. The sum is negative or far too small.
   - The player stands at the edge of a zone and the boss takes a small step before the cast. Log the distance on the tick of the hit. In the pack the zones
     begin and end 0.3 (half a player) outside the numbers of `boss.json`. Keep another 0.3 from that edge: within 0.05 blocks of the inner edge of a
     `@PlayersInRing` the same cast at the same place hit twice and missed twice. The reason is not known.
   - A headless bot is not moved by a push, a real player is and may leave the next zone. The number of a bot is the most a skill can take.
6. Count what stays: `/execute if entity @e[type=armor_stand]` after a fight, and after killing the boss in the middle of a skill.
7. Items: `/mm items give`, `/mi give TYPE ID`, `/nexo give`. Look at them in hand, on the ground and in the inventory; place and break furniture.

## Rules

- Never pass on a plugin jar, its default configs or its example models, and never touch a licence check. What you generate here is yours.
- Table of names: `data/mythic-reference.json`, made from [wiki.mythiccraft.io](https://wiki.mythiccraft.io) and [docs.phoenixdevt.fr](https://docs.phoenixdevt.fr) by
  `showcase/mythic/build_reference.py`. Nexo: [docs.nexomc.com](https://docs.nexomc.com). A name the table does not know is an error only if no add-on brings it.
- Java addons against these plugins: [plugin-routing-index.md](plugin-routing-index.md) and `query_api.py`. Lag audit of a single file: `mythic_mmo_auditor.py`.
