# A Server From Zero

For people who want a server and cannot code: ready-made plugins chosen, installed and configured, players let in, trouble explained. Checked for Paper 1.21.11 on 22 December 2026. Running, backup and deploy in depth: [hosting](hosting-vps-sftp-ops.md). Own look (map, items, menus): [project workflow](project-workflow.md).

`S` = `python <minecraftkit-root>/scripts/server_setup.py`. Standard library only. The user never types these commands; you do.

| They say | Do |
|---|---|
| "I want a survival server for my friends", "mở sv sinh tồn cho 20 người" | `S plan "their words"`, tell the result in three sentences, then `S make` |
| "which plugins do I need", "cần plugin gì" | `S plan`: a table with reason, size and cost |
| "add homes / shop / claims / login" | `S add NAME --folder FOLDER` |
| "it does not work", "lỗi rồi", a log | `S check FOLDER` or `S check latest.log` |
| "my rank is not shown", "không hiện rank" | `S check FOLDER`, then the part Ranks below |
| "nobody can join", "bạn em không vào được" | `S join-help --folder FOLDER --address WHAT_THEY_TYPE` |

## The workflow

```text
 IDEA --> KIND + SIZE --> HOST --> BASE --> LOOK --> PLUGINS --> RIGHTS --> TEST --> OPEN --> BACKUPS --> GROWING
  |          |             |        |        |          |           |         |        |         |           |
 user     assistant      user    S make   mckit.py    S add     S make     S start   user    assistant   assistant
 talks    decides        pays             new, look             groups     S check   says    restores    measures,
                                                                + a bot              yes     one         then changes
             ^                                                               |
             +------------- a wish does not fit: change it here -------------+
```

| Step | Who | Ask | Choose without asking | Done when |
|---|---|---|---|---|
| 1 Idea | user | what should players do there? | name, language of the texts | one sentence both agree on |
| 2 Kind and size | assistant | how many play at the same time? | kind, plugins, memory | `S plan` was told in plain words |
| 3 Host | user pays | at home or rented? friends only or public? | size of the plan | somebody can switch it on, and it has enough memory |
| 4 Base | assistant | yes to the Minecraft EULA | version 1.21.11, all settings | `S start` prints only `ok` lines |
| 5 Look | assistant | which theme? | everything else | the user saw pictures (`mckit.py look`) |
| 6 Plugins | assistant | only wishes that cost money | the free plugin per job | `S check` finds nothing that BREAKS |
| 7 Rights | assistant | who is in the team? | what each rank may do | a normal player tried the admin commands and failed |
| 8 Test | both | join and play ten minutes | the test list below | user walked around, one friend joined from outside |
| 9 Open | user | say yes | whitelist off, address, rules | strangers can join, the team knows how to ban |
| 10 Backups | assistant | where may a copy lie? | rotation | one restore was tried on another port |
| 11 Growing | assistant | what do players complain about? | measuring first | one change at a time, with a way back |

At most one round of questions. Without an answer take: survival, 20 players, language of the user, bought accounts, no Bedrock.

## Commands

| Command | What it does |
|---|---|
| `plan "words"` | reads kind, players, memory, Bedrock, offline and language from English or Vietnamese words. Options win over words: `--kind survival|smp|skyblock|lobby|rpg|boxpvp|creative`, `--players`, `--memory GB`, `--bedrock`, `--offline`, `--language`, `--name`, `--add PLUGIN` |
| `make FOLDER "words"` | downloads with checksum, writes settings, ranks, menu, kit, shop, start scripts, and `GUIDE.md` or `HUONG-DAN.md` with a reason for every change. `--java` also puts Java into the folder |
| `start FOLDER --accept-eula` | first start on this computer only: places the guide and the floating text, protects a lobby, then proves that every plugin is enabled and kept its settings, and stops. "This computer was too busy" is no fault of the server: close other programs and run it again |
| `add NAME --folder FOLDER` | one plugin with what it needs; refuses a second plugin for the same job |
| `check FOLDER_OR_LOG` | names the plugin that is missing or failing; BREAKS, RISK, NOTE, each with what to do; exit code 1 when something breaks |
| `join-help` | tests from the server outwards; the first BAD line is usually the reason |
| `refresh` | maintainers: newest versions into `data/server-setup.json`; repeat the real server test afterwards |

