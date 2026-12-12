import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

val localProperties = Properties().apply {
    val propertiesFile = rootProject.file("local.properties")
    if (propertiesFile.isFile) propertiesFile.inputStream().use(::load)
}
val configuredBackendUrl = providers.environmentVariable("CITY_TWIN_API_BASE_URL")
    .orElse(providers.gradleProperty("backendBaseUrl"))
    .orElse(localProperties.getProperty("backend.baseUrl") ?: "")
    .get()
val escapedBackendUrl = configuredBackendUrl.replace("\\", "\\\\").replace("\"", "\\\"")
val configuredWebUrl = providers.environmentVariable("CITY_TWIN_WEB_APP_URL")
    .orElse(providers.gradleProperty("webAppUrl"))
    .orElse(localProperties.getProperty("web.frontendUrl") ?: "")
    .get()
val defaultWebUrl = "https://safevac-ui.vercel.app/?mode=app"
val resolvedWebUrl = configuredWebUrl.ifBlank { defaultWebUrl }
val escapedWebUrl = resolvedWebUrl.replace("\\", "\\\\").replace("\"", "\\\"")
val debugWebUrl = resolvedWebUrl.replace("\\", "\\\\").replace("\"", "\\\"")

android {
    namespace = "org.citytwin.mobile"
    compileSdk = 34

    defaultConfig {
        applicationId = "org.citytwin.mobile"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".workspace"
            buildConfigField("String", "BACKEND_BASE_URL", "\"$escapedBackendUrl\"")
            buildConfigField("String", "WEB_FRONTEND_URL", "\"$debugWebUrl\"")
            buildConfigField("boolean", "ALLOW_CLEARTEXT_HTTP", "true")
        }
        release {
            isMinifyEnabled = false
            buildConfigField("String", "BACKEND_BASE_URL", "\"\"")
            buildConfigField("String", "WEB_FRONTEND_URL", "\"$escapedWebUrl\"")
            buildConfigField("boolean", "ALLOW_CLEARTEXT_HTTP", "false")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.12.0")
    implementation("androidx.activity:activity-compose:1.8.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.6.1")
    implementation(platform("androidx.compose:compose-bom:2024.04.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("com.google.code.gson:gson:2.11.0")
    testImplementation("junit:junit:4.13.2")
    debugImplementation("androidx.compose.ui:ui-tooling")
}
