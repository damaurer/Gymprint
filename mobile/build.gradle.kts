plugins {
    alias(libs.plugins.kotlin.multiplatform) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.kotlin.compose) apply false
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.multiplatform.library) apply false
    alias(libs.plugins.sqldelight) apply false
}

subprojects {
    configurations.configureEach {
        resolutionStrategy {
            failOnDynamicVersions()
            failOnChangingVersions()
        }
    }
}

// Bauwerkzeuge gibt es je Betriebssystem. Damit gradle/verification-metadata.xml auch unter macOS (CI, iOS) und Windows
// passt, löst dieser Task sie für alle auf; gebraucht wird er nur von tools/update-verification.sh.
val hostTools = listOf("osx", "linux", "windows").map { os ->
    configurations.detachedConfiguration(
        dependencies.create("com.android.tools.build:aapt2:${libs.versions.aapt2.get()}:$os@jar"),
    )
} + listOf("macos-aarch64@tar.gz", "linux-x86_64@tar.gz", "windows-x86_64@zip").map { host ->
    configurations.detachedConfiguration(
        dependencies.create("org.jetbrains.kotlin:kotlin-native-prebuilt:${libs.versions.kotlin.get()}:$host"),
    )
}
tasks.register("resolveHostTools") {
    description = "Löst die Bauwerkzeuge aller Betriebssysteme auf (für die Prüfsummen)."
    val files = files(hostTools)
    inputs.files(files)
    doLast { files.forEach { logger.lifecycle(it.name) } }
}
