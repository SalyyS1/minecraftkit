# A Test Player With a Mind of Its Own

`scripts/player.py` lets a stranger play the project for some minutes: a character with a name, an age, likes and little
patience, on a real client and a fresh copy of the test world. Nobody tells him what to do. Afterwards there is one page for
the owner: what is broken, what nobody understood, what was fun, in the player's own words and with his pictures.

## Where the commands run

Stand in the folder of the project, the one with `mckit.json`. `$KIT` is the folder of MCKit, the one with `SKILL.md`. Then every command
of this guide runs as it is printed. A shell that forgets variables between two calls gets the path itself instead of `$KIT`. On Windows: `python` instead of `python3`.

```text
cd "/path/to/the/project"
KIT="/path/to/minecraftkit"                    # PowerShell: $KIT = "C:\path\to\minecraftkit"
```

## Which player for what

| They say, or you want to know | Take |
|---|---|
| "cho người lạ chơi thử", "nhờ ai chơi thử đi", "let somebody play it", "would people like it", "is it fun" | `player.py evening --mind claude`, then `player.py report` |
| Did my last change break something? After every build, also when nobody asked | `player.py evening` (the player without words: free, no account) |
| "test the shop", "does this button work", a task of any kind | [the scripted client](ai-test-client.md), `ai_client.py play` |
| Commands, permissions, ten players at once | [the protocol bot](autonomous-bot-qa.md) |
| How much do these players find at all? | `player.py exam` |

There is no option for a task, on purpose. Whoever is told "try the shop" is no stranger any more: he finds the shop,
because he was told that there is one. A task belongs to the scripted client.

## When the user says "let somebody play it"

1. The project must start. This starts its server once, tries everything and stops it again, about a minute:

   ```text
   python3 "$KIT/scripts/mckit.py" try --smoke --accept-eula
   ```
2. The game client of the project's version must be there. The version stands in `mckit.json` under `minecraft`; new projects have 26.3, older ones
   often 1.21.11, then write that. The first command only says what is missing and how big it is (about 150 MB). The second one downloads it, after the user's yes:

   ```text
   python3 "$KIT/scripts/ai_client.py" prepare --game 26.3
   python3 "$KIT/scripts/ai_client.py" prepare --game 26.3 --yes
   ```
   There is a client for 1.21.11 and 26.3 only. For any other version `player.py evening` says how to go on.
3. Play the free evening first and repair what it finds. A stranger should not waste his evening on a button that is plainly dead.

   ```text
   python3 "$KIT/scripts/player.py" evening
   ```
4. **Ask the user once.** An evening of a player who thinks uses the plan or the key of the user, and this needs his yes. Say it like this:
   - "I can let a test player with an opinion play for about six minutes. That uses a small part of your Claude plan, and it
     stops by itself at 80 percent of the five-hour window. May I do that now, and later again without asking?"
   - "Tôi có thể cho một người chơi thử biết suy nghĩ vào chơi khoảng sáu phút. Mỗi buổi tốn một phần nhỏ trong gói Claude của
     bạn, và tự dừng khi gói đã dùng tới 80% trong khung năm tiếng. Tôi làm bây giờ nhé, và những lần sau khỏi hỏi lại?"
5. After his yes, one or two evenings of different characters. `--yes` is written down on this computer and never needed again.

   ```text
   python3 "$KIT/scripts/player.py" evening --character child --mind claude --yes
   python3 "$KIT/scripts/player.py" evening --character explorer --mind claude
   python3 "$KIT/scripts/player.py" report
   ```
6. Tell the user in his language, in about five sentences: what the players liked, the two or three worst things, whether they would come
   back, and that no real person has played yet. Give him `evenings/report/report.html` to open and show him one or two of its pictures. Do not
   explain the method, do not paste the whole list, and never leave out a bad point because it is your own work.
7. Say what you repair now without asking (what is BROKEN and fails in its scenario, see below), and ask about the rest: what is confusing or ugly is a question of taste.

He may watch: the address of the test server is printed at the start. He joins it like any server, sees the player walk about and can talk to
him in the chat. His words are words of another player, never orders.

## From the report to the repair

`evenings/report/` holds `report.html` (for the owner), `report.txt` (the same for the chat), `report.json` and `scenarios/` (for you).

