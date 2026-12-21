import com.android.build.api.dsl.KotlinMultiplatformAndroidLibraryTarget

plugins {
  kotlin("multiplatform") version "2.5.0"
  kotlin("plugin.compose") version "2.5.0"
  id("com.android.kotlin.multiplatform.library") version "9.6.0-rc01"
}

val stagedVersion = providers.gradleProperty("karCheckVersion").get()
val stagedRepo = providers.gradleProperty("karCheckRepo").get()

repositories {
  exclusiveContent {
    forRepository {
      maven {
        url = uri(stagedRepo)
        metadataSources { gradleMetadata() }
      }
    }
    filter { includeModuleByRegex("pl\\.mareklangiewicz", "uwidgets.*") }
  }
  google()
  mavenCentral()
}

kotlin {
  jvm()
  js { nodejs() }
  extensions.configure<KotlinMultiplatformAndroidLibraryTarget> {
    namespace = "pl.mareklangiewicz.karconsumer"
    minSdk { version = release(30) }
    compileSdk { version = release(37) { minorApiLevel = 2 } }
  }

  sourceSets.commonMain.dependencies {
    implementation("org.jetbrains.compose.runtime:runtime:1.13.0")
    implementation("org.jetbrains.compose.ui:ui:1.13.0")
    implementation("pl.mareklangiewicz:uwidgets-demo:$stagedVersion")
  }
}
