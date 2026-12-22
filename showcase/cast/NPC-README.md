# Five villagers at work

| File | Villager | `work` | `special` |
|---|---|---|---|
| `npc_baker` | Bruno, the bear baker / Bác Gấu thợ bánh | kneads, throws the dough twice, catches it, slaps it down (8 s) | throws too high and wears the dough |
| `npc_angler` | Mimo, the cat with the cone hat / Mèo Mướp câu cá | casts, waits, fights a fish that is larger than the tub, loses it (10 s) | the fish slaps back |
| `npc_lantern` | Nguyệt, the moon rabbit / Thỏ Nguyệt làm đèn | paints a star lantern, lights it, lets it fly, takes a new one (10 s) | the lanterns light up one after another |
| `npc_drummer` | Cóc, the toad who calls the rain / Cóc Tía đánh trống | plays two bars, throws a stick, croaks (8 s) | a cloud comes and it rains |
| `npc_guard` | Trâu, the sleepy guard / Lính Trâu ngủ gật | nods off, blows a bubble, jerks awake, salutes (10 s) | three blows with the spear and steam from the nose |

All have `idle` and `greet` too. The files use the Blockbench "free" format 4.10.

## On a server

1. Install [BetterModel](https://modrinth.com/plugin/bettermodel) and copy the files into `plugins/BetterModel/models`. Version 2.2.0 runs on Java 21;
   versions from 3.0.0 on need Java 25.
2. Start the server. BetterModel writes `plugins/BetterModel/build.zip`: that is the resource pack for your players.
   `/bettermodel test npc_baker work` plays one clip in front of you.
3. Loop `work` near players, play `greet` when somebody comes close and `special` as a reward.

The head bone is called `h_head`, so BetterModel can turn it to the player. Bones with the prefix `fx_` are effects; every clip hides the
ones it does not use, so always keep a clip running.

`source/` holds the Python code that wrote the models. Inside the MinecraftKit repository the scripts run as they are.
