plugins {
    id("io.papermc.paperweight.userdev")
}

// Minecraft 26.x runs on Java 25, so this module is compiled to Java 25 class files.
// The plugin only touches them after it has seen a 26.3 server, which runs Java 25 anyway.
java.toolchain.languageVersion = JavaLanguageVersion.of(25)

dependencies {
    paperweight.paperDevBundle("26.3.build.277-stable")
    implementation(project(":api"))
}