`make` refuses a folder with other files. For a server that already exists use `check` and `add`; `add` never writes over a file that is there. After `add` give the ranks their rights yourself. A map, menus or items made with `mckit.py` go into the same folder with `mckit.py deploy --folder FOLDER`: [hosting](hosting-vps-sftp-ops.md), part 5.

**Java 25.** Paper 1.21.11 itself runs on Java 21. Several current plugins do not: WorldEdit, FancyNpcs, DecentHolograms and BentoBox are built for Java 25 and fail with `UnsupportedClassVersionError`. The start scripts check it. BetterModel stays at 2.2.0, the last version that also runs on Java 21; 3.0.0 and later are for Minecraft 26.

## Which plugin for which job

One plugin per job. All of these are free; sources, versions and licences are in `data/server-setup.json`.

| Job | Plugin | Usual paid choice |
|---|---|---|
| ranks and rights | LuckPerms | |
| bridge between money, chat and ranks | VaultUnlocked (reports itself as Vault) | |
| /home /tpa /spawn /kit, money | EssentialsX with Chat and Spawn | CMI, 15 EUR |
| player list | TAB | |
| land claims | GriefPrevention | Lands, 14.70 EUR |
| shop menu | EconomyShopGUI | ShopGUI+, 20 USD |
| menus | DeluxeMenus | |
| guide figure, floating text | FancyNpcs, DecentHolograms | |
| who broke it, undo | CoreProtect | |
| protected spawn or arena | WorldGuard with WorldEdit | |
| newer players on 1.21.11 | ViaVersion (older ones: ViaBackwards) | |
| phone players | Geyser with Floodgate, needs ViaVersion | |
| login in offline mode | AuthMe Reloaded | |
| islands | BentoBox with BSkyBlock and Level | |
| bosses, skills | MythicMobs free edition, AuraSkills | MMOItems, 19.99 EUR |
| finished bosses | BossStage of this kit, needs BetterModel 2.2.0 (`S add bossstage` brings both) | ModelEngine |
| quests | `mckit.py add quests` (no plugin), or Quests: it makes every start 30 seconds longer | |
| own items | the pack this kit builds, or CraftEngine (beta) | ItemsAdder, Oraxen, 19.99 EUR each |
| plots | PlotMe (small project) | PlotSquared, 15 EUR |

A paid plugin offered for nothing is stolen and often carries a back door. Say no in one sentence and name the free way. Never use `/reload`: restart.

## Memory and players

Rules of thumb used by `plan`; measure with `/spark` before you buy more.

| Kind | 10 players | 20 players | 50 players |
|---|---|---|---|
| friends (smp) | 3.5 GB | 4.5 GB | 6.5 GB |
| survival | 4 GB | 4.5 GB | 6 GB |
| skyblock | 3.5 GB | 4 GB | 5.5 GB |
| lobby with minigame | 2.5 GB | 3 GB | 4 GB |
| RPG | 5.5 GB | 6 GB | 8.5 GB |

This is the number for Java (`-Xmx`). The computer or plan needs about 1.5 GB more. Memory does not cure lag: one fast processor core does, and a lower `view-distance`. Prepare the world with Chunky before opening (`/chunky radius 3000`, `/chunky start`): making new land is the heaviest work of a survival server.

## Where to run it

| Place | Good for | Honest limits |
|---|---|---|
| Own computer, same house | trying, family | off when the computer is off |
| Own computer, router forwards the port | a few friends | needs a public address; friends see your home address; upload speed is the limit |
| Own computer with a tunnel (playit.gg and others) | carrier NAT, no access to the router | a longer way, so more ping; you depend on the service; read its limits for free users |
| Free host | first steps | little memory, waiting time, goes to sleep, often no own jar |
| Rented Minecraft server with a panel | most people | you cannot change Java flags or the firewall; ask for a second port when you want Bedrock |
| VPS | 24/7, several servers | you care for updates, firewall and backups: [hosting](hosting-vps-sftp-ops.md) |

