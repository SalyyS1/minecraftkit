plugins {
    alias(libs.plugins.loom) apply false
}

subprojects {
    apply(plugin = "java-library")

    repositories {
        mavenCentral()
    }

    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion = JavaLanguageVersion.of(21)
    }

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }

    tasks.withType<AbstractArchiveTask>().configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }

    tasks.named<ProcessResources>("processResources") {
        val values = mapOf("version" to project.version.toString())
        inputs.properties(values)
        filesMatching(listOf("paper-plugin.yml", "fabric.mod.json")) { expand(values) }
    }
}
