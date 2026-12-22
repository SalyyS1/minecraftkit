plugins {
    java
    id("net.fabricmc.fabric-loom-remap") version "1.20.2"
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(21)
}

layout.buildDirectory = layout.projectDirectory.dir("out")

loom {
    accessWidenerPath = file("src/main/resources/mckit_eyes.accesswidener")
}

dependencies {
    minecraft("com.mojang:minecraft:1.21.11")
    mappings(loom.officialMojangMappings())
    modImplementation("net.fabricmc:fabric-loader:0.20.1")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release = 21
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

tasks.processResources {
    val values = mapOf("version" to project.version.toString())
    inputs.properties(values)
    filesMatching("fabric.mod.json") { expand(values) }
}