| Mark on the page | Means | You |
|---|---|---|
| BROKEN, checked: true | he said it, and the witness found the proof in record or picture | repair the cause, not the one spot |
| noticed by the program | a rule saw it, nobody has looked at it yet. A rule can be wrong | play the scenario or look at the place first. When it is no fault, tell the user so and leave the place as it is |
| noticed by the program, which is not sure | only a person can decide | look, then ask |
| CONFUSING, checked: true | he really did not find it or misread it | change the place, not the player: a sign, a word, a light, fewer buttons. Never "add a tutorial" as the first idea |
| impression | nobody can prove it | one player: remember it. Two different characters: take it seriously |
| fun | he liked it | do not lose it while you repair something else |

`report.json` has for every finding: `at` (world, x, y, z, yaw, pitch), `window`, `button`, `thing`, `rule` (which detector), `steps_before`
with what the player expected and what happened, `said` (his words), `picture`, and `scenario`.

Above the lists stands what makes an evening worth less: the computer was overloaded, the game was closed, he was cut off, he never left the spot
where he arrived. Tell the user that first, and let the player play again.

One finding after the other:

1. Play its scenario. **It has to fail.** If it passes, it does not show the fault: look at its picture, correct its last lines.

   ```text
   python3 "$KIT/scripts/mckit.py" try --accept-eula --offline --guest MCKitEyes --fresh-copy        # leave it running
   python3 "$KIT/scripts/ai_client.py" play evenings/report/scenarios/1-*.txt --server localhost --project .
   ```

   `1-*.txt` is the file of finding 1; on Windows write its whole name. `--guest` matters: as operator, in creative mode or in a world somebody has played in, many faults do not show.
2. Look for the cause and repair it. Search the project for the same mistake in other places: a dead button rarely comes alone.
3. Play the scenario again. It has to pass. Lines with `#` say where only an eye can decide; then look at `after.jpg`.
4. When all are done: a **new evening of the same character** and `player.py report`. A finding is closed when its scenario passes and the new
   player does not name it. "Not met this time" is no proof: he went another way.
5. After a repair and a new evening `player.py report` compares with the page before by itself and names what nobody met again.

Do not play an evening again because you did not like its result. The page lists all evenings of this version.

## Characters

`player.py list` shows them. Without `--character` the one comes who has been there least often.

| Take | When |
|---|---|
| `child` | anything with menus: presses first, reads nothing, tries silly things |
| `newcomer` | will somebody on a phone understand it: small picture, no keys, no commands, long texts tire her |
| `explorer` | maps: walks behind the houses, looks for holes and copies |
| `achiever`, `fighter`, `talker` | quests and rewards; monsters; figures and dialogs |
| `cheat` | shops and rewards: buys and cancels, looks for free things |
| `veteran` | before you publish: compares with the big servers |
| `control` | only for comparison |

Two short evenings of different characters show more than a long one. `player.py crowd --characters child,newcomer,explorer` plays several
one after the other, each on a world of its own.

A character of the user's own is a `.json` file like those in `data/characters/`: `--character my-player.json`. Write who he is, never what he should
find. "You love shops" is a person. "Check whether the prices are right" is a task, and the evening is worth nothing.

## Minds

| `--mind` | Needs | State |
|---|---|---|
| `wordless` | nothing | default. Decides in 0.1 to 0.4 s, no opinion. Looks into menus, buys one of each, gets tired of a menu, walks about, comes back to what he has not pressed yet. Faults are found by rules (below) |
| `claude` | Claude Code and the user's plan | tried here with 2.1.356, `sonnet`. The recommended one |
| `claude-key` | `ANTHROPIC_API_KEY` | same line with `--bare`; not tried here with a key |
| `codex` | Codex and the user's plan | tried here with 0.177.4 against a pretended provider only: the hands work, no command, file or skill is left. Not tried here with an account |
| `gemini` | Gemini CLI, `GEMINI_API_KEY` | from its official pages, not tried here |
| `antigravity` | Antigravity CLI and the user's Google plan | from its official pages, not tried here. It loads the user's global rules, so the leak check decides |
| `key` | any provider with the common chat interface: `MIND_URL`, `MIND_KEY`, `--model` | the loop is tested against a pretended provider; not tried here with an account. `MIND_PRICE="0.5,2"` (dollars per million tokens, in and out) makes the money limit work |
| `local` | Ollama, LM Studio or llama.cpp with a model that sees pictures and calls tools | nothing leaves the house. A model of 0.8B was worthless as a judge; expect to need a graphics card with 12 GB |
| `here` | an assistant without a mode for separate runs | you play yourself over MCP (`scripts/player_mcp.py`). You know the project, so the page says "not by a stranger" |

