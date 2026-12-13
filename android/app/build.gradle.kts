import java.net.URI

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
}
val emergencyPin = providers.gradleProperty("emergencyPublicKeyB64").orElse("").get()
val emergencyKeyId = providers.gradleProperty("emergencySigningKeyId").orElse("").get()
require(emergencyPin.matches(Regex("[A-Za-z0-9+/=]{0,1024}")) && emergencyKeyId.matches(Regex("[A-Za-z0-9_-]{0,64}")))
val debugEndpoint = providers.gradleProperty("skyDebugBaseUrl").orElse("http://10.0.2.2:8000/api/v1/").get()
val parsedEndpoint = URI(debugEndpoint)
require(debugEndpoint in setOf("http://10.0.2.2:8000/api/v1/", "http://127.0.0.1:8001/api/v1/") || (parsedEndpoint.scheme == "https" && parsedEndpoint.host != null && parsedEndpoint.userInfo == null && parsedEndpoint.path == "/api/v1/" && parsedEndpoint.query == null && parsedEndpoint.fragment == null))
val embedTest = providers.gradleProperty("skyEmbedTestApproved").orElse("false").get() == "true"
val kakaoEnabled = providers.gradleProperty("skyKakaoMapApproved").orElse("false").get() == "true"
val kakaoNativeKey = providers.gradleProperty("skyKakaoNativeKey").orElse("").get()
require(!kakaoEnabled || kakaoNativeKey.matches(Regex("[A-Za-z0-9]{16,128}"))) { "Approved Kakao native app key required; never use a REST/admin key." }
android {
    namespace = "kr.skylibrary.app"
    compileSdk = 35
    defaultConfig {
        applicationId = "kr.skylibrary.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 15
        versionName = "0.0.15-dev"
        buildConfigField("String", "EMERGENCY_PIN", "\"$emergencyPin\"")
        buildConfigField("String", "EMERGENCY_KEY_ID", "\"$emergencyKeyId\"")
        buildConfigField("String", "KAKAO_NATIVE_KEY", "\"${if (kakaoEnabled) kakaoNativeKey else ""}\"")
    }
    buildTypes {
        debug {
            applicationIdSuffix = ".dev"
            buildConfigField("Boolean", "EMBED_TEST_APPROVED", embedTest.toString())
            buildConfigField("String", "BASE_URL", "\"$debugEndpoint\"")
        }
        release {
            buildConfigField("Boolean", "EMBED_TEST_APPROVED", "false")
            // NO_GO: production endpoint and signed release remain disabled.
            buildConfigField("String", "BASE_URL", "\"\"")
        }
    }
    sourceSets.getByName("main").java.srcDir(if (kakaoEnabled) "src/kakao/java" else "src/noMap/java")
    buildFeatures { compose = true; buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
// Prevent an accidental release of a development shell.
androidComponents { beforeVariants(selector().withBuildType("release")) { it.enable = false } }
dependencies {
    if (kakaoEnabled) implementation("com.kakao.maps.open:android:2.15.2")
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    ksp("androidx.room:room-compiler:2.7.2")
    implementation("androidx.room:room-runtime:2.7.2")
    implementation("androidx.room:room-ktx:2.7.2")
    implementation("androidx.work:work-runtime-ktx:2.10.0")
    implementation("androidx.media3:media3-exoplayer:1.5.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.5.1")
    implementation("androidx.media3:media3-ui:1.5.1")
}
