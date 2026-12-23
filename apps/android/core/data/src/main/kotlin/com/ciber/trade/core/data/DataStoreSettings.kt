package com.ciber.trade.core.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.repository.SettingsRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

val Context.settingsStore: DataStore<Preferences> by preferencesDataStore(name = "settings")

/** Choices about how the app looks. Nothing secret belongs here: this file is not encrypted. */
class DataStoreSettings(
    private val store: DataStore<Preferences>,
    private val defaults: AppSettings = AppSettings(),
) : SettingsRepository {
    override val settings: Flow<AppSettings> =
        store.data
            // A damaged file must not stop the app from opening; the choices go back to their defaults
            .catch { if (it is IOException) emit(emptyPreferences()) else throw it }
            .map { it.toSettings() }

    override suspend fun update(change: (AppSettings) -> AppSettings) {
        store.edit { saved ->
            val next = change(saved.toSettings())
            saved[THEME] = next.theme.name
            saved[REDUCE_MOTION] = next.reduceMotion
            saved[HIDE_BALANCE] = next.hideBalance
            saved[BUTTON_VOICE] = next.buttonVoice
            saved[WATCHLIST] = next.watchlist.instruments.joinToString(",") { it.value }
            saved[SERVER] = next.server?.origin.orEmpty()
        }
    }

    private fun Preferences.toSettings(): AppSettings =
        AppSettings(
            theme = ThemeChoice.entries.firstOrNull { it.name == this[THEME] } ?: defaults.theme,
            reduceMotion = this[REDUCE_MOTION] ?: defaults.reduceMotion,
            hideBalance = this[HIDE_BALANCE] ?: defaults.hideBalance,
            buttonVoice = this[BUTTON_VOICE] ?: defaults.buttonVoice,
            watchlist = this[WATCHLIST]?.let { text -> Watchlist(text.split(',').filter { it.isNotBlank() }.map(::InstrumentId)) } ?: defaults.watchlist,
            server = ServerAddress.orNull(this[SERVER]),
        )

    private companion object {
        val THEME = stringPreferencesKey("theme")
        val REDUCE_MOTION = booleanPreferencesKey("reduce_motion")
        val HIDE_BALANCE = booleanPreferencesKey("hide_balance")
        val BUTTON_VOICE = booleanPreferencesKey("button_voice")

        /** Instrument ids in the user's order, separated by commas. */
        val WATCHLIST = stringPreferencesKey("watchlist")
        val SERVER = stringPreferencesKey("server")
    }
}
