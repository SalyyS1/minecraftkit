plugins {
    // Downloads a JDK 21 when the machine has none.
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "BossStage"

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral() // BetterModel publishes its API here
        maven("https://repo.papermc.io/repository/maven-public/")
    }
}
