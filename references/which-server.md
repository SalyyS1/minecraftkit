# Which server do they mean?

Read this before the first command of a wish for a server: "op prison", "sv giống donut", "sv tu tiên", "a server for my class", "không biết làm sv gì".
A kind of server is what players do there every evening. The look is something else: [Project workflow](project-workflow.md).

## First step: ask the kit

```text
python <skill-root>/scripts/mckit.py plan "sv tu tiên 30 người có đấu giá"
```

Nothing is written. No project is needed. The answer has one line per thing you have to know:

| Line | What it says | What you do with it |
|---|---|---|
| `kind` | the kind, and how sure the kit is | see the next table |
| `loop`, `first` | what players do, and their first ten minutes | build the first evening from it |
| `ready` | the kit makes this | use it |
| `partly` | there, with a gap that is named | say the gap |
| `missing` | the kit does not make this | say it **before** you build, not after |
| `extras`, `helpers` | free plugins for the gaps: `extras` are installed and set up by the kit, `helpers` nobody of us tried | offer, never install a helper silently |
| `ask` | one or two questions, each with the answer you take when nobody answers | at most one round of questions. Pass the answer on: "one island for all" is `--islands one` in `server_setup.py`, "only friends" is `--door friends` |
| `careful`, `instead` | a rule, a limit, another way | say it in one sentence |
| `say` | one honest sentence for the user, in his language | say it |

For a server with ready-made plugins (homes, islands, towns, a shop, phone players) go on with `server_setup.py plan`, then `make`: [A server from zero](server-from-zero.md). For the look (spawn map, menus, items) go on with `mckit.py new`; `deploy` puts it into that server. Most servers get both, the plugins first.

`mckit.py new "Name" --theme "their words"` reads the wish the same way and prints the short form. It stops before it writes anything when the kind or the look is not understood.

| `kind` says | It means | You |
|---|---|---|
| `sure` | the name of the kind stands there ("towny", "phá giường") | go on |
| `likely` | several signs point to it ("four teams protect their beds") | say in your sentence what you understood, go on |
| `a guess` | one weak word, or few signs | ask one question first |
| `unknown` | nothing was understood | ask for one example. When you know what they mean yourself: `--kind ID` |

All kinds: `python <skill-root>/scripts/server_kinds.py --list`. One kind: `server_kinds.py --show towny --language vi`.

## What you say

One sentence that names the kind and its loop. Then what is there, then what is not. Never "everything is included".

> Server prison: đào, bán, lên rank, chơi lại với cây cúp xịn hơn. Mình làm được ngay map, menu, shop, quà mỗi ngày. Mỏ tự hồi và lên rank thì chưa có sẵn, mình làm map trước nhé?

> Lifesteal: you win a heart when you beat somebody and lose one when you die. The land, the spawn and the fights are ready. Clans and seasons are not made yet.

When a missing thing is the heart of the kind (mines in a prison, realms in tu tiên), say it first. A beautiful spawn without the game is a picture.

## A famous name is a hint, never a theme

"Like Donut", "giống Hypixel", "kiểu 2b2t" says how it plays.

| Take | Leave |
|---|---|
| the rules, the rhythm, how the money moves | the name, also as a part of the new name |
| sizes and times that were measured ([Minigames](minigames.md)) | logo, texts, maps, pictures, sounds |
| the feeling ("everything is worth something") | names and figures of a film, a game or a novel |

Then add one thing of their own: another place, another prize, another rule. People do not leave a server they know for its copy.

## Two or three games in one wish

"skyblock, bedwars và sinh tồn" are three worlds with three sets of rules. Start with the one their friends will play this week. The next one comes when people play at the same time:

| Players at the same time | Right size |
|---|---|
| up to about 12 | one game. On a normal night half of all listed servers had no more than twelve |
| about 12 to 30 | one server, several worlds, gates on the spawn map |
| more than about 30 | a lobby and more servers behind one address, see [A server from zero](server-from-zero.md) |

Two half empty servers are worse than one. The ten largest networks hold more than a third of all players: do not measure a new server by them. (Lists of servers, read on 23 December 2026.)

## Friends: the door and the island

| Question | Decided by | Without an answer |
|---|---|---|
| Who comes in? | words such as "friends", "bạn bè", "đứa bạn", or `--door friends|all` | a server for friends has the whitelist **on**, every other one off. The plan says which |
| One island each, or one for all? (SkyBlock, OneBlock) | "mỗi người một đảo", "chung một khối", "each his own island", or `--islands own|one` | each his own; the plan asks |

- **Whitelist on:** nobody comes in before his name is on the list, the owner neither. In the server window `whitelist add NAME`, for a friend on a phone `fwhitelist add XBOX_NAME`. `whitelist off` opens the door for everybody. With `--owner NAME` the owner is on the list after `S start`.
- **Own islands:** `/ob` or `/island` makes one, up to 4 people live on it.
- **One for all:** the first one types the command, the others are invited. The island holds as many as there are friends, and nobody can make a second one by mistake; who tries is told whom to ask.
- **Invite:** on the island `/ob team invite NAME` (`/island team invite NAME`); the friend has to be online, clicks Accept, then Confirm, and gives up an island he had. It stands in `/help`, `/menu` and the guide of the owner. Later more room: `max-team-size` in `plugins/BentoBox/addons/AOneBlock/config.yml`, then restart.

