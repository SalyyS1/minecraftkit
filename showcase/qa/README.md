# Season QA

One command takes a plugin jar and answers: can I put this on my server?

```sh
python3 qa.py MyPlugin.jar --accept-eula
```

It reads the jar, starts a fresh Paper 1.21.11 server that only this computer can reach, sends six bots through a scenario, measures every tick, reads the log, stops the server and writes `qa-report/report.html`. The page starts with the verdict and the reasons. Your own server is never touched.

## Install

1. Install Python 3.10 or newer, a **JDK** 21 (not only a runtime; the small measuring plugin is compiled on your machine) and Node 22 or newer. Set `JAVA_HOME` when several Java versions are installed.
2. Unzip the folder and run `npm install` inside `bot/`.
3. Read the [Minecraft EULA](https://aka.ms/MinecraftEULA). `--accept-eula` says that you accept it for the test server.
4. Try the two demo plugins. The first must pass, the second must fail:

```sh
python3 qa.py plugins/season-greeter --accept-eula --scenario scenario-greeter.json --out good
python3 qa.py plugins/broken-greeter --accept-eula --scenario scenario-greeter.json --out broken
```

The first run downloads Paper (about 50 MB) and unpacks it into `~/.cache/season-qa`. Later runs reuse it. Plan 2 GB of free memory.

## Options

| Option | Meaning |
|---|---|
| `--scenario FILE` | your own bot scenario; the default only joins, walks, chats and rejoins |
| `--with OTHER.jar` | a plugin that yours depends on; repeat for more |
| `--out FOLDER` | where the report goes |
| `--paper FILE` | another Paper jar instead of the pinned build |
| `--memory 2G` | heap of the test server |
| `--no-control` | skip the run without your plugin; faster, but a slow computer may look like a slow plugin |

Exit code: 0 pass, 1 fail, 2 the check itself could not run. That is all a build server needs.

## What it checks

| Area | Fails when |
|---|---|
| Jar | descriptor or main class missing, compiled for a newer Java, server classes packed into the jar, blocking call in an event handler, command or `onEnable` |
| Server | start-up fails, the plugin is not enabled, the stop is not clean |
| Bots | a step of the scenario fails or a bot is thrown out |
| Timing | a tick is already 120 ms old and the main thread is found in the same method of your plugin three times, 20 ms apart, and there are more long ticks than in the control run. Otherwise it is a "look" |
| Leaks | listeners or tasks of the plugin grow with every rejoin of the same players |
| Log | an error comes from the plugin |

"Look" marks something a person should judge, such as use of server internals. It does not fail the run.

## How it works

- **A control run.** The same bots first play without your plugin. New warnings and long ticks are compared with that run. The result is reused for 30 minutes at most, because it also measures how busy the computer is.
- **A probe plugin** (`probe/QaProbe.java`, 180 lines) notes the length of every tick and counts listeners per plugin. A second thread looks at the main thread whenever a tick takes too long and writes down where it is. So the report can name the method and the line.
- **The bots** come from the Season Parade showcase. Write your own scenario in the same JSON format. Add `qaprobe mark cycle0`, `cycle1`, `cycle2` as console steps after each `rejoin`, and the leak check covers it.

## Continuous integration

```yaml
- uses: actions/setup-java@v4
  with: { distribution: temurin, java-version: 21 }
- uses: actions/setup-node@v4
  with: { node-version: 22 }
- run: npm install --prefix season-qa/bot
- run: python3 season-qa/qa.py build/libs/MyPlugin.jar --accept-eula --out qa-report
- uses: actions/upload-artifact@v4
  if: always()
  with: { name: qa-report, path: qa-report }
```

This workflow is an example and was not run on GitHub.

## What was tested

- The clean demo plugin passes and the broken one fails on Paper 1.21.11 build 133.
- All three planted faults were named with method and line: the sleep, the listener leak (9, 15, 21, 27) and 24 exceptions.
- The SeasonBlades plugin from the RPG showcase passed.
- On a busy computer the clean plugin had a 629 ms tick and still passed: one chance sample is not enough to blame it.
- No server process was left over after the runs.

## Limits

- A pass means that these checks found nothing with this scenario. Features the bots do not use are not tested.
- Six bots are not a load test. Tick times of a small flat world say nothing about a full server.
- Only run jars you trust. The test server is a normal Java process with your user's rights, not a sandbox.
- Paper 1.21.11 only. Folia is not supported by the probe.
