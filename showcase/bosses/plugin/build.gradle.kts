import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    java
}

val paperApi = "io.papermc.paper:paper-api:${property("paperApiDependencyVersion")}"

java {
    toolchain.languageVersion = JavaLanguageVersion.of(21)
}

dependencies {
    compileOnly(paperApi)
    // Only the API, only to compile. The BetterModel plugin itself goes into the plugins folder of the server.
    compileOnly("io.github.toxicity188:bettermodel-api:${property("betterModelVersion")}") { isTransitive = false }
    compileOnly("io.github.toxicity188:bettermodel-bukkit-api:${property("betterModelVersion")}") { isTransitive = false }
    testImplementation(paperApi)
    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

/** Boss files that travel inside the jar: from this repository, or from the `content` folder of the source zip. */
val bossData = listOf("content/bosses", "../data").map(::file).firstOrNull { it.isDirectory }
val bossModels = listOf("content/models", "../../../site/models").map(::file).firstOrNull { it.isDirectory }

tasks.processResources {
    val values = mapOf("version" to project.version.toString(), "apiVersion" to providers.gradleProperty("paperDescriptorApiVersion").get())
    inputs.properties(values)
    filesMatching("paper-plugin.yml") { expand(values) }
    bossData?.let { from(it) { include("*.json"); into("content/bosses") } }
    bossModels?.let { from(it) { include("boss_*.bbmodel", "npc_*.bbmodel"); into("content/models") } }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release = 21
    options.compilerArgs.addAll(listOf("-Xlint:all,-serial,-processing,-classfile", "-Werror"))
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

tasks.test {
    useJUnitPlatform()
    testLogging {
        events("failed", "skipped")
        exceptionFormat = TestExceptionFormat.FULL
    }
}

tasks.jar {
    destinationDirectory = layout.projectDirectory.dir("artifacts")
}
