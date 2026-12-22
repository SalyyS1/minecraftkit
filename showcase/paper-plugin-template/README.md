# Paper plugin template

A small, complete project for a Paper 1.21.11 plugin in Java 21. It builds as it is.

## Start

You need Java 17 or newer to run Gradle. If there is no JDK 21 on the machine, Gradle downloads one for the compiler.

```
./gradlew build       # compile, test, and write build/libs/TemplatePlugin-0.1.0.jar
./gradlew runServer   # start a real Paper server in run/ with the plugin installed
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

- `paper-plugin.yml` works on Paper and its forks only. For Spigot, use `plugin.yml` and declare commands there.
- The Paper API is `compileOnly`. A library that the server does not have must be shaded or loaded with a plugin loader.
- `setup-gradle` uses Gradle's own caching service. It is free for public repositories. Read its terms for a private one,
  or add `cache-provider: basic`.
- Not tested on Folia. Folia refuses the plugin until the descriptor says `folia-supported: true`.
