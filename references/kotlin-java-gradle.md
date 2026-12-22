# Kotlin, Java, And Gradle

Build files for Paper plugins. Load [Plugin build and shipping](plugin-build-and-shipping.md) first for the decisions.
`showcase/paper-plugin-template` contains everything on this page as a project that builds.

## Contents

- [Versions](#versions)
- [Java build file](#java-build-file)
- [Wrapper and JDK](#wrapper-and-jdk)
- [Kotlin](#kotlin)
- [Several modules](#several-modules)
- [Shading](#shading)
- [Server internals](#server-internals)
- [CI](#ci)
- [Pitfalls](#pitfalls)
- [Checks](#checks)

## Versions

Current on 22 December 2026. "Used" means a showcase of this kit builds with it.

| Tool | Version | |
|---|---|---|
| Gradle | 9.9.4 | used; runs on Java 17 or newer |
| Paper API for 1.21.11 | `1.21.11-R0.1-SNAPSHOT`, Java 21 | used |
| Paper API for 26.x | `26.3.build.277-stable`, Java 25 | from the Maven metadata and Paper docs |
| `xyz.jpenilla.run-paper` | 3.2.0 | used |
| `org.gradle.toolchains.foojay-resolver-convention` | 1.0.0 | used |
| JUnit | 6.1.3 | used |
| `com.gradleup.shadow` | 9.6.1 | latest release, not used here |
| `io.papermc.paperweight.userdev` | 2.0.0-beta.24 | latest release, not used here |

Look a version up before you write it:

```text
https://services.gradle.org/versions/current
https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/maven-metadata.xml
https://plugins.gradle.org/m2/<id with slashes>/<id>.gradle.plugin/maven-metadata.xml
```

Since 26.1 the Paper API has real build numbers: `<version>.build.<number>-<channel>`, with the channels alpha, beta and
stable. Pin one. The docs also show `26.3.build.+`, which changes by itself and is wrong for a release build.

## Java Build File

`gradle.properties` keeps the two version values apart, because they are not the same thing:

```properties
version=1.0.0
paperApiDependencyVersion=1.21.11-R0.1-SNAPSHOT
paperDescriptorApiVersion=1.21.11
org.gradle.configuration-cache=true
```

`build.gradle.kts`:

```kotlin
plugins {
    java
    alias(libs.plugins.run.paper)
}

// Read properties here. Inside a task block, property() looks at the task.
val paperApi = "io.papermc.paper:paper-api:${property("paperApiDependencyVersion")}"
val descriptorApiVersion = property("paperDescriptorApiVersion").toString()

java { toolchain.languageVersion = JavaLanguageVersion.of(21) }

dependencies {
    compileOnly(paperApi)
    testImplementation(paperApi)
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)   // Gradle 9 no longer adds it for you
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release = 21
    options.compilerArgs.addAll(listOf("-Xlint:all,-serial,-processing,-classfile", "-Werror"))
}

tasks.processResources {
    val values = mapOf("version" to project.version.toString(), "paperDescriptorApiVersion" to descriptorApiVersion)
    inputs.properties(values)
    filesMatching(listOf("plugin.yml", "paper-plugin.yml")) { expand(values) }
}

tasks.test { useJUnitPlatform() }
tasks.runServer { minecraftVersion("1.21.11") }
```

`settings.gradle.kts`:

```kotlin
plugins { id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0" }

rootProject.name = "example"

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
        maven("https://repo.papermc.io/repository/maven-public/")
    }
}
```

`gradle/libs.versions.toml` holds the versions from the table. `-Werror` is worth it: it turns a removed or deprecated
Paper method into a build error on the day you update.

## Wrapper And JDK

```text
gradle wrapper --gradle-version 9.9.4 --gradle-distribution-sha256-sum <sha256 from services.gradle.org>
./gradlew wrapper --gradle-version 9.9.4 --gradle-distribution-sha256-sum <same>
```

Run it twice. The first run copies the `gradle-wrapper.jar` of the old Gradle; the second writes the one that belongs to
the new version. Compare it with `https://services.gradle.org/distributions/gradle-9.9.4-wrapper.jar.sha256`.
Commit `gradlew`, `gradlew.bat` and `gradle/wrapper/*`.

The JDK that runs Gradle and the JDK that compiles are two things. The toolchain picks the compiler; `options.release`
sets the oldest JVM that can run the result.

## Kotlin

Kotlin is a normal choice when the team writes it. Plan for these:

- The standard library is not on the server. Deliver it with `libraries:`, a plugin loader, or shading. Without that:
  `NoClassDefFoundError: kotlin/jvm/internal/Intrinsics`.
- Do not relocate `kotlin.*` without tests for reflection and serialization.
- An API for other plugins should look like Java: interfaces, records, Java collections, no default arguments, no `Unit`.
- A coroutine scope belongs to the plugin and is cancelled in `onDisable`. `Dispatchers.IO` may never touch the world.
- Set the JVM target through `kotlin { jvmToolchain(21) }`, the same value as Java.

## Several Modules

To copy your own modules into one plugin jar you do not need Shadow:

```kotlin
val embedded = configurations.create("embedded") {
    isTransitive = false
    attributes {
        attribute(Usage.USAGE_ATTRIBUTE, objects.named(Usage.JAVA_RUNTIME))
        attribute(LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE, objects.named(LibraryElements.CLASSES))
    }
}
configurations.implementation { extendsFrom(embedded) }
dependencies { embedded(project(":common")) }
tasks.jar { from(embedded) }
```

`CLASSES` gives folders with class files. Resources of such a module would need the `RESOURCES` variant as well.
Two plugins may carry the same shared classes: with `paper-plugin.yml` each plugin sees its own copy. With `plugin.yml`
classes are shared between plugins, so give each copy its own package (relocate).

## Shading

Shade a third-party library only when the server and `libraries:` cannot provide it.

```kotlin
plugins { alias(libs.plugins.shadow) }

tasks.shadowJar {
    archiveClassifier.set("")
    relocate("com.zaxxer.hikari", "dev.salyvn.example.libs.hikari")
    mergeServiceFiles()
}
tasks.jar { enabled = false }
tasks.assemble { dependsOn(tasks.shadowJar) }
```

- Turning the plain `jar` task off leaves exactly one jar, so nobody uploads the wrong one.
- Relocate only the library's own package. Never relocate Paper, Bukkit or another plugin's API.
- `mergeServiceFiles()` keeps `META-INF/services`, which JDBC drivers need.
- Avoid `minimize()`. It removes classes that are only reached by reflection.

## Server Internals

Use `paperweight-userdev` in its own module, one for each exact version:
`paperweight.paperDevBundle("1.21.11-R0.1-SNAPSHOT")`.

- Up to 1.21.11 a jar can be Mojang-mapped (default for Paper) or reobfuscated to Spigot names with `reobfJar`.
- From 26.1 Minecraft is not obfuscated. `reobfJar` no longer works, and reobfuscated plugins do not load on Paper.

Read [NMS and mappings](nms-and-mappings.md) before you write such a module.

## CI

`showcase/paper-plugin-template/.github/workflows/ci.yml` builds each push, and for a tag creates a draft release from
the same files. Action versions in December 2026: `actions/checkout@v7`, `actions/setup-java@v6`,
`gradle/actions/setup-gradle@v6`, `actions/upload-artifact@v7`, `actions/download-artifact@v8`.

`setup-gradle` checks the wrapper jar by itself. Its default cache is a proprietary Gradle service that is free for
public repositories; `cache-provider: basic` selects the open one.

For a release with third-party libraries add dependency verification:
`./gradlew --write-verification-metadata sha256 build`, then review and commit `gradle/verification-metadata.xml`.
A `-SNAPSHOT` such as the 1.21.11 Paper API changes its bytes, so its entry has to be renewed when it does.

## Pitfalls

All of these happened while the showcases were built.

| Message | Fix |
|---|---|
| `Could not get unknown property 'x' for task ':processResources'` | read `property("x")` outside the task block |
| `cannot serialize Gradle script object references` | `zipTree` inside a lazy block of `tasks.jar`; use the `embedded` configuration above |
| `'by creating' / 'by registering' is deprecated` (Gradle 9.6 and later) | `configurations.create("name")`, `tasks.register<Type>("name")` |
| Tests fail but no reason is printed | set `testLogging.exceptionFormat = FULL` and do not use `-q` |
| Test needs a server class | the rule and the Bukkit call are in one class; separate them |

## Checks

```text
./gradlew clean build
unzip -l <the jar>        # descriptor, your packages, no org/bukkit or io/papermc
```

For reproducible jars set `isPreserveFileTimestamps = false` and `isReproducibleFileOrder = true` on
`AbstractArchiveTask`, and put no build time into the jar. Build twice in two folders and compare the checksums before
you claim it.

Sources: [Paper project setup](https://docs.papermc.io/paper/dev/project-setup/),
[paperweight-userdev](https://docs.papermc.io/paper/dev/userdev/),
[Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html),
[configuration cache](https://docs.gradle.org/current/userguide/configuration_cache.html),
[Shadow](https://gradleup.com/shadow/).
