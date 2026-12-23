package com.ciber.trade

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.NOW
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** The whole app with stand-in data on a phone of ordinary size, driven the way a finger would. */
@RunWith(AndroidJUnit4::class)
@Config(qualifiers = "w411dp-h891dp-xxhdpi")
class CiberAppTest {
    @get:Rule val compose = createComposeRule()

    private val services = FakeServices()
    private var chosenLanguage: AppLanguage? = null

    /** The clock is moved by hand: the app's own second-by-second clock would otherwise keep the test busy for ever. */
    private fun open() {
        compose.mainClock.autoAdvance = false
        compose.setContent {
            CiberTheme(dark = true, reduceMotion = true) {
                CiberApp(services, language = null, buttonVoice = true, onLanguage = { chosenLanguage = it })
            }
        }
        settle()
    }

    private fun settle() = compose.settle()

    private fun tap(tag: String) {
        compose.onNodeWithTag(tag).performClick()
        settle()
    }

    @Test fun `opens on Home and says that the data is a sample`() {
        open()
        compose.onNodeWithTag("screen-home").assertIsDisplayed()
        compose.onNodeWithTag("sample").assertIsDisplayed()
        compose.onNodeWithTag("nav-home").assertIsSelected()
    }

    @Test fun `every section opens from the bar`() {
        open()
        for (section in Routes.sections.reversed()) {
            tap("nav-$section")
            compose.onNodeWithTag("screen-$section").assertIsDisplayed()
            compose.onNodeWithTag("nav-$section").assertIsSelected()
        }
    }

    @Test fun `a market is found, opened and added to the watchlist`() {
        open()
        tap("nav-markets")
        compose.onNodeWithTag("search").performTextInput("btcusdt")
        settle()
        tap("market-BTCUSDT")
        compose.onNodeWithTag("screen-asset").assertIsDisplayed()
        tap("watch")
        assertTrue(SampleData.btc.id in services.settings.settings.value.watchlist)
    }

    @Test fun `the analysis card opens the AI section on the same market`() {
        open()
        compose.onNodeWithTag("insight").performScrollTo().performClick()
        settle()
        compose.onNodeWithTag("screen-ai").assertIsDisplayed()
        compose.onNodeWithText("BTC/USDT").assertIsSelected()
    }

    @Test fun `a failure explains itself and tries again`() {
        services.portfolio.portfolio.value = DataState.Failure(FailureReason.OFFLINE)
        open()
        compose.onNodeWithTag("failure").assertIsDisplayed()
        compose.onNodeWithText("Try again").performClick()
        settle()
        assertEquals(1, services.portfolio.refreshes)
    }

    @Test fun `old data stays on screen when the connection is lost`() {
        services.portfolio.portfolio.value = DataState.Failure(FailureReason.OFFLINE, SampleData.portfolio(NOW))
        open()
        compose.onNodeWithText("No internet").assertIsDisplayed()
        compose.onNodeWithTag("equity").assertTextContains("10,248.60", substring = true)
    }

    @Test fun `loading shows grey blocks`() {
        services.portfolio.portfolio.value = DataState.Loading
        open()
        compose.onNodeWithTag("loading").assertIsDisplayed()
    }

    @Test fun `theme and language are chosen in the profile`() {
        open()
        tap("nav-profile")
        compose.onNodeWithText("Appearance").performClick()
        settle()
        tap("theme-LIGHT")
        assertEquals(ThemeChoice.LIGHT, services.settings.settings.value.theme)
    }

    @Test fun `a server that does not answer is not used`() {
        open()
        tap("nav-profile")
        compose.onNodeWithText("Server").performClick()
        settle()
        compose.onNodeWithTag("address").performTextInput("my.server")
        settle()
        tap("server-connect")
        compose.onNodeWithTag("server-problem").assertIsDisplayed()
        assertEquals(null, services.settings.settings.value.server)
    }

    @Test fun `with a server nothing is a sample any more`() {
        services.connect()
        open()
        compose.onNodeWithTag("simulated").assertIsDisplayed()
        for (section in Routes.sections) {
            tap("nav-$section")
            compose.onNodeWithTag("sample").assertDoesNotExist()
        }
        tap("nav-portfolio")
        compose.onNodeWithText("Your account is not connected yet").assertIsDisplayed()
    }

    @Test fun `the language page passes on the choice`() {
        open()
        tap("nav-profile")
        compose.onNodeWithText("Language").performClick()
        settle()
        tap("language-uz")
        assertEquals(AppLanguage.UZBEK, chosenLanguage)
    }
}
