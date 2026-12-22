import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    java
    alias(libs.plugins.run.paper)
}

val paperApi = "io.papermc.paper:paper-api:${property("paperApiDependencyVersion")}"
val catalog = libs

subprojects {
    apply(plugin = "java")

    java {
        toolchain.languageVersion = JavaLanguageVersion.of(21)
    }

    dependencies {
        compileOnly(paperApi)
        testImplementation(paperApi)
        testImplementation(platform(catalog.junit.bom))
        testImplementation(catalog.junit.jupiter)
        testRuntimeOnly(catalog.junit.launcher)
        testRuntimeOnly(catalog.sqlite)
    }

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
        options.release = 21
        options.compilerArgs.addAll(listOf("-Xlint:all,-serial,-processing,-classfile", "-Werror"))
    }

    tasks.withType<AbstractArchiveTask>().configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }

    tasks.test {
        useJUnitPlatform()
        testLogging {
            events("failed", "skipped")
            exceptionFormat = TestExceptionFormat.FULL
        }
    }

    tasks.processResources {
        val values = mapOf(
            "version" to project.version.toString(),
            "apiVersion" to rootProject.property("paperDescriptorApiVersion").toString(),
        )
        inputs.properties(values)
        filesMatching("paper-plugin.yml") { expand(values) }
    }
}

/** Copies the two installable jars into one easy-to-find folder. */
val collectJars = tasks.register<Copy>("collectJars") {
    from(project(":seasonblades").tasks.named("jar"), project(":seasonquests").tasks.named("jar"))
    into(layout.projectDirectory.dir("artifacts"))
}

tasks.assemble { dependsOn(collectJars) }
tasks.jar { enabled = false }

tasks.runServer {
    minecraftVersion("1.21.11")
    pluginJars.from(project(":seasonblades").tasks.named("jar"), project(":seasonquests").tasks.named("jar"))
}
