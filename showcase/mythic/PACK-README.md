# Five bosses for MythicMobs and ModelEngine

Orzhakar the storm dragon, Khorundal the temple colossus, Red Light the road-works giant, Crescent Horn the buffalo warlord, Krakemund the nutcracker king.
Six skills each, a second form at half health, marks on the ground before every hit, boss bar, loot. Everything in this folder was made for MCKit; the
plugins are not included.

You need: **MythicMobs Premium 5.14**, **ModelEngine R4.2**, Paper 1.21.11.

## Install

1. Copy `plugins/MythicMobs/packs/MCKitBosses` into the same place on your server. The models lie inside, ModelEngine finds them there.
2. Want Vietnamese names? Copy the content of `tieng-viet/` over it.
3. Restart. ModelEngine writes `plugins/ModelEngine/resource pack.zip`. Nexo merges it by itself; otherwise give that zip to your players.
4. In survival mode, on flat ground with 20 blocks of space: `/mm mobs spawn Khorundal`

| Boss | Name in commands |
|---|---|
| Orzhakar, The Unchained Storm | `Orzhakar` |
| Khorundal, Warden of the Buried Sun | `Khorundal` |
| Red Light | `RedLight` |
| Crescent Horn, Warlord of the flooded fields | `CrescentHorn` |
| Krakemund, The Nutcracker King | `Krakemund` |

`/mm mobs killall` clears the stage.

## Change it

- **Health, speed, bar:** `Mobs/boss_*.yml`. Khorundal is meant to have 1200 health. The game stops at 1024 until you raise
  `settings.attribute.maxHealth.max` in `spigot.yml`.
- **Damage, push, effects:** the small `..._Damage` skills in `Skills/boss_*.yml`. **How often:** `Cooldown`. **Pause between skills:** `gcd{ticks=...}`.
- **Size of a zone:** change it in two places, the mark (`summon{type=MCKitBosses_Warning_...}`) and the targeter of the hit. Or change the number in the boss file of
  the kit and let `mythic_kit.py boss` write the pack again.
- **Loot:** `DropTables/boss_*.yml`. Items of other plugins work too: `mmoitems{type=SWORD;id=NAME} 1 0.1`, `nexo NAME 1 0.1`.
- **A fixed place:** `/mm spawners create BossRoom Khorundal`, then `/mm spawners set BossRoom cooldown 3600` and `leashrange 24`.

You may use and change models and configs on your server, also on one that earns money. Keep this credit where people can find it:
*MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit*. Do not sell the files, changed or unchanged.
