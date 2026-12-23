package com.ciber.trade.feature.settings

import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SettingsViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val settings = InMemorySettings()

    @Test fun `each choice changes only itself`() =
        runScreenTest({ SettingsViewModel(settings) }, { it.state }) { model ->
            model.chooseTheme(ThemeChoice.LIGHT)
            model.reduceMotion(true)
            model.hideBalance(true)
            model.buttonVoice(false)
            runCurrent()
            assertEquals(AppSettings(ThemeChoice.LIGHT, reduceMotion = true, hideBalance = true, buttonVoice = false), settings.settings.value)
            assertEquals(settings.settings.value, model.state.value)
        }
}
