# Bosses, mobs and items for the Mythic plugins

Configs for servers that already own MythicMobs, ModelEngine, MythicCrucible, MMOItems or Nexo. The plugins are not in here: only our own models and our own
files, and the script that writes and checks them (`scripts/mythic_kit.py`).

| File | What |
|---|---|
| `build.py` | builds `site/downloads/mythic-bosses.zip` from the five bosses of `showcase/bosses` |
| `PACK-README.md`, `PACK-HUONG-DAN.md` | the guides inside that zip |
| `examples/marsh-mobs.json` | two swamp mobs with skills, loot, a spawner and natural spawns |
| `examples/season-weapons.json` | a sword, a glaive, a gem, a material, a tier, a set, a forge for MMOItems, with a Mythic skill on right click |
| `examples/christmas-furniture.json` | three pieces of the Christmas furniture for Nexo or Crucible |
| `build_reference.py` | makes `data/mythic-reference.json` from saved pages of the official wiki |

## Try it

```text
python3 -B showcase/mythic/build.py --keep out                      the boss pack as files, and checked

python3 -B scripts/mythic_kit.py mobs showcase/mythic/examples/marsh-mobs.json --out out --lang vi
python3 -B scripts/mythic_kit.py items showcase/mythic/examples/season-weapons.json --for mmoitems --out out --resource-pack four-seasons-resources.zip
python3 -B scripts/mythic_kit.py items showcase/mythic/examples/christmas-furniture.json --for nexo --out out --resource-pack christmas-furniture-resources.zip
python3 -B scripts/mythic_kit.py check out
python3 -B scripts/mythic_kit.py install out /path/to/server/plugins
```

The two resource packs lie inside `four-seasons-pack.zip` and `christmas-furniture.zip` on the download page.

## Measured damage

All 30 skills in one run on a private server: Paper 1.21.11, difficulty normal, MythicMobs Premium 5.14.1, ModelEngine R4.2.0. "Planned" are the numbers in
`showcase/bosses/data/boss_*.json`, hit by hit; "Measured" is the health a survival player lost, read on every tick. All 33 lines match, and every hit came on
its tick or one tick earlier. "Distance" is in blocks from the middle of the boss. Three skills have two lines, because no single place is inside all of their zones.

| Boss | Skill | Distance | Planned | Measured |
|---|---|---|---|---|
| Khorundal | Temple Slam (`slam`) | 3.8 | 12 + 5 = 17 | 12 + 5 = 17 |
| Khorundal | Marching Pillars (`pillars`) | 3.7 | 6 + 8 = 14 | 6 + 8 = 14 |
| Khorundal | Buried Sun (`beam`) | 4.7 | 5 + 5 + 5 + 5 = 20 | 5 + 5 + 5 + 5 = 20 |
| Khorundal | Rocket Fist (`fist_throw`) | 5.7 | 9 | 9 |
| Khorundal | Stone Carousel (`rock_spin`) | 2.4 | 6 + 6 + 6 = 18 | 6 + 6 + 6 = 18 |
| Khorundal | Sun Nova (`explode`) | 4.75 | 14 + 8 = 22 | 14 + 8 = 22 |
| Crescent Horn | Harvest Reap (`triple_swing`) | 1.5 | 7 + 7 + 11 = 25 | 7 + 7 + 11 = 25 |
| Crescent Horn | Moonfall (`jump_slash`) | 2.7 | 13 | 13 |
| Crescent Horn | War Bellow (`roar`) | 1.5 | 4 | 4 |
| Crescent Horn | Moon Furrow (`ground_cut`) | 3.7 | 12 | 12 |
| Crescent Horn | Bronze War Drum (`war_drum`) | 6.4 | 7 + 10 = 17 | 7 + 10 = 17 |
| Crescent Horn | Bronze War Drum (`war_drum`) | 1.5 | 6 | 6 |
| Crescent Horn | Horn Toss (`horn_charge`) | 1.5 | 13 | 13 |
| Red Light | Pile Driver (`pile_driver`) | 1.5 | 12 | 12 |
| Red Light | Scrap Magnet (`magnet_pull`) | 4.65 | 2 + 2 + 2 + 10 = 16 | 2 + 2 + 2 + 10 = 16 |
| Red Light | Red Light (`laser`) | 3.7 | 4 + 4 + 4 = 12 | 4 + 4 + 4 = 12 |
| Red Light | Cone Barrage (`cone_rockets`) | 5.7 | 6 + 6 + 6 + 6 = 24 | 6 + 6 + 6 + 6 = 24 |
| Red Light | Green Light, Go! (`truck_ram`) | 1.5 | 15 | 15 |
| Red Light | Overheat (`steam_blast`) | 1.5 | 8 | 8 |
| Red Light | Overheat (`steam_blast`) | 5.5 | 8 | 8 |
| Orzhakar | Wing Gale (`wing_gust`) | 1.5 | 5 + 4 = 9 | 5 + 4 = 9 |
| Orzhakar | Lightning Lance (`lightning_breath`) | 5.7 | 5 + 5 + 5 = 15 | 5 + 5 + 5 = 15 |
| Orzhakar | Storm Rings (`stomp`) | 3.75 | 6 + 6 = 12 | 6 + 6 = 12 |
| Orzhakar | Tail Cyclone (`tail_spin`) | 1.5 | 8 | 8 |
| Orzhakar | Skyfall Dive (`dive`) | 4.6 | 12 + 5 = 17 | 12 + 5 = 17 |
| Orzhakar | Thunder Cage (`lightning_cage`) | 3 | 7 + 10 = 17 | 7 + 10 = 17 |
| Orzhakar | Thunder Cage (`lightning_cage`) | 5.8 | 7 | 7 |
| Krakemund | Nut Crack (`bite`) | 1.5 | 8 + 8 = 16 | 8 + 8 = 16 |
| Krakemund | Candy Scythe (`cane_swing`) | 1.5 | 9 | 9 |
| Krakemund | Special Delivery (`gift_throw`) | 3.7 | 6 + 6 = 12 | 6 + 6 = 12 |
| Krakemund | Midnight Bell (`bell_ring`) | 3.75 | 5 + 5 + 5 = 15 | 5 + 5 + 5 = 15 |
| Krakemund | Icicle Row (`ice_spikes`) | 3.7 | 7 + 9 = 16 | 7 + 9 = 16 |
| Krakemund | Runaway Key (`spinning_top`) | 1.5 | 5 + 5 + 5 + 5 = 20 | 5 + 5 + 5 + 5 = 20 |

