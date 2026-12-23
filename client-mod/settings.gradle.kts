pluginManagement {
    repositories {
        maven("https://maven.fabricmc.net/")
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "mckit-eyes"

// One small project per version of the game. `-Pgame=1.21.11` takes only that one, so the other game is not fetched.
val wanted = providers.gradleProperty("game").orNull
listOf("1.21.11", "26.3").filter { wanted == null || it == wanted }.forEach { include("mc-$it") }