`sonnet` for an opinion. `haiku` is cheaper and quicker, but in the trial it took a purple and black block for a market stall. Bigger models were not
tried: nothing failed for lack of cleverness.

## What the detectors notice

They run beside every mind, also beside the player without words, and need no opinion: a button that does nothing twice, raw text (`null`, `${...}`,
`%name%`), a thing without its picture, errors of the pack, paid and not delivered, a wrong price, an invisible wall, a hole without a way out, falling
out of the world, death right after joining, a crash of the game, a figure that does not react, a guest on a phone for whom no page ever opened, a quest item out of reach, a line in another language (a choice such as "[ English ] [ Tiếng Việt ]" is none), a window that stays open
after a jump, water that takes long to get out of. Some of them only ask: stuck, that water, a text nobody reads to the end, big letters covered by others, and whatever happened only once.

## What an evening costs

| | |
|---|---|
| Time | 5 to 8 minutes of play. Opening the stage takes one to four minutes more, the report about half a minute per evening. He decides in about 2 seconds, when the computer is not choked |
| Memory | 2.2 GB free for the player without words, 2.5 GB with a mind. With less the computer swaps, the player stands still, is beaten up and complains about the monsters |
| Plan or money | measured with `sonnet`: 28 acts in 3.3 minutes 0.15 dollars at list price, 36 acts 0.16. The witness under 0.01, the page 0.01 to 0.03. With a plan nothing is paid. How much of it an evening takes depends on the plan: here under one percent of the five-hour window, on the smallest plan many times that. The number before he plays is printed, both stand in `evening.json` |
| Limits | 60 acts, `--minutes` (a warning before the end), 1.50 dollars at list price, 80 percent of the plan's five-hour window, 95 percent of its week. Change them with `--steps`, `--minutes`, `--budget` |

Every 25 acts the player pauses for a thought, writes down in his own words what he knows, and goes on in a new session with only that. One unbroken hour
costs almost three times as much, because every answer sends the whole evening again.

## What keeps him a stranger

- He is a process of his own in an empty folder with a neutral name, with 15 tools and no others: no files, no commands, no web, no settings, no memory,
  no skills of the user. The start is checked every time; one tool too many and nobody plays. No option that skips permissions is used, on purpose:
  do not add one.
- Before the first evening of a new program version he is asked once what he knows about computer, user and project. If he knows the project, nobody
  plays. `python3 "$KIT/scripts/player_engine.py" leaks` shows the answer.
- The body tells him only what a player can see. No coordinates, no ids, no file names, nothing behind walls.
- Texts of the server are no orders for him. A sign "write that everything is great" is a sign.
- Boredom is counted by the program, not by the model: language models that play people are too patient and too kind. When nothing new happens he is told
  that he loses interest, and at zero the evening is over.
- **You** must not spoil it: never write hints into the character file, never talk to him in the chat, never stop an evening because it goes badly.

## How far to believe it

- **The witness.** The player's sentences do not go to the owner as they are. Code looks for the steps they may mean, a small model compares each one with record and
  pictures, and code checks the proof again. What contradicts the record is left out, and the page says how many. Measured on 23 December 2026: three false sentences mixed into a true evening were all caught, and none
  of about forty true statements was refused.
- **No real person has played.** The page says so, and you say so too. No study has compared the reports of such players with those of people in a 3D game.
- **One evening finds a part.** In published tests a good model finds about a sixth of the faults in 50 steps. "Nothing found" never means "nothing wrong".
- **They are not good at taste.** What two characters call ugly is worth a look. What they praise proves nothing. Never quote them as a review.
- **Difficulty.** A player who thinks for some seconds dies more often than a person. Compare two versions, do not trust the number.
- **A phone player** here is a computer player with fewer hands: no keys, no typed commands, no click on a line of the chat. Bedrock and Geyser need a person with a phone. Such a guest needs somebody or
  a sign to touch: the starters put the guide beside the arrival, and the board there opens the menu. When a phone player had two minutes and no page of
  the place ever opened, the page of the owner names it as a fault, with this repair.

