pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "ciber-trade-android"

include(":app")
include(":core:common", ":core:domain", ":core:network", ":core:sample", ":core:testing")
include(":core:data", ":core:designsystem", ":core:ui")
include(":feature:home", ":feature:markets", ":feature:intelligence", ":feature:portfolio", ":feature:settings")
