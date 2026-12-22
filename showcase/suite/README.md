# Season Pipeline

Ten small tools exist for Minecraft server work. This folder shows seven of them doing one job together, offline and repeatable: take the raw files of the Four Seasons project, produce one resource pack, and check pack, plugin, settings and log.

## Run it

1. Install Java 21 or newer and Python 3.10 or newer.
2. `python3 pipeline.py --fetch` downloads the seven tools from their GitHub releases (50 MB) and compares each with the SHA-256 in `tools.json`. You need the network only for this.
3. Later runs: `python3 pipeline.py`.
4. Open `out/report.html`. The finished pack is `out/four-seasons-pack.zip`.

Add `--api path/to/paper-api.jar` for one more step that compares the plugin with the real Paper API. A server that has started once has that jar under `libraries/io/papermc/paper/paper-api/`.

## What each step does

| Step | Tool | Input | Result |
|---|---|---|---|
| 1 | glyphsmith | four 9x9 pictures and `glyphs.yml` | a font with chat icons, and `icon-strings.txt` with text to paste |
| 2 | packmigrate | an old pack with `custom_model_data` overrides | item definitions that 1.21.4 and newer read |
| 3, 4 | shadersmith | a name | a post effect, checked against the 1.21.11 rules |
| 5 | packmerge | the three packs | one zip and the SHA-1 for `server.properties` |
| 6, 7 | glyphsmith, pluginscope | the zip | no broken fonts, no missing models or textures |
| 8 | pluginscope | `SeasonGreeter.jar` | packaging and Java level |
| 9 | foliascan | the same jar | what stops it on Folia |
| 10, 11 | serverdoctor | a settings folder and a log | wrong settings, and the plugin behind an error |

Three steps are supposed to find something: the plugin does not claim Folia support, the sample folder has no accepted EULA, and the log contains errors of a plugin that is broken on purpose. If one of them suddenly finds nothing, the run fails too.

## Tools that are not used

| Tool | Why not |
|---|---|
| mcstage | Release v0.56.0 has no jar attached. The source is public; you can build it yourself. The [QA showcase](../qa) covers the same need: a real server, bots and a verdict |
| texlab | The repository has no release, no README and no licence |
| rp-engine | Its GitHub address answers 404 to visitors |

Checked on 22 December 2026. When a release changes, update version and checksum in `tools.json`.

## Use it for your own project

Replace the files in `project/` and edit the list in `steps()`. Each step is one line: the tool, its arguments, a text that must appear, and the exit code you expect. Pick the text carefully: "exit code 0" alone also passes when a tool did nothing.

## What the tools do not see

The broken demo plugin sleeps on the main thread, leaks a listener on every join and throws an error on every join. `pluginscope` and `foliascan` report none of that, because it is not their job. Static checks are fast and catch packaging mistakes. Behaviour needs a running server.

## What was tested

- All 12 steps gave the expected result with seven released tools, offline, in about 5 s of tool time.
- The finished pack loaded in the real 1.21.11 client: icons in chat, tokens in the hotbar and in the world.
- Merging twice gave the same file.
- With one texture deleted, the run failed and named the missing file.
