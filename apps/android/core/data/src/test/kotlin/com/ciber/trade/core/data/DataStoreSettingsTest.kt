package com.ciber.trade.core.data

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.domain.model.Watchlist
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.IOException

@OptIn(ExperimentalCoroutinesApi::class)
class DataStoreSettingsTest {
    private class MemoryStore : DataStore<Preferences> {
        override val data = MutableStateFlow(emptyPreferences())

        override suspend fun updateData(transform: suspend (t: Preferences) -> Preferences): Preferences = transform(data.value).also { data.value = it }
    }

    private val watchlist = Watchlist(listOf(InstrumentId("ETHUSDT"), InstrumentId("EURUSD")))
    private val defaults = AppSettings(watchlist = watchlist)
    private val store = MemoryStore()
    private val settings = DataStoreSettings(store, defaults)

    @Test fun `starts with the defaults`() = runTest { assertEquals(defaults, settings.settings.first()) }

    @Test fun `keeps every choice and the order of the watchlist`() =
        runTest {
            val chosen = AppSettings(ThemeChoice.LIGHT, reduceMotion = true, hideBalance = true, buttonVoice = false, watchlist = Watchlist(watchlist.instruments.reversed()), server = ServerAddress.orNull("my.server"))
            settings.update { chosen }
            assertEquals(chosen, DataStoreSettings(store, defaults).settings.first())
        }

    @Test fun `a watchlist emptied by the user stays empty`() =
        runTest {
            settings.update { it.copy(watchlist = Watchlist(emptyList())) }
            assertEquals(emptyList<InstrumentId>(), settings.settings.first().watchlist.instruments)
        }

    @Test fun `disconnecting from the server is remembered`() =
        runTest {
            settings.update { it.copy(server = ServerAddress.orNull("my.server")) }
            settings.update { it.copy(server = null) }
            assertEquals(null, settings.settings.first().server)
        }

    @Test fun `an unknown theme name falls back to the default`() =
        runTest {
            store.edit { it[stringPreferencesKey("theme")] = "NEON" }
            assertEquals(ThemeChoice.SYSTEM, settings.settings.first().theme)
        }

    @Test fun `a damaged file does not stop the app`() =
        runTest {
            val broken =
                object : DataStore<Preferences> {
                    override val data: Flow<Preferences> = flow { throw IOException("damaged") }

                    override suspend fun updateData(transform: suspend (t: Preferences) -> Preferences): Preferences = throw IOException("damaged")
                }
            assertEquals(defaults, DataStoreSettings(broken, defaults).settings.first())
        }
}
