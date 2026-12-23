package com.ciber.trade

import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.designsystem.CiberTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * Draws the real screens and saves them to build/outputs/screens, so they can be looked at without a phone. GitHub Actions
 * attaches the folder to each build. Nothing is compared: this only fails when a screen cannot be drawn.
 */
@RunWith(AndroidJUnit4::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "uz-w411dp-h891dp-xxhdpi")
class ScreenshotTest {
    @get:Rule val compose = createComposeRule()

    private val services = FakeServices()

    private fun open(dark: Boolean) {
        compose.mainClock.autoAdvance = false
        compose.setContent {
            CiberTheme(dark = dark, reduceMotion = true) { CiberApp(services, AppLanguage.UZBEK, buttonVoice = false, onLanguage = {}) }
        }
        compose.settle()
    }

    private fun save(name: String) {
        val picture = compose.onRoot().captureToImage().asAndroidBitmap()
        val folder = File("build/outputs/screens").apply { mkdirs() }
        File(folder, "$name.png").outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun walk(theme: String) {
        for (section in Routes.sections) {
            compose.onNodeWithTag("nav-$section").performClick()
            compose.settle()
            save("$theme-$section")
        }
        compose.onNodeWithTag("nav-markets").performClick()
        compose.settle()
        compose.onNodeWithTag("market-ETHUSDT").performClick()
        compose.settle()
        save("$theme-asset")
    }

    @Test fun dark() {
        open(dark = true)
        walk("dark")
    }

    @Test fun light() {
        open(dark = false)
        walk("light")
    }

    @Test fun server() {
        open(dark = true)
        compose.onNodeWithTag("nav-profile").performClick()
        compose.settle()
        compose.onNodeWithText("Server").performClick()
        compose.settle()
        save("dark-server")
    }

    @Test fun connected() {
        services.connect()
        open(dark = true)
        walk("connected")
    }

    @Test fun offline() {
        services.portfolio.portfolio.value = DataState.Failure(FailureReason.OFFLINE)
        open(dark = true)
        save("dark-offline")
    }

    @Test
    @Config(qualifiers = "ru-w360dp-h740dp-xhdpi", fontScale = 1.3f)
    fun smallPhoneLargeText() {
        open(dark = true)
        walk("small-large-text")
    }
}
