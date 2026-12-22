rootProject.name = "nms-bridge"

pluginManagement {
    repositories {
        gradlePluginPortal()
        maven("https://repo.papermc.io/repository/maven-public/")
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven("https://repo.papermc.io/repository/maven-public/")
    }
}

// api: no server internals. v*: one module per server version. plugin: picks one at startup.
include("api", "v1_21_11", "v26_3", "plugin")
