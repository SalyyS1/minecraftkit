# Five villagers at work

| File | Villager | At work, a loop | Greeting | Something special |
|---|---|---|---|---|
| `npc_baker` | Bruno, the bear baker / Bác Gấu thợ bánh | `knead`: kneads, throws the dough twice, catches it, slaps it down (8 s) | `wave` | `dough_on_head`: throws too high and wears the dough |
| `npc_angler` | Mimo, the cat with the cone hat / Mèo Mướp câu cá | `fishing`: casts, waits, fights a fish that is larger than the tub, loses it (10 s) | `lift_hat` | `fish_slap`: the fish slaps back |
| `npc_lantern` | Nguyệt, the moon rabbit / Thỏ Nguyệt làm đèn | `painting`: paints a star lantern, lights it, lets it fly, takes a new one (9.6 s) | `bow` | `light_lanterns`: the lanterns light up one after another |
| `npc_drummer` | Cóc, the toad who calls the rain / Cóc Tía đánh trống | `drumming`: plays two bars, throws a stick, croaks (8 s) | `croak` | `rain`: a cloud comes and it rains |
| `npc_guard` | Trâu, the sleepy guard / Lính Trâu ngủ gật | `doze`: nods off, blows a bubble, jerks awake, salutes (10.4 s) | `salute` | `halt`: three blows with the spear and steam from the nose. `sleep` is a loop for a guard one can sneak past |

All have `idle` too. The files use the Blockbench "free" format 4.10.

## On a server

1. Install [BetterModel](https://modrinth.com/plugin/bettermodel) and copy the files into `plugins/BetterModel/models`. Version 2.2.0 runs on Java 21;
   versions from 3.0.0 on need Java 25.
2. Start the server. BetterModel writes `plugins/BetterModel/build.zip`: that is the resource pack for your players.
   `/bettermodel test npc_baker knead` plays one clip in front of you.
3. Loop the work clip near players, play the greeting when somebody comes close and the special one as a reward.

Earlier versions of these files called these clips `work`, `greet` and `special`. If your configs call them, change the configs together with the files.

What you find in the outliner:

- `hitbox`: the box that players click or hit. The table, the tub and the drum stand outside of it. ModelEngine needs it. If you put a villager on a mob with
  BetterModel 2.2.0 and players near him lose the connection when he appears, delete this bone: that version sends its box too early now and then.
- `hi_head`: turns to the player together with ears, hat and eyelids, in BetterModel and in ModelEngine.
- `tag_name`: an empty point above the head for a name.
- `flour`, `splash`, `stars`, `rain`, `sleeping`: folders with the effects. Every clip hides what it does not use, so always keep a clip running.

`source/` holds the Python code that wrote the models. Inside the MinecraftKit repository the scripts run as they are.
