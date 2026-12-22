# Testing A Plugin From Jar To Verdict

How to decide with evidence whether a plugin is fit for a server. The facts were checked on Paper 1.21.11 (build 133), Java 21. The complete example is `showcase/qa/` in the kit's repository: one command, one HTML report.

## 1. What finds what

| Fault | Jar check | Start-up | Bots | Tick times | Counting listeners | Log |
|---|---|---|---|---|---|---|
| Wrong main class, too new Java, Paper packed into the jar | yes | yes | | | | yes |
| Blocking call in an event handler | often | | sometimes | yes | | |
| Blocking call hidden behind two methods | no | | sometimes | yes | | |
| Listener or task registered per player and never removed | hint | | no | much later | yes | no |
| Exception in an event | no | | only if a check looks for the result | | | yes |
| Feature does nothing, without an error | no | no | yes | | | no |
| Slow under load | no | no | no | only with a load test | | |

Each column misses something, so a verdict needs all of them. In the example, `pluginscope`, `foliascan` and a compiler were silent about a plugin that freezes the server for 0.4 s at every join.

Kit tools that only plan or simulate (`mc_run_qa_pipeline` with `simulate`) describe a test. They are not a test. Never turn their output into "passed".

## 2. The run

1. **Read the jar** without executing it: descriptor, main class, class version, bundled server classes, risky calls in handlers.
2. **Control run**: a fresh server with the probe only, and a general bot scenario.
3. **Plugin run**: the same with the plugin and its own scenario.
4. **Measure** between the marks `ready` and `end`. Leave out the start-up.
5. **Stop** with `stop`, and check the exit code.
6. **Judge** each check on its own. One failure fails the plugin. Uncertain things are "look", not "fail".
7. **Report**: verdict, reasons and fixes first, details below.

```sh
python3 showcase/qa/qa.py build/libs/MyPlugin.jar --accept-eula --scenario my-scenario.json --with Vault.jar
```

Exit codes: 0 pass, 1 fail, 2 the check could not run. Keep 1 and 2 apart, or a missing Java looks like a bad plugin.

## 3. A disposable server

`server.properties` for a test: `server-ip=127.0.0.1`, a free port, `online-mode=false`, a random RCON password, `level-type=minecraft\:flat`, `generate-structures=false`, `difficulty=peaceful`, `view-distance=4`, `pause-when-empty-seconds=-1`. In `bukkit.yml`: `connection-throttle: -1`.

- `java -Dpaperclip.patchonly=true -DbundlerRepoDir=CACHE -jar paper.jar` prepares Paper once. Later servers start with the same `-DbundlerRepoDir` and an empty folder.
- That cache also holds `libraries/io/papermc/paper/paper-api/`. `javac` with all jars below `libraries` as class path compiles a small plugin without Gradle.
- Start Java in its own process group and kill the group in `finally`. Otherwise a failed test leaves a server that eats the memory of the next one.
- The server is up when the log has `Done (`. Give it a few seconds before you measure.

On the test machine (10 cores, shared, Paper prepared before) the server needed 13 to 15 s to start, and a complete check took about 45 s plus 40 s for the control run. Preparing Paper the first time took 11 s with the jar on disk.

## 4. The probe

`ServerTickStartEvent` and `ServerTickEndEvent` (package `com.destroystokyo.paper.event.server`) give every tick. Average MSPT hides exactly what you look for: a 400 ms freeze every few seconds hardly moves it.

Measure two values per tick: the work, and the **gap from one tick start to the next**. Paper also runs tasks between two ticks; a stall there is missing from the tick duration but visible in the gap.

To find the culprit, let a daemon thread check every 20 ms how long the current tick has been running. After 120 ms it takes `mainThread.getStackTrace()`. The first frame from the top that belongs to a class in the plugin's jar is the answer, with method and line. Several samples of the same line are stronger evidence than one.

Listeners per plugin:

```java
for (HandlerList list : HandlerList.getHandlerLists())
    for (RegisteredListener r : list.getRegisteredListeners())
        counts.merge(r.getPlugin().getName(), 1, Integer::sum);
```