**Router at home**
1. Give the computer a fixed address in the router page.
2. Forward TCP 25565 to it. For Bedrock also 19132, TCP and UDP.
3. Compare the internet address on the router page with the one a "what is my IP" page shows. Different, or starting with 100.64 to 100.127, 10., 172.16 to 172.31 or 192.168.: carrier NAT or a second router. Then forwarding cannot work. Ask the provider for a public IPv4 address, use a tunnel, or rent.
4. Let somebody outside test. Many routers cannot reach their own public address from inside.

`S join-help --router-ip ADDRESS` explains the address. Its questions marked ASK are for the user.

## Ranks and rights

`make` writes four groups that inherit upwards: `default` (member), `vip`, `mod`, `admin`. LuckPerms keeps them as readable files in `plugins/LuckPerms/yaml-storage/groups/`.

| Rule | Why |
|---|---|
| Everybody who joins is in `default` | a dangerous right there is a right for strangers |
| Never `*`, `essentials.*`, `minecraft.command.*` for a group | it includes commands that stop or destroy the server |
| `op` only for the owner | operators ignore all ranks |
| VIP gets comfort, not strength | Minecraft's rules, see Payments |
| Admins cannot hand out ranks | otherwise one stolen account owns the server |

- Give a rank after the player joined once: `lp user NAME parent set mod`. Look why something is refused: `lp verbose on`, let the player try, `lp verbose off`.
- **LuckPerms only stores the prefix.** In chat it is shown by EssentialsX Chat (`{PREFIX}` in `chat.format`), in the player list by TAB (`%luckperms-prefix%`). No prefix in chat means: no chat plugin, no Vault, or a format without `{PREFIX}`. `{DISPLAYNAME}` already contains it; both together show it twice.
- Colours in YAML start with `&`, so the text must stand in quotes.

## Menus, shop and money

- `/menu` is `plugins/DeluxeMenus/gui_menus/menu.yml`. A button is `material`, `slot` (0 is top left, nine per row), `display_name`, `lore`, `click_commands`. `[player] home` runs as the player, `[console] ...` as the server, `[close]` closes. Use `[console]` only with fixed text; a player-made name inside it is dangerous.
- `/shop` is EconomyShopGUI: `sections/` are the buttons, `shops/` the goods with `buy` and `sell`. `-1` switches one direction off. The setup hides spawners, spawn eggs, enchanted books, potions and "everything else", because they replace playing by buying.
- Money leaks where something sells for more than its parts cost. Before you change a price, check every recipe that makes the item.
- Kits: `delay` is in seconds, `-1` means once.
- Floating text: `/dh`, figures: `/npc help`. Both are saved by the plugin.

## Phone players (Bedrock)

Geyser translates, Floodgate lets them in without a Java account, ViaVersion is needed because Geyser speaks the newest Minecraft. `auth-type: floodgate`, `enforce-secure-profile=false`.

- Open port 19132 for **TCP and UDP**: since the new connection method TCP finds the server and UDP carries the game. Old guides name only UDP.
- Rented server: the host must give you a second port; write it to `bedrock.port`.
- Their names start with a dot, so they never collide with Java names. In commands and whitelist use the dot too (`fwhitelist` for Floodgate).
- Own item models and shaders do not appear by themselves. EconomyShopGUI has forms for Bedrock; chest menus work but look different.

## Offline mode and login plugins

`online-mode=true` means Minecraft proves who somebody is. With `false` a name is only a claim: a stranger types the owner's name and is the owner. Minecraft's rules expect bought accounts.

AuthMe asks for the password in a Minecraft window before the player is in the world; commands (`/register`, `/login`) are the second way. A test player without a screen cannot answer the window and is thrown out after the time limit: for such a test set `settings.registration.dialog.preJoin.enable` and `postJoin.enable` to false.

When the user still wants it: AuthMe (passwords are stored with BCrypt), nobody operator, rights only through ranks. Tell them: who later joins with a bought account in online mode has another id, so inventory and homes stay behind. Never switch online mode off to "fix" an invalid session. Behind Velocity the servers have `online-mode=false` on purpose: then they must be reachable through the proxy only.

## Payments and votes

Minecraft's official text: [Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines), section "Servers and hosting". In short, checked on 22 December 2026; the page decides, and you give no legal or tax advice:

