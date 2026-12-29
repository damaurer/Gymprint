import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

// Serveradressen aus config/servers.xcconfig (gemeinsam mit iOS); Vorrang: Gradle-Eigenschaft
// (-P… bzw. ORG_GRADLE_PROJECT_…), dann servers.local.xcconfig, dann die Vorgabe.
val serverFiles = listOf("servers.xcconfig", "servers.local.xcconfig").map { name ->
    providers.fileContents(rootProject.layout.projectDirectory.file("config/$name")).asText.orElse("")
}

fun serverHost(name: String): String {
    val line = Regex("^\\s*$name\\s*=\\s*(\\S+)\\s*$", RegexOption.MULTILINE)
    return providers.gradleProperty(name).orNull
        ?: serverFiles.mapNotNull { line.find(it.get())?.groupValues?.get(1) }.lastOrNull()
        ?: error("$name fehlt in config/servers.xcconfig")
}

android {
    namespace = "app.gymprint.android"
    compileSdk {
        version = release(libs.versions.androidCompileSdk.get().toInt()) {
            minorApiLevel = libs.versions.androidCompileSdkMinor.get().toInt()
        }
    }

    defaultConfig {
        applicationId = "app.gymprint"
        minSdk = libs.versions.androidMinSdk.get().toInt()
        targetSdk = libs.versions.androidTargetSdk.get().toInt()
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    // Eigene Kennung je Umgebung, damit alle Varianten nebeneinander installiert sein können
    flavorDimensions += "environment"
    productFlavors {
        create("local") {
            applicationIdSuffix = ".local"
            buildConfigField("String", "SERVER_HOST", "\"${serverHost("GYMPRINT_LOCAL_HOST")}\"")
        }
        create("staging") {
            applicationIdSuffix = ".staging"
            buildConfigField("String", "SERVER_HOST", "\"${serverHost("GYMPRINT_STAGING_HOST")}\"")
        }
        create("production") {
            buildConfigField("String", "SERVER_HOST", "\"${serverHost("GYMPRINT_PRODUCTION_HOST")}\"")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    androidResources {
        localeFilters += listOf("de", "en")
    }

    lint {
        warningsAsErrors = true
        // Versionen hebt Dependabot an, nicht der Bau
        disable += listOf("GradleDependency", "NewerVersionAvailable", "AndroidGradlePluginVersion")
    }
}

androidComponents {
    // Die lokale Variante spricht unverschlüsselt mit dem eigenen Rechner und wird nie ausgeliefert
    beforeVariants(selector().withFlavor("environment" to "local").withBuildType("release")) {
        it.enable = false
    }
}

kotlin {
    compilerOptions {
        jvmTarget = JvmTarget.JVM_17
        allWarningsAsErrors = true
    }
}

dependencies {
    implementation(project(":shared"))
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation(libs.core.splashscreen)

    testImplementation(libs.junit)

    androidTestImplementation(platform(libs.compose.bom))
    androidTestImplementation(libs.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.junit)
    debugImplementation(platform(libs.compose.bom))
    debugImplementation(libs.compose.ui.test.manifest)
}
