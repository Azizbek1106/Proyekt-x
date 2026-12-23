// The rules of trading and the types they work on. Pure Kotlin, so every rule is tested in seconds on any computer.
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlin.jvm)
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

dependencies {
    api(project(":core:common"))
    api(libs.kotlinx.coroutines.core)
    testImplementation(libs.junit)
}