## They have no idea yet

Ask two things: who plays, and what do they like, building, fighting, collecting or stories? Then offer two or three of these, not the whole table.

| Who | Idea | Kind | Words for `--theme` | On the first evening |
|---|---|---|---|---|
| 2 to 8 friends | a village at a river; everybody builds one house, the spawn is the market | `friends` | "làng quê việt nam, chợ quê" | complete |
| 2 to 8 friends | an island each, visits in between | `skyblock` | "hoa anh đào" | complete, with 30 island tasks; minions are missing |
| 8 friends, one evening | four teams, four beds, a map in the colour of the season | `bedwars` | "noel" | rounds run; you draw the arena after the measured sizes |
| 5 friends | one runs, the others hunt, until the dragon falls | `manhunt` | "forest" | land is ready; the compass is missing |
| children | a garden that nobody can break, with names on a list | `family` | "fairytale" | complete |
| a class | a school fair: each group builds one stall | `classroom` | "lễ hội trung thu" | complete |
| 20 to 50 strangers | a night market town: earn, sell, build, show | `survival` | "chợ đêm sài gòn" | complete; the market between players is missing |
| 20 to 50 strangers | farm by day, raid by night, everything has a price | `donut` | "street market" | shop is ready; auctions are missing |
| people who like quiet | rice terraces, a mill, orders from the village | `farming` | "ruộng bậc thang" | complete; own crops are missing |
| builders | plots, a theme for every week, a walk through the winners | `creative` | "plaza" | complete; voting is missing |
| a channel | twelve players, a story with three turning points | `story` | "vương quốc trong sương" | complete; cards for the characters are missing |
| 1 to 4 players | forty minutes to get out of a hospital | `adventure` | "bệnh viện bỏ hoang" | map, sounds and talks; you build the riddles |

"Complete" means that the loop works on the first evening. It does not mean that nothing can be added.

## When the kit does not make it

1. Say it, with the sentence behind `say`.
2. Look at `extras`: `server_setup.py` installs and configures them.
3. Make the smallest version that can be played this week: one mine instead of twenty-six, one realm instead of nine, one arena.
4. What needs own rules is a data pack ([Resource and data packs](resource-and-data-packs.md)) or a small plugin ([Plugin build](plugin-build-and-shipping.md)). Rounds, arenas, courses: [Minigames](minigames.md). Classes, bosses, dungeons: [RPG design](rpg-feature-design.md).
5. Kinds with the mark `not yet` in the list (mods, Pokemon, Bedrock only, the Earth as a map, anarchy, casino) get no project: `new` stops and names the other way.

## Money and rules

Minecraft's rules hold for every kind ([usage guidelines](https://www.minecraft.net/en-us/usage-guidelines), read on 23 December 2026):

| Allowed | Not allowed |
|---|---|
| selling looks: hats, particles, colours, a rank that shows only itself | selling strength, or money of the game that buys strength |
| a pass to come in, with the same price for everybody | capes |
| rewards for the whole server when somebody donates | a present only for the donor that others cannot buy |
| prices that everybody sees before he joins | gambling with anything that was bought |

Players need a bought copy of Minecraft. Offline mode is explained in [A server from zero](server-from-zero.md), with its risks.

## Teach the kit a new word

`data/server-kinds.json` is the only place. One kind has:

| Field | Meaning |
|---|---|
| `words` | names of the kind. One is enough to be sure. Write Vietnamese with accents: people without accents are understood too |
| `weak` | words that mean something else as well ("farm", "race"). They count only beside a word for a server |
| `signs` | what happens there, without the name ("protect their beds"). Two or more point to the kind, as a guess |
| `like` | famous names |
| `keep` | words that also say how it looks ("tu tiên", "zombie") |
| `ready`, `missing` | ids of `features`. `have` is `yes`, `partly` or `no`; with `by` a feature counts as soon as that plugin is in `data/server-setup.json` |
| `base`, `add`, `without` | what `server_setup.py` starts from |

`word$` needs its accents unless it ends the sentence ("sv tù": "sv tu" yes, "sv tu do" no). `word=` always needs them ("kiếm tiên": "kiem tien" is to earn money). `word!` counts only when the wish says nothing else.
Then run `python -B -m unittest tests.test_server_kinds`. It reads the fixed sentences again, so a new word cannot take an old one away.

## Mistakes that really happened

- "donut smp" became a village of sweets, "sv prison" a castle with a market, and both ended with "every word was used". A name of a kind is no word for a look.
- "server mà giết ai ..." was read as a ghost server: without accents `ma` is mostly `mà`.
- "dua sv len host" became a race: `dua` was `đưa`.
- "my project" was corrected to "my protect", "ships" to "shops". Real words are never typing mistakes: that is what `real_words` in the table is for.
- "a hub with short games for when friends come over" became a server for friends. Who plays is not what is played, so such kinds step back.
