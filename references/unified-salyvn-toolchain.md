# The SalyyS1 Command-Line Tools

How to combine the separate Minecraft tools of github.com/SalyyS1 in one project. Everything marked "ran" was run on 22 December 2026 with the versions below, Java 21, offline. A complete working example is `showcase/suite/` in the kit's repository.

## 1. Which tool for which job

| You have | Tool | Command that ran | Finds or makes |
|---|---|---|---|
| Small pictures that should appear in chat or menus | glyphsmith 0.6.0 | `glyphsmith build glyphs.yml --out icons --lock lock.json --snippets strings.txt` | a font pack and strings to paste |
| A pack with fonts | glyphsmith | `glyphsmith audit pack.zip --strict` | broken providers, codepoint clashes |
| A pack from before 1.21.4 with `custom_model_data` overrides | packmigrate 0.5.0 | `packmigrate OLD --versions 1.21.11 --strip-overrides --out NEW --write` | `assets/<ns>/items/*.json` |
| Several packs, one download | packmerge 0.5.0 | `packmerge LOW HIGH --zip all.zip --versions 1.21.11 --strict` | one zip and its SHA-1 |
| A pack with shaders | shadersmith 0.6.0 | `shadersmith check PACK --mc 1.21.11 --strict` | wrong uniforms, samplers, file names |
| Any pack | pluginscope 0.7.0 | `pluginscope pack all.zip --pack-format 75 --no-fetch` | missing models and textures |
| A plugin jar | pluginscope | `pluginscope jar X.jar --target-java 21` | descriptor, shading, Java level |
| A plugin jar and the API jar | pluginscope | `pluginscope compat X.jar --api paper-api.jar` | calls that do not exist in that version |
| A plugins folder | pluginscope | `pluginscope stack plugins/` | missing dependencies, two plugins with one command |
| A plugin that should run on Folia | foliascan 1.1.0 | `foliascan X.jar` | thread problems; exit code 1 when Folia would refuse it |
| A server folder or a log | serverdoctor 1.0.0 | `serverdoctor config DIR`, `serverdoctor log latest.log --plugins DIR` | risky settings, the plugin behind an error |

Each command starts with `java --enable-native-access=ALL-UNNAMED -jar <file>.jar`. The flag only silences a Java warning.

Three names of the suite cannot be used from a download today:

| Name | State |
|---|---|
| mcstage | Release v0.56.0 has no jar attached. The source is public and has to be built. Not verified here |
| texlab | Repository without release, README or licence. Not verified |
| rp-engine | github.com/SalyyS1/rp-engine answers 404 to visitors. Do not send users there |

Say so when a user asks for them. Do not invent their commands.

## 2. Getting the tools

Every tool is one jar on its release page. The file name has the version for glyphsmith, shadersmith, pluginscope, foliascan and serverdoctor, but not for packmerge and packmigrate, so a file called `packmerge.jar` does not tell you what it is. Pin a SHA-256. `showcase/suite/tools.json` has version, file name and checksum of all seven, and `pipeline.py --fetch` downloads and compares them.

For the kit's MCP tool `mc_suite_orchestrate`, put the jars into `~/.minecraftkit/tools/` as `<tool>.jar`, or set `<TOOL>_JAR`. `mc_suite_catalog` shows what it found.

## 3. Order that works

1. **Make the parts.** glyphsmith for icons, packmigrate for old packs, shadersmith for effects. Each writes its own folder.
2. **Check each part** with the tool that knows it, while the error still points to one folder.
3. **Merge once** with packmerge. The list goes from lowest to highest priority.
4. **Check the merged zip**, not only the parts: clashes appear only here.
5. **Check the plugins**: `jar`, then `compat` against the API jar of the exact server version, then `stack` on the whole folder.
6. **Run it on a real server.** The tools read files. They do not see a slow event handler or a leak. Use `end-to-end-qa-pipeline.md`.
7. **Read the log** with serverdoctor when the run went wrong.

## 4. Small complete example

