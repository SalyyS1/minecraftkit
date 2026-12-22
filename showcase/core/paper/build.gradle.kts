repositories {
    maven("https://repo.papermc.io/repository/maven-public/")
}

dependencies {
    compileOnly(libs.paper.api)
    implementation(project(":logic"))
}

// The finished jar lands in artifacts/ and contains the logic classes.
tasks.jar {
    archiveBaseName = "SeasonCore-paper"
    destinationDirectory = rootProject.layout.projectDirectory.dir("artifacts")
    from(project(":logic").sourceSets.main.get().output)
}
