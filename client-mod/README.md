# MCKit Eyes

Fabric mod for Minecraft 1.21.11: a control port on 127.0.0.1 through which an AI assistant looks at and uses the game.
How to use it: [references/ai-test-client.md](../references/ai-test-client.md). The launcher is `scripts/ai_client.py`.

Build with Java 21 and 25 installed (Gradle runs on 25, the code is for 21):

```text
./gradlew remapJar        result: out/libs/mckit-eyes-1.0.0.jar
```

For the kit, copy the jar to `site/downloads/` and write its SHA-256 into `MOD_SHA256` of `scripts/ai_client.py`.
To test a build without that, set `MCKIT_EYES_JAR` to the jar.

| File | Task |
|---|---|
| `Eyes` | start, the game thread, frame and tick counters, resting between commands |
| `ControlServer` | the port: one JSON object per line, token, answers and events |
| `Commands` | the list of commands, joining, waiting, packs, measuring |
| `Look` | reads player, HUD, screens, items, entities |
| `Hands`, `Walk` | mouse, keyboard, looking, walking |
| `Lens` | pictures, films, free camera, contact sheets |
| `Texts` | every drawn text with its place, comparing words |
| `Journal` | messages of the server, warnings of the client with the file that caused them |

Protocol: read `mckit-eyes.json` in the game folder (`port`, `token`), connect, and send lines such as
`{"id": 1, "token": "...", "cmd": "click", "args": {"text": "Shop"}}`. The answer has `ok` and `result` or `error`;
long commands may send lines with `event` first.