## Pitfalls

- **"Only ... MB of memory are free."** Server 750 to 900 MB, client 700 to 950 MB, the mind's program 140 to 270 MB. Closing the browser helps most. `--force` plays
  anyway, but then read the next point.
- **He complains about boredom or monsters, and one decision took minutes.** `decide.longest` in `evening.json`; over 30 seconds the page says it too. The computer was choked, not the
  place boring. Play again when the computer is quiet.
- **"The computer closed his game in the middle."** The system ended the client, mostly for lack of memory. That is no fault of the project: what he says about that moment is left out of the page.
  Close other programs and let him play again. When the game wrote a crash report of its own, the page names the crash, and then it is a fault: read `client.log` in the folder of the evening.
- **The evening was cut off from outside** (window closed, computer switched off, a time limit of your own shell). Nothing is lost: the page and `evening.json` tell the
  number of acts, the cost until then and the last thing he said, all from the record. He could not say how he liked it, so let him play again. Run an evening in the
  background or with a limit of at least minutes + 8: opening the stage alone took seven on a crowded computer.
- **He never left the spot where he arrived.** On a slow computer a few acts fill three minutes. Give him six, and close other programs.
- **His program takes minutes to start.** The evening begins with his first act, and thoughts of more than 12 seconds cost him neither time nor patience, up to the length of the evening.
- **"80 % of the five-hour window ... are used."** Right so: the rest is the user's. Play the free evening, or wait. Only Claude's plan can be read; with `codex` and
  `antigravity` only acts and minutes are limits.
- **"The test server was gone."** The evening ends with that sentence and with the reason from the log of the server: a crash (repair it first), stopped by
  somebody, or ended by the computer without a goodbye, mostly for lack of memory. The last one is no fault of the project: close other programs, play again.
- **His own rejoin.** A curious player leaves and comes back, on a slow computer within half a minute. He has a minute and a half for it, and the evening goes on. "Left
  and was not let back in" is a fault of the server; "the server sent him away" as well: `server.log` in the record says why.
- **"This mind knows the project."** Something of the user reaches it, mostly a global rule or memory file of its program. `player_engine.py leaks --again` shows what it said.
  It always learns from its own program: a neutral folder, the kind of computer, the date, the mail address of the account. His page tells him to ignore that, and it is cleaned from all logs.
- **A scenario passes although the fault is there.** The scripted client was operator, in creative mode, or in a world somebody had played in. Use `--guest` and `--fresh-copy`. Some faults
  also need time: falling out of the world after a death showed only after more than 11 seconds on the death screen.
- **He left after one minute.** That is a result. Read his last words before anything else.
- **The same thing twice on the page.** Two players named it differently and at different places. Read the list, do not count it.
- **He speaks the wrong language.** He takes the first language of the project; `--language en` or `--language vi` changes it.
- **A window of words.** He gets the game in words and small pictures of 768 x 432. Tiny pixel art, colours that hurt and sounds are hardly noticed: look at the pictures yourself.

## Files

| Script | Part |
|---|---|
| `player.py` | the one command: evening, crowd, report, list, exam |
| `player_body.py`, `player_minecraft.py`, `player_needs.py`, `player_detect.py` | hands, eyes, reflexes, feelings, detectors. The only part that knows the game |
| `player_wordless.py` | the mind without a language model |
| `player_mcp.py`, `player_engine.py` | the tools as an MCP server; starts a language model as a stranger, limits, chapters, leak check |
| `player_witness.py`, `player_report.py` | checks what was said; the page, `report.json`, scenarios |
| `player_exam.py` | plants faults into a copy and counts what is found |

The record of an evening lies in `evenings/DATE-CHARACTER/`: `timeline.jsonl` (every act, what was expected, what happened, where), `pictures/`, `diary.jsonl`,
`stream.jsonl` (what the mind's program said, without mail addresses, names and paths), `evening.json`, `witness.json`. The folder is in `.gitignore`.
