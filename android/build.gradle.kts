plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.0" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.0" apply false
}

// OneDrive cloud sync sets ReadOnly/Reparse attributes that block AGP incremental writes under android/app/build.
if (rootDir.absolutePath.contains("OneDrive", ignoreCase = true)) {
    val externalBuildRoot = java.io.File(System.getProperty("java.io.tmpdir"), "safevac-android-build")
    allprojects {
        layout.buildDirectory.set(java.io.File(externalBuildRoot, project.name))
    }
}