| Allowed | Not allowed |
|---|---|
| the same entry price for everybody | something that gives a competitive advantage or spoils the game of others |
| cosmetics, except capes | capes or something that looks like them |
| donations, with rewards for the whole server | a donation reward only the donor can use |
| own server currency without real value | currency that can be paid out, moved to other servers, or looks like Minecoins |

Also required: prices visible before joining, a purchase history for buyers, content for all ages.

- **Payment provider**: Tebex has a free plugin for Paper. Vietnamese phone cards and bank transfer go through local providers: choose one with a signed callback and a written contract; none was tested here.
- **A callback comes twice.** Providers repeat it when the answer is slow. Save the payment id first, under a unique key, then give the goods; an id that is known gets "ok" and nothing else.
- Believe only the signed callback or a question to the provider's server, never what a player or a browser says. Compare amount and currency with your own price list.
- The player may be offline: store the reward and hand it out at the next visit.
- Secrets stay in a private file or environment variable, never in chat, screenshots, a public repository or a backup you share. Leaked once means: make a new one.
- Test with the provider's test account before the first real payment.
- **Votes**: `azuvotifier` receives them on port 8192 with its own key and token; a second plugin turns them into rewards. Not part of the tested setup. Count one vote per site and day yourself.

## An old world on a new version

