plugins {
    id("net.fabricmc.fabric-loom-remap")
}

dependencies {
    minecraft(libs.minecraft)
    mappings(loom.officialMojangMappings())
    modImplementation(libs.fabric.loader)
    modImplementation(libs.fabric.api)
    implementation(project(":logic"))
}

tasks.jar {
    from(project(":logic").sourceSets.main.get().output)
}

// Minecraft 1.21.11 runs obfuscated names, so the jar for players is the remapped one.
tasks.remapJar {
    archiveBaseName = "SeasonCore-fabric"
    destinationDirectory = rootProject.layout.projectDirectory.dir("artifacts")
}
