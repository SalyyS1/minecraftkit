/** Modules whose classes are copied into the plugin jar. Asking for "classes" gives folders, so nothing is unzipped. */
val embedded = configurations.create("embedded") {
    isTransitive = false
    attributes {
        attribute(Usage.USAGE_ATTRIBUTE, objects.named(Usage.JAVA_RUNTIME))
        attribute(LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE, objects.named(LibraryElements.CLASSES))
    }
}
configurations.implementation { extendsFrom(embedded) }

dependencies {
    embedded(project(":common"))
    embedded(project(":seasonblades-api"))
}

tasks.jar {
    archiveBaseName = "SeasonBlades"
    from(embedded)
}