1. Stop the server. Copy the whole folder. Work only on the copy. **There is no way back** after a world was opened in a newer version.
2. Write down the old version, the plugins and what each one saved.
3. New folder with `S make`, take the worlds over, then the plugin folders one at a time. `S check` after each.
4. Start on another port. Look at the spawn, a big base, one farm, one chest shop, one claim.
5. Leave out `--forceUpgrade`: land is converted when somebody comes near. [Paper advises against it](https://papermc.io/news/1-21-7) unless there is a special reason, mainly worlds older than 1.13.
6. Old land keeps its old ground and caves; new kinds of landscape begin where nobody has been.
7. Tell the players a date, move, keep the old copy for a month.

## Griefing and lost items

1. Do not repair by hand first: it hides the traces.
2. Look: `/co inspect`, then click the place. Or `/co lookup u:NAME t:2h r:30`.
3. Undo only that: `/co rollback u:NAME t:2h r:30`, first with `#preview`. Undo the undo with `/co restore` and the same words.
4. Ban, then close the hole: claim or region missing, too many rights, offline mode, a dupe.
5. CoreProtect knows only what happened after it was installed. Everything else needs a backup: restore to another folder and take over the one region, not the whole world.

Backups: stop the server or use `save-off`, `save-all flush`, copy, `save-on`; keep the newest, one per day, one per week, one on another machine. The tested recipe is in [hosting](hosting-vps-sftp-ops.md), part 4.

## Error lines and what they mean

Read the **first** error and the last `Caused by` below it; the rest is usually a consequence. `S check latest.log` does it and also reads the complaints of the Mythic plugins. The tool `mc_diagnose_server_log` uses the same reader. X is the name from the log. A plugin is a suspect only when it stands in the stack trace of that very error.

| Line in the log or on the screen | Meaning | Do |
|---|---|---|
| UnsupportedClassVersionError | The plugin needs a newer Java (class file 65 = Java 21, 69 = Java 25). | Install that Java and start with it. |
| Unknown/missing dependency plugins: [X] | A plugin needs X, and X is not there or did not load. | Install X. If it is there, look for its own error further up. |
| Ambiguous plugin name | The same plugin is in the folder twice. | Delete the older file. |
| Unsupported API version | The plugin was made for a newer Minecraft. | Take the version of the plugin for 1.21.11. |
| Jar does not contain plugin.yml | The file is no server plugin: a mod, a source archive or a broken download. | Download the plugin again from its own page. |
| Error occurred while enabling X | X gave up while starting. The reason stands in the lines with Caused by. | Read Caused by. Often a wrong version of X or a broken settings file in plugins/X. |
| Could not pass event E to X | X makes an error every time this event happens, so what X should do then does not happen. | Compare the settings of X with a fresh copy, update X, or send its author the lines. |
| Error in a command or task of X | X makes an error while it works. | Update X, or send its author the lines. |
| Failed to load function X | The game skips the whole function X, because one of its lines is wrong. Commands of plugins do not exist yet when functions load. | Correct the line named below the error. Write a plugin command as a macro line ($...). |
| Thread failed main thread check | A plugin touches the world from the wrong thread. On Folia that means: it was not made for Folia. | Update the plugin named in the lines below the error; on Folia take one that says it supports Folia. |
| NoSuchMethodError, NoClassDefFoundError | Plugin and server, or two plugins, do not fit together. | Update the plugin named in the lines below the error. |
| ScannerException, ParserException, InvalidConfigurationException | A settings file has a typing mistake. The log names line and column. | Correct that line: spaces instead of tabs, text in quotes. |
| You need to agree to the EULA | The owner has not accepted Minecraft's rules yet. | Read aka.ms/MinecraftEULA, then eula=true in eula.txt. |
| FAILED TO BIND TO PORT | The port is taken, usually by the same server still running. Or server-ip holds an address this computer does not have. | End the other server; leave server-ip empty. |
| already locked (session.lock) | Another server has this world open. | End the other Java process. Do not delete the file while it runs. |
| OutOfMemoryError | Java's memory is full: too many players, chunks or a plugin that keeps too much. | Look at a spark heap report; then more -Xmx or fewer plugins. |
| Could not reserve enough space, insufficient memory | The start script asks for more memory than the computer has free. | Smaller -Xms and -Xmx, or close other programs. |
| Unable to access jarfile, Invalid or corrupt jarfile | paper.jar is missing, has another name or is damaged. | Download it again and keep the name. |
| Can't keep up! | The server needed more than 50 ms per step. Now and then is normal, above all after the start; many times means lag. | Nothing for a single line. When it keeps coming: make a spark profile while it lags; lower view-distance. |
| The server has stopped responding (watchdog) | The server stood still and its watchdog wrote down what it was doing. Without a plugin in that report this computer was too busy. | Close other programs and try again. A plugin in the part Server thread dump is the suspect. |
| The database does not answer | A plugin cannot reach its database, or name and password are wrong. While it waits the whole server may stand still. | Is the database running? Compare address, name and password in the settings of the plugin. |
| Failed to verify username, invalid session | The player's login at Minecraft is not valid: launcher too long open, or no bought account. | Restart game and launcher. Do not switch online-mode off for this. |
| not whitelisted | The whitelist is on and the name is not on it. Since Minecraft 26.3 every new server starts with it on. | /whitelist add NAME, or white-list=false in server.properties and a restart. |
| Failed to load registries, datapacks can't load | The server refuses to start because of a data pack in the world. After an update to 26.x that is nearly always a pack made for an older Minecraft. | Stop, move the packs out of world/datapacks one by one and start again until it runs; get the pack for the new version. Nothing of the world is lost. |
| Overworld settings missing | The world was not taken over completely, usually after an update from 1.21 to 26.x that broke off, or a copied world without all of its folders. | Restore the copy made before the update and let the new version take it over once more, without stopping it. |
| IP forwarding / Unable to verify player details | Proxy (Velocity, BungeeCord) and server disagree about forwarding. | Same forwarding mode and secret on both sides; players join through the proxy only. |
| chunk saved with newer version | The world was opened in a newer Minecraft before. There is no way back. | Restore the backup, or run that newer version. |
| No space left on device | The disk is full. The world is no longer saved. | Stop the server, free space (old logs and backups), start again. |
| moved too quickly! | Usually a slow connection or a teleport, seldom a cheater. | Nothing, unless it is always the same player. |

What players see: "Connection refused" = server off or port not forwarded; "Timed out" = firewall, provider or carrier NAT; "Incompatible client! Please use 1.21.11" = other version, or add ViaVersion; "Invalid session" = restart the launcher.

## Test list before opening

1. `S start` shows only `ok`, `S check` nothing that BREAKS.
2. A player without rights joins: the rank stands in chat and in the player list; `/sethome`, `/home`, `/spawn`, `/menu`, `/shop` work; buying lowers and selling raises the money.
3. The same player tries `/gamemode creative`, `/op`, `/give`, `/eco give`, `/lp`, `/stop`: all refused.
4. Somebody from outside the house joins. With Bedrock: one phone on mobile data.
5. Stop and start again: home, money, claim and figures are still there.