`glyphs/glyphs.yml`, next to a 9x9 `art/spring.png`:

```yaml
namespace: seasons
font: seasons:icons
description: Season chat icons
versions: 1.21.11
codepoints: U+F0000
shifts: 64
glyphs:
  season.spring:
    image: art/spring.png
    height: 9
    ascent: 8
```

```sh
J="java --enable-native-access=ALL-UNNAMED -jar"
$J glyphsmith-0.6.0.jar build glyphs/glyphs.yml --out icons --lock glyphs/lock.json --snippets strings.txt
$J packmigrate.jar old-pack --versions 1.21.11 --strip-overrides --out tokens --write
$J packmerge.jar tokens icons --zip pack.zip --versions 1.21.11 --description "Four Seasons" --strict
$J glyphsmith-0.6.0.jar audit pack.zip --strict
$J pluginscope-0.7.0.jar pack pack.zip --pack-format 75 --no-fetch --fail-on warning
```

The last lines of the merge:

```
0 error(s), 0 warning(s), 0 note(s)
Zipped 19 file(s) to four-seasons-pack.zip
resource-pack-sha1=...
```

Put that SHA-1 into `resource-pack-sha1` of `server.properties`; players then download the pack again only when it changed. The same input gives the same zip byte for byte, which the example checks.

In chat the icon is `{"text":"\uDB80\uDC00","font":"seasons:icons"}`; `strings.txt` lists every icon as raw text, escape, MiniMessage and JSON. Commit `lock.json`: it keeps the codepoints stable when you add icons later.

## 5. Pitfalls that really happened

- **Exit code 1 can be a normal answer.** foliascan returns 1 for every plugin without `folia-supported: true`. For a Paper-only server that is information, not an error. Decide the expected code per step.
- **Exit code 0 can mean "nothing was checked".** `pluginscope pack --mc 1.21.11 --no-fetch` passes but prints P014: without its downloaded table it does not know the format of 1.21.11 and skips those checks. Use `--pack-format 75`.
- **Version options differ.** shadersmith wants `--mc`, packmigrate and packmerge want `--versions`, pluginscope wants `--target`, `--mc` or `--pack-format` depending on the subcommand. Read `<tool> <subcommand> --help` before writing a script; examples in older texts (`packmigrate audit --to`, `packmerge merge -o`, `shadersmith check --target`) do not exist in these versions.
- **packmigrate changes nothing without `--write`.** It prints a plan. With `--out` the old pack stays untouched.
- **Overrides stay in the model file** unless you add `--strip-overrides`; pluginscope then reports P042.
- **`shadersmith new` writes `posteffect-commands.txt`** next to `assets`. Do not ship it. It also says that 1.21.11 has no `/posteffect` command: the effect is in the pack, but on 1.21.11 only a mod can start it.
- **A false warning:** serverdoctor 1.0.0 reports C012, "A Paper config has no version key", for files that Paper 1.21.11 wrote itself. It does not know the key `_version`. Ignore it.
- **Another one:** serverdoctor reported L031, a disconnect during the configuration phase, for a normal exception in `PlayerJoinEvent`. The stack trace contains the word, but no player was disconnected. Compare with `lost connection` lines.
- **Static tools passed a plugin that freezes the server.** `pluginscope jar`, `pluginscope compat` and `foliascan` found no main-thread sleep and no listener leak in the broken demo plugin.
- The tools keep caches in the user's home folder. In CI set `-Duser.home=<work folder>`, so a run does not depend on an earlier one.

## 6. Test recipe

1. Run the pipeline twice into two folders and compare the zip checksums.
2. Break something on purpose, for example delete one texture, and check that the run fails and names the file.
3. Load the zip in the client and read the log for `Missing` and `Failed to load`.
4. Record tool versions and checksums with the result.

## 7. Minecraft 26.x

The help texts name formats up to 26.3 (pack format 97), and shadersmith and packmigrate accept 26.3 as a target. Only 1.21.11 was run here. For 26.x add its paper-api jar to `compat`, and test the result in that client before you promise anything.