Tasks: `Bukkit.getScheduler().getPendingTasks()`, grouped by `getOwner()`.

A leak is growth **with the same players online**. Let the same bots leave and return three times and compare after each round. One larger number can be a cache; growth in every round is a leak.

## 5. A scenario for a plugin

The default scenario proves that the plugin loads and survives joins. Add what the plugin promises:

```json
{ "cast": { "count": 6, "prefix": "QaBot" },
  "steps": [
    { "name": "Greeting", "do": "expect", "what": "chat", "pattern": "Welcome, {name}" },
    { "name": "Command", "do": "command", "run": "season" },
    { "name": "Answer", "do": "expect", "what": "chat", "pattern": "It is \\w+ here" },
    { "do": "console", "run": "qaprobe mark cycle0" }, { "do": "rejoin" },
    { "do": "console", "run": "qaprobe mark cycle1" }, { "do": "rejoin" },
    { "do": "console", "run": "qaprobe mark cycle2" } ] }
```

The format is in `autonomous-bot-qa.md`. Test refusals too: no permission, not enough money, full inventory, wrong number.

## 6. Reading the log

- Group by cause and first plugin frame. 24 equal exceptions are one problem.
- Read the last `Caused by:`; the first line is often only `Could not pass event`.
- Drop what every offline test server prints, and everything the control run printed too.
- `Can't keep up!` is a symptom. Use the tick data.
- A plugin that catches its exceptions leaves no trace. Only a check of the result finds that.

## 7. Thresholds and reasons

| Check | Limit | Reason |
|---|---|---|
| Main thread inside the plugin | 3 samples in one method, 20 ms apart, in ticks older than 120 ms, and more long ticks than the control run | More than two ticks; players feel it. One or two samples: "look" |
| Long tick without a culprit | twice the worst control tick plus 100 ms: "look" | Could be the machine |
| Listeners, tasks | growth in every round | See above |
| Clean stop | 60 s and exit code 0 | A server that must be killed loses data |
| Plugin error in the log | any | An error on a clean world is never normal |

Do not compare absolute MSPT between machines. Compare with the control run of the same hour.

## 8. Pitfalls that really happened

- **The first join is always slow.** The control run without any plugin had one tick of 536 ms when the first bot arrived: classes load and chunks are sent. Without a control run every plugin looks guilty.
- **A 400 ms sleep made a 1231 ms tick.** That fits three joins handled in one tick: bots that connect while the server is frozen queue up. The longest tick is not the length of one call.
- **One sample blamed a good plugin.** On a busy machine a tick was late for another reason, and the single sample happened to land in a plugin method that starts a thread. The broken plugin gave 391 samples. Ask for at least three.
- **Average tick time hid it.** The broken plugin had 16.7 ms on average, well below 50. Only the longest tick (1231 ms) and the TPS over 5 s (13.2) showed the problem.
- **The exception stopped the greeting, not the join.** Bukkit catches exceptions in event handlers. Bots stay online, so "everyone is online" passes. Only the check for the greeting fails.
- **RCON closes the connection** when two packets arrive together. Wait for each reply.
- **The listener count does not start at 1.** Registered handlers count, not classes: three handlers plus one per join. Compare rounds, not absolute numbers.
- **`javac` picks up annotation processors** from Paper's libraries and prints warnings. Use `-proc:none`.

## 9. Test recipe for the checker itself

1. Run a plugin known to be good: it must pass.
2. Run a plugin with known faults: it must fail, and name each fault. `showcase/qa/plugins/broken-greeter` has three.
3. Run a jar that is no plugin, and a scenario with a typing mistake: exit code 2 and one clear sentence.
4. Look for left-over Java processes afterwards.
5. Unit tests without a server: `python3 -m unittest tests.test_season_qa`.

## 10. Other servers and versions

- **Folia** has no single main thread, so the stall check does not apply. Run foliascan first and test on a real Folia server.
- **26.x**: Paper 26.3 and 26.4.1 need Java 25. The bots know 26.1 at most. Without ViaVersion on the test server the bot part cannot run there. Nothing in this file was run on 26.x.