Since this run some skills have other names, clips end a few ticks earlier, and one clip per attack serves both forms; damage, zones and the moments of the hits are the same.
The parts that appear and disappear in the second form were seen in the game with a real client, for all five bosses.

How it was measured, and what that means for a real fight:

- The player wears no armour and does not heal by himself. Armour lowers the numbers.
- He was held on his spot, so a line is the most a skill takes at that place. The hits push. How far they push a real player, and whether he then leaves the
  next zone, was not measured.
- The boss was set facing the player before every cast. The table says nothing about turning; that was tested on its own, see below.
- Every distance is at least 0.3 blocks away from every edge. Close to an edge the result is not reliable: of ten casts with the player at most 0.05 blocks
  inside the inner edge of a ring, seven hit and three missed. The reason was not found.

An earlier table showed four mismatches. The numbers in the files were right, the measurement was not:

| Skill | First run | Why |
|---|---|---|
| Midnight Bell | 10 of 15 | The player was put at 3.25, the last ring counts from 3.2. The boss took a step first. The replay had 3.13 blocks and gave 10 again. |
| Bronze War Drum | 7 of 17 | The player was put at 5.75. Between 4.8 and 5.7 only the middle ring (7) reaches him. Six replays with the old commands: 7 three times, 17 three times. Two of the 7 came after a step of the boss (5.54 and 5.43 blocks), one at 5.75 without a step. Held at 5.25 he takes 7. The first run did not write down the distance, so which of the two it was stays open. |
| Skyfall Dive | 12 of 17 | The player was put at 4.0, the ring counts from 3.9. After a step of the boss it was 3.93, which is still inside, but only just. Four casts at 3.93: two hit, two missed. Only partly explained: see the note on edges above. |
| Lightning Lance | "-989" of 15 | The healing before it was cancelled. The player had 11 health left and died on the third hit. |

## Measured turning

A walking boss faces its path. Before it is locked for a cast it has to be turned to the player, otherwise the mark and the hit point past him.
Red Light, cast by a command 0.05 to 0.95 seconds after it was set down 5 blocks from the player, so it was just setting off or already walking:

| Line in the skill | Casts | Mark more than 5 degrees beside the player | Worst |
|---|---|---|---|
| `look{headonly=false;immediately=true} @target` (before) | 27 | 6 | 33.6 degrees |
| `look{headonly=false;force=true;immediately=true} @target` (in the pack) | 27 | 0 | 0.0 degrees |

The seven casts filmed with the finished pack (all five bosses) were at 0.0 degrees too. Casts started by a timer, as in a real fight,
were right with both lines (17 casts before, 16 after, worst 0.5 degrees).

`clip.mp4` and `lance.webp` show the pack in the download. `bell.webp` is older; its rings are round, so the turn does not change the picture.

How the plugins fit together, folder map, mistakes and test recipe: `references/mythic-suite.md`.
