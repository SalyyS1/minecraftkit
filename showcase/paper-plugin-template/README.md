# Paper plugin template

A small, complete project for a Paper plugin in Java 21. It builds as it is. It is compiled against the API of 1.21.11,
and the same jar runs on Paper 1.21.11 and 26.3.

## Start

You need Java 17 or newer to run Gradle. If there is no JDK 21 on the machine, Gradle downloads one for the compiler.

```
./gradlew build       # compile, test, and write build/libs/TemplatePlugin-0.1.0.jar
./gradlew runServer   # start a real Paper 26.3 server in run/ with the plugin installed
./gradlew runServer -PserverVersion=1.21.11      # the same with the older version
```

On Windows use `gradlew.bat`. The first `runServer` stops until you accept the Minecraft EULA in `run/eula.txt`.

## Make it yours

1. Change the four lines at the top of `gradle.properties`.
2. Rename the package `com.example.template` and the class `TemplatePlugin` in your IDE, so they match `pluginMain`.
3. Change the project name in `settings.gradle.kts` and the permissions in `paper-plugin.yml`.
4. Run `./gradlew build`. A test fails if the descriptor names a class that does not exist.

## What is inside

| Part | Why |
|---|---|
| Gradle Wrapper 9.9.4 with a checksum | everyone builds with the same Gradle |
| `gradle/libs.versions.toml` | library and plugin versions in one place |
| `paper-plugin.yml` | filled in from `gradle.properties`, so name and version exist once |
| `Settings` | the config as one checked value; a broken file never replaces a good one |
| `Cooldowns` | logic without Bukkit, tested with a fake clock |
| `.github/workflows/ci.yml` | builds every push; a tag `v0.1.0` creates a draft release with checksums |
| `RELEASING.md` | what to check before others install it |

## Good to know

- **One jar for both versions.** `api-version: 1.21.11` is the oldest server that accepts it. Keep compiling against the oldest version you
  want to support; then you cannot use something it does not have. For something that exists only since 26.x, raise both values in
  `gradle.properties` and the Java version to 25. Since 26.2 Paper brings Adventure 5, without the calls that Adventure 4 had marked
  as deprecated; the compiler flags `-Xlint:all -Werror` of this project refuse those already.
- Do not start both versions in the same `run/` folder: a server of 26.x rebuilds the world, and no older one can open it again.
- `paper-plugin.yml` works on Paper and its forks only. For Spigot, use `plugin.yml` and declare commands there.
- The Paper API is `compileOnly`. A library that the server does not have must be shaded or loaded with a plugin loader.
- `setup-gradle` uses Gradle's own caching service. It is free for public repositories. Read its terms for a private one,
  or add `cache-provider: basic`.
- Not tested on Folia. Folia refuses the plugin until the descriptor says `folia-supported: true`.
