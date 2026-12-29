import org.gradle.api.artifacts.component.ComponentIdentifier
import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedComponentResult
import org.gradle.api.artifacts.result.ResolvedDependencyResult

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

// Alles, was in den ausgelieferten Apps steckt, als gradle.lockfile unter build/: Dieses Format liest Trivy (ADR 0130).
// Bauwerkzeuge und Testbibliotheken stehen nicht darin.
val shippedConfigurations = mapOf("android" to "productionReleaseRuntimeClasspath", "shared" to "iosArm64CompileKlibraries")
subprojects {
    val shipped = shippedConfigurations.getValue(name)
    tasks.register("writeShippedDependencies") {
        description = "Schreibt die Abhängigkeiten der ausgelieferten App für die Schwachstellenprüfung."
        val root = configurations.named(shipped).flatMap { it.incoming.resolutionResult.rootComponent }
        val lockfile = layout.buildDirectory.file("dependencies/gradle.lockfile")
        inputs.property("dependencies", root.map(::moduleCoordinates))
        outputs.file(lockfile)
        doLast {
            val modules = inputs.properties.getValue("dependencies") as Collection<*>
            check(modules.isNotEmpty()) { "Keine Abhängigkeiten in $shipped gefunden" }
            lockfile.get().asFile.writeText(modules.joinToString("") { "$it=$shipped\n" })
        }
    }
}

fun moduleCoordinates(root: ResolvedComponentResult): List<String> {
    val seen = mutableSetOf<ComponentIdentifier>()
    val queue = ArrayDeque(listOf(root))
    while (queue.isNotEmpty()) {
        val component = queue.removeFirst()
        if (seen.add(component.id)) {
            component.dependencies.filterIsInstance<ResolvedDependencyResult>().mapTo(queue) { it.selected }
        }
    }
    return seen.filterIsInstance<ModuleComponentIdentifier>().map { "${it.group}:${it.module}:${it.version}" }.sorted()
}
