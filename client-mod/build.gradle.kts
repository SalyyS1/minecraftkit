// Fabric Loom has two plugins: until 1.21.11 the names in the game are hidden and the finished mod is translated ("remap"),
// from 26.1 on they are readable and it is not.
plugins {
    java
    id("net.fabricmc.fabric-loom-remap") version "1.20.2" apply false
    id("net.fabricmc.fabric-loom") version "1.20.2" apply false
}

layout.buildDirectory = layout.projectDirectory.dir("out")

subprojects {
    apply(plugin = "java")
    layout.buildDirectory = rootProject.layout.projectDirectory.dir("out/$name")

    // Everything but the names of the game is common.
    the<SourceSetContainer>()["main"].apply {
        java.srcDir(rootProject.file("src/main/java"))
        resources.srcDir(rootProject.file("src/main/resources"))
    }

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }

    tasks.withType<AbstractArchiveTask>().configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }

    tasks.named<ProcessResources>("processResources") {
        val values = mapOf("version" to project.version.toString(), "minecraft" to project.property("minecraft").toString(), "java" to project.property("java_version").toString())
        inputs.properties(values)
        filesMatching("fabric.mod.json") { expand(values) }
    }
}
