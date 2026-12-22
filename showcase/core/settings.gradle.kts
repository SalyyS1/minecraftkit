rootProject.name = "SeasonCore"

pluginManagement {
    repositories {
        gradlePluginPortal()
        maven("https://maven.fabricmc.net/")
    }
}

// logic knows nothing about Minecraft. paper and fabric are thin shells around it.
include("logic", "paper", "fabric")
