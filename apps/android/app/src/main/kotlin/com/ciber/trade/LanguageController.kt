package com.ciber.trade

import android.app.Activity
import android.app.LocaleManager
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import com.ciber.trade.core.common.AppLanguage
import java.util.Locale

/**
 * The language of this app only. From Android 13 the system keeps it (Settings, App languages) and restarts the screen
 * by itself. On Android 10 to 12 it is kept here and applied before the activity starts.
 */
class LanguageController(
    private val app: Context,
) {
    fun current(): AppLanguage? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            AppLanguage.fromTag(app.getSystemService(LocaleManager::class.java).applicationLocales.toLanguageTags().substringBefore(','))
        } else {
            AppLanguage.fromTag(saved(app).getString(KEY, null))
        }

    /** null follows the phone. */
    fun set(
        language: AppLanguage?,
        activity: Activity,
    ) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            app.getSystemService(LocaleManager::class.java).applicationLocales =
                if (language == null) LocaleList.getEmptyLocaleList() else LocaleList.forLanguageTags(language.tag)
        } else {
            saved(app).edit().putString(KEY, language?.tag).apply()
            activity.recreate()
        }
    }

    companion object {
        private const val KEY = "language"

        private fun saved(context: Context) = context.getSharedPreferences("language", Context.MODE_PRIVATE)

        fun wrap(base: Context): Context {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) return base
            val language = AppLanguage.fromTag(saved(base).getString(KEY, null)) ?: return base
            val configuration = Configuration(base.resources.configuration)
            configuration.setLocales(LocaleList(Locale.forLanguageTag(language.tag)))
            return base.createConfigurationContext(configuration)
        }
    }
}
