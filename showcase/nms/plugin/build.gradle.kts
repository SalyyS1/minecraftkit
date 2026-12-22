java.toolchain.languageVersion = JavaLanguageVersion.of(21)

/** Modules whose classes are copied into the plugin jar. */
val bundled = listOf(project(":api"), project(":v1_21_11"), project(":v26_3"))
evaluationDependsOn(":v1_21_11")
evaluationDependsOn(":v26_3")

dependencies {
    // Only the api is on the compile classpath: the plugin cannot name a server class by accident.
    implementation(project(":api"))
    compileOnly("io.papermc.paper:paper-api:1.21.11-R0.1-SNAPSHOT")

    testImplementation("io.papermc.paper:paper-api:1.21.11-R0.1-SNAPSHOT")
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.jar {
    archiveBaseName = "NmsBridge"
    destinationDirectory = rootProject.layout.projectDirectory.dir("artifacts")
    bundled.forEach { from(it.extensions.getByType<SourceSetContainer>()["main"].output) }
    // Tells Paper that this jar already uses Mojang names, so it is not remapped at load.
    manifest.attributes("paperweight-mappings-namespace" to "mojang")
}

tasks.processResources {
    val values = mapOf("version" to project.version.toString())
    inputs.properties(values)
    filesMatching("paper-plugin.yml") { expand(values) }
}

tasks.test { useJUnitPlatform() }
