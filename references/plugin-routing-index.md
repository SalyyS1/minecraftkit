# Plugin Routing Index

Choose the plugin that already owns the requested domain, then integrate through its strongest boundary.
How each of them works inside: [plugin architecture and logic](../docs/plugin-architecture-and-logic.md).

| Domain | Primary plugin | Strongest reviewed boundaries |
|---|---|---|
| Item types, templates, stats, generation, crafting, upgrades, gems, sets | MMOItems | stat/type/template/crafting registries, builders, lifecycle events |
| Classes, skills, attributes, professions, quests, parties, guilds, XP, resources | MMOCore | `MMOCoreAPI`, loader SPI, registries, `PlayerData`, events |
| Custom equipment layout and slot restrictions | MMOInventory | inventory/restriction managers, provider/data models, equip/update events |
| Multiple character profiles and proxy handoff | MMOProfiles | Bukkit `ProfileProvider` service, profile modules, lifecycle events |
| Models, bones, animations, VFX, hitboxes, mounts, model screens | ModelEngine | `ModelEngineAPI`, model interfaces, behavior/animation registries, events |
| Mythic item mechanics, equipment skills, furniture, recipes | MythicCrucible | item/recipe registries, mechanics/conditions/targeters, Bukkit/Mythic events |
| Instanced dungeons, rooms, checkpoints, objectives, matchmaking | MythicDungeons | dungeon/session/instance managers, registries, lifecycle events |
| Enchant definitions, levels, triggers, mechanics | MythicEnchants | enchant registry/config loaders, Mythic skill hooks, enchant events |
| Mob, boss and skill definitions, drop tables, spawners | MythicMobs | config packs, own mechanics/conditions/targeters/drops through its events ([ecosystem catalog](ecosystem-plugin-apis.md)) |
| Mythic-centric RPG profiles, stats, classes, quests, storage | MythicRPG | managers/registries, player aggregate, storage providers, events |
| Config scripting, variables, stations, shops, auction, economy, multi-source items | CoreTools | script context/factories, variables/station events, item-source registration |

## Config Or Code

Most wishes for this family need no Java. Try the config first, with [mythic-suite.md](mythic-suite.md) and `scripts/mythic_kit.py`:

| Wish | Way |
|---|---|
| Mob, boss, skill, drop table, spawner, set, station, furniture | Config, written by `mythic_kit.py boss`, `mobs`, `items` |
| Something in the configs does nothing | `mythic_kit.py check` and `log`, before anybody opens an IDE |
| A mechanic, condition or drop that no plugin has | Addon that registers it in the MythicMobs load events; name it with an own prefix |
| Own data, quests, economy around the fights | Addon that listens to the death, spawn and loot events and keeps its own state |

## Boundary Rules

- Prefer service/API/event/registry contracts over direct manager fields.
- When two plugins can own the same state, pick one authority and project derived state into the other.
- ModelEngine owns presentation geometry; combat/progression plugins own gameplay truth.
- Inventory contents are not automatically profile-safe; bind them to a profile lifecycle module or synchronized holder.
- CoreTools and Mythic skill systems are orchestration layers. Avoid making script context the durable source of truth.
- Use adapters for optional dependencies and return a clear disabled/degraded status when absent.

Server-ecosystem plugins (permissions, economy, placeholders, regions, NPCs, holograms, packets, crossplay, worlds, scripting, models, custom items) are routed through [ecosystem-plugin-apis.md](ecosystem-plugin-apis.md); prefer their published API artifacts over the deep-catalog plugins only when they own the domain (for example LuckPerms for permissions, Vault for economy access).

Aliases used in requests may omit pluralization: MythicDungeon maps to the catalog name `MythicDungeons`; MythicEnchant maps to `MythicEnchants`.
