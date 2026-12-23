# MCKit Eyes

Fabric mod for Minecraft: a control port on 127.0.0.1 through which an AI assistant looks at and uses the game.
How to use it: [references/ai-test-client.md](../references/ai-test-client.md). The launcher is `scripts/ai_client.py`.

## Build

Java 21 and 25 installed; Gradle itself runs on 25.

```text
./gradlew -Pgame=1.21.11 :mc-1.21.11:remapJar     out/mc-1.21.11/libs/mckit-eyes-1.1.0.jar
./gradlew -Pgame=26.3 :mc-26.3:jar                out/mc-26.3/libs/mckit-eyes-1.1.0-26.3.jar
```

`-Pgame` fetches only that version of the game. For the kit, copy the jars to `site/downloads/` and write their SHA-256 into
`GAMES` of `scripts/ai_client.py`. To try a build without that, set `MCKIT_EYES_JAR` to the jar, or to a folder with the jars of all versions.

## Where things are

| Place | Holds |
|---|---|
| `src/main/java` | everything that is the same in all versions: nearly the whole mod, and three of the mixins |
| `mc-1.21.11/` | `Port`, the mixins and the access widener of this version |
| `mc-26/` | `Port` and the mixins all year versions share |
| `mc-26.3/` | `Release` with the few calls that differ between year versions, one mixin, the access widener |
| `targets.py` | checks the mixins and the access widener against a game jar in seconds, without starting the game |

| File | Task |
|---|---|
| `Eyes` | start, the game thread, frame and tick counters, resting between commands |
| `ControlServer` | the port: one JSON object per line, token, answers and events |
| `Commands` | the list of commands, joining, waiting, packs, measuring |
| `Look` | reads player, HUD, screens, items, entities |
| `Sight` | lines of sight, the eight directions, the real size of displays |
| `Around` | what stands around the player, free ways, holes; what stood at a point of a picture |
| `Ground`, `Walk` | where somebody can stand and step; walking, and why it stopped |
| `Events` | what happens to the player, found by comparing game ticks; the stream of `watch` |
| `Blow` | a hit and its new health are two messages: how long the first waits for the second |
| `Words`, `Texts` | every drawn text with its place; the single words of drawn menus and what belongs to one click |
| `Hands` | mouse, keyboard, looking |
| `Lens` | pictures, films, free camera, contact sheets |
| `Journal` | messages of the server, warnings of the client with the file that caused them |

## A new version of Minecraft

1. Get Mojang's `client.jar` of that version. From 26.1 on the names in it are readable.
2. `python3 targets.py 26.3 client.jar` with the newest version that exists here: it names every mixin and every opened member that does not fit.
3. Copy the folder of the newest version, change the number in `build.gradle.kts` and `gradle.properties`, add it to
   `settings.gradle.kts`, build. What the compiler rejects goes into `Release` when only this version differs, else into `mc-26/`.
   Common classes ask `Port`; they never ask for the version.
4. Run `targets.py` for the new folder, then one real session: join, `around`, a menu, `shot`, `watch`, a pack with fonts.
5. One entry in `GAMES` of `scripts/ai_client.py`, the jar in `site/downloads/`.

### Next: 26.4.1

The mod was compiled for it and all mixins applied to the real classes, but it never joined a server, so there is no folder for it
here and the launcher says that 26.4.1 has no client. A copy of `mc-26.3/` needs these changes:

| Place | In 26.4.1 |
|---|---|
| `Release.press` | `new KeyEvent(place, letter, held, false)` |
| `Release.pieces` | `text.visitUnbounded(...)` in place of `visit` |
| `Release.known` | `sound.resolveAndSelectSound(all); return sound.getSoundEvent();` |
| `Release.commands` | `server.commandSuggestions().dispatcher.getRoot()` |
| `GuiMixin` | `extractRenderStateWithTooltipAndSubtitles` takes only the `GuiGraphicsExtractor` |
| access widener | also the fields `AbstractWidget.visible` and `CommandBox.dispatcher` |

Then steps 4 and 5 above.

### Learned on the way

Nothing in `Events` may throw, or the client loses its connection (an exception inside a packet does that), so
every entry goes through `safely`. A sound has no volume before its file is chosen. Without a screen, 26.3 and later need
`SDL_VIDEO_FORCE_EGL=1`, because their window comes from SDL and not from GLFW any more. 26.3 also takes 160 MB of graphics memory
for each of three kinds of blocks at once, which is ordinary memory without a graphics card; `ChunkMemoryMixin` makes the pieces
smaller (after joining 2112 MB before, 1173 MB with it).

## Protocol

Read `mckit-eyes.json` in the game folder (`port`, `token`), connect, and send lines such as
`{"id": 1, "token": "...", "cmd": "click", "args": {"text": "Shop"}}`. The answer has `ok` and `result` or `error`;
a refused walk also has `why`. `film` and `watch` send lines with `event` first. A connection does one command after the other;
`watch` takes one for itself. The launcher sets another place for the file with `-Dmckit.eyes.card=FILE`.
