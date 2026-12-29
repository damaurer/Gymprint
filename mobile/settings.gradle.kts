// Gradle-Build der nativen Apps (ADR 0126, ADR 0129): Kern `:shared` und Android-App `:android`.
// Die iOS-App unter ios/ baut Xcode; sie holt sich den Kern über :shared:embedAndSignAppleFrameworkForXcode.
pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("androidx(\\..*)?")
                includeGroupByRegex("com\\.android(\\..*)?")
                includeGroupByRegex("com\\.google\\.(android|testing)(\\..*)?")
            }
        }
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        google {
            content {
                includeGroupByRegex("androidx(\\..*)?")
                includeGroupByRegex("com\\.android(\\..*)?")
                includeGroupByRegex("com\\.google\\.(android|testing)(\\..*)?")
            }
        }
        mavenCentral()
    }
}

rootProject.name = "gymprint-mobile"

include(":shared")
include(":android")
project(":android").projectDir = file("android/app")
