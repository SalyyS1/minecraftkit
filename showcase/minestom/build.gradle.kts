import java.util.zip.ZipFile

plugins {
    java
    application
}

// The last Minestom release for Minecraft 1.21.11. The part behind the dash is the Minecraft version: it must match the players'.
val minestom = "2026.05.17-1.21.11"

java.toolchain.languageVersion = JavaLanguageVersion.of(25)

dependencies {
    implementation("net.minestom:minestom:$minestom")
    implementation("dev.hollowcube:schem:2.0.1")
    implementation("org.slf4j:slf4j-api:2.0.18")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.18")

    testImplementation("net.minestom:testing:$minestom")
    testImplementation("org.junit.jupiter:junit-jupiter:6.0.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.0.3")
}

// Map, packs and dialogs. In the MCKit repository, assets.py collects them; the source download has them.
sourceSets.main {
    resources.srcDir("assets")
}

application.mainClass = "io.github.salyys1.seasons.petalrush.Main"

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.compilerArgs.add("-Xlint:deprecation,unchecked,removal")
}

tasks.test {
    useJUnitPlatform()
    maxHeapSize = "512m"
    systemProperty("minestom.inside-test", "true")
    testLogging.exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    testLogging.events("passed", "failed")
}

// Two libraries register providers in the same service file. In one jar only one file can have that name, so the lines are joined.
val services = tasks.register("mergeServices") {
    val libraries: FileCollection = configurations.runtimeClasspath.get()
    val target = layout.buildDirectory.dir("services")
    inputs.files(libraries)
    outputs.dir(target)
    doLast {
        val lines = sortedMapOf<String, MutableSet<String>>()
        libraries.forEach { jar ->
            ZipFile(jar).use { zip ->
                for (file in zip.entries()) {
                    if (!file.isDirectory && file.name.startsWith("META-INF/services/")) {
                        lines.getOrPut(file.name) { linkedSetOf() } += zip.getInputStream(file).reader().readLines().filter { it.isNotBlank() }
                    }
                }
            }
        }
        target.get().asFile.deleteRecursively()
        lines.forEach { (name, content) -> target.get().file(name).asFile.apply { parentFile.mkdirs() }.writeText(content.joinToString("\n", postfix = "\n")) }
    }
}

// One file that starts with: java -jar PetalRush-1.0.0.jar
val server = tasks.register<Jar>("serverJar") {
    description = "Builds the server with all libraries in one jar."
    group = "build"
    archiveBaseName = "PetalRush"
    destinationDirectory = layout.projectDirectory.dir("artifacts")
    manifest.attributes("Main-Class" to application.mainClass.get(), "Enable-Native-Access" to "ALL-UNNAMED")
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    duplicatesStrategy = DuplicatesStrategy.FAIL

    val libraries = configurations.runtimeClasspath
    val own = sourceSets.main.get().output
    val fastutil by lazy { fastutilInUse(own.classesDirs.files + libraries.get().files) }
    from(own)
    from(services)
    from("licenses") { into("META-INF/licenses") }
    from(libraries.map { files -> files.map { zipTree(it) } }) {
        exclude("META-INF/MANIFEST.MF", "META-INF/*.SF", "META-INF/*.RSA", "META-INF/maven/**", "META-INF/services/**", "META-INF/LICENSE*", "META-INF/NOTICE*", "META-INF/proguard/**", "META-INF/versions/*/module-info.class", "module-info.class")
        // GPL-3.0 data for old MCEdit files, which this game does not read.
        exclude("net/hollowcube/schem/legacy_blocks*", "net/hollowcube/schem/reader/MCEditSchematicReader*")
        exclude { it.path.startsWith("it/unimi/dsi/fastutil/") && !it.isDirectory && it.path.removeSuffix(".class") !in fastutil }
        includeEmptyDirs = false
    }
}
tasks.assemble { dependsOn(server) }

/** fastutil is 24 MB, of which a server uses a small part. Follows every name of a fastutil class from class file to class file. */
fun fastutilInUse(classpath: Collection<File>): Set<String> {
    val name = Regex("it/unimi/dsi/fastutil/[\\w/$]+")
    val library = HashMap<String, Set<String>>()
    val open = ArrayDeque<String>()
    fun names(bytes: ByteArray) = name.findAll(String(bytes, Charsets.ISO_8859_1)).map { it.value }.toSet()
    for (entry in classpath) {
        if (entry.isDirectory) entry.walk().filter { it.extension == "class" }.forEach { open += names(it.readBytes()) }
        else ZipFile(entry).use { zip ->
            for (file in zip.entries()) {
                if (!file.name.endsWith(".class")) continue
                val found = names(zip.getInputStream(file).readBytes())
                if (file.name.startsWith("it/unimi/dsi/fastutil/")) library[file.name.removeSuffix(".class")] = found else open += found
            }
        }
    }
    val used = HashSet<String>()
    while (open.isNotEmpty()) {
        val next = open.removeLast()
        if (next in library && used.add(next)) open += library.getValue(next)
    }
    return used
}
