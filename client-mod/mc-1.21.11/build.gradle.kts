plugins {
    id("net.fabricmc.fabric-loom-remap")
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(21)
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}

base.archivesName = "mckit-eyes"

loom {
    accessWidenerPath = file("src/main/resources/mckit_eyes.accesswidener")
}

dependencies {
    minecraft("com.mojang:minecraft:1.21.11")
    mappings(loom.officialMojangMappings())
    modImplementation("net.fabricmc:fabric-loader:0.20.1")
}
