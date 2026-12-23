plugins {
    id("net.fabricmc.fabric-loom")
}

// Port and most mixins are the same from 26.3 on.
sourceSets.main {
    java.srcDir(rootProject.file("mc-26/src/main/java"))
    resources.srcDir(rootProject.file("mc-26/src/main/resources"))
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(25)
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 25
}

base.archivesName = "mckit-eyes"

tasks.jar {
    archiveClassifier = "26.3"
}

loom {
    accessWidenerPath = file("src/main/resources/mckit_eyes.accesswidener")
}

dependencies {
    minecraft("com.mojang:minecraft:26.3")
    implementation("net.fabricmc:fabric-loader:0.20.1")
}
