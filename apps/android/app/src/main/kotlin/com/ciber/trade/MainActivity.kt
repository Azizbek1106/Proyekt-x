package com.ciber.trade

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.ThemeChoice

class MainActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(LanguageController.wrap(newBase))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.enableEdgeToEdge(window)
        val services = (application as CiberApplication).container
        val languages = LanguageController(applicationContext)
        setContent {
            val settings by services.settings.settings.collectAsStateWithLifecycle(initialValue = AppSettings())
            val dark =
                when (settings.theme) {
                    ThemeChoice.SYSTEM -> isSystemInDarkTheme()
                    ThemeChoice.DARK -> true
                    ThemeChoice.LIGHT -> false
                }
            // The clock and battery must stay readable when the app's theme differs from the phone's
            LaunchedEffect(dark) {
                WindowCompat.getInsetsController(window, window.decorView).run {
                    isAppearanceLightStatusBars = !dark
                    isAppearanceLightNavigationBars = !dark
                }
            }
            CiberTheme(dark = dark, reduceMotion = settings.reduceMotion) {
                CiberApp(services, languages.current(), settings.buttonVoice, onLanguage = { languages.set(it, this@MainActivity) })
            }
        }
    }
}
