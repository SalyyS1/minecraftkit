import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    java
    alias(libs.plugins.run.paper)
}

// Read here, not inside a task block: there, property() would look at the task instead of the project.
val pluginName = property("pluginName").toString()
val pluginMain = property("pluginMain").toString()
val descriptorApiVersion = property("paperDescriptorApiVersion").toString()
val paperApi = "io.papermc.paper:paper-api:${property("paperApiDependencyVersion")}"

java {
    toolchain.languageVersion = JavaLanguageVersion.of(21)
}

dependencies {
    // The server brings the API, so it must not end up in the jar.
    compileOnly(paperApi)
    testImplementation(paperApi)
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.compileJava {
    options.compilerArgs.addAll(listOf("-Xlint:all,-serial,-processing,-classfile", "-Werror"))
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release = 21
}

tasks.processResources {
    val values = mapOf(
        "name" to pluginName,
        "version" to project.version.toString(),
        "main" to pluginMain,
        "apiVersion" to descriptorApiVersion,
    )
    inputs.properties(values)
    filesMatching("paper-plugin.yml") { expand(values) }
}

tasks.jar {
    archiveBaseName = pluginName
}

// The same source gives the same bytes, so a checksum means something.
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

// ./gradlew runServer starts a real Paper server in run/ with this plugin installed. Another version: -PserverVersion=1.21.11
val serverVersion = providers.gradleProperty("serverVersion").getOrElse("26.3")

tasks.runServer {
    minecraftVersion(serverVersion)
    // The jar is for Java 21, but servers since 26.1 run on Java 25 only.
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(if (serverVersion.startsWith("1.")) 21 else 25)
    }
}
