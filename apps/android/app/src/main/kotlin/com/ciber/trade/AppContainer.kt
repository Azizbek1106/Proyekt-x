package com.ciber.trade

import android.content.Context
import com.ciber.trade.core.data.DataStoreSettings
import com.ciber.trade.core.data.settingsStore
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.sample.SampleAnalysisRepository
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.sample.SampleMarketRepository
import com.ciber.trade.core.sample.SamplePortfolioRepository
import java.time.Instant

/**
 * Makes each shared object once and hands it to whoever needs it (ADR-012). This is the single place that decides where
 * data comes from: when the server is connected, the three sample repositories are replaced here and nowhere else.
 */
interface AppServices {
    val clock: Clock
    val settings: SettingsRepository
    val markets: MarketRepository
    val portfolio: PortfolioRepository
    val analysis: AnalysisRepository
}

class AppContainer(
    context: Context,
) : AppServices {
    override val clock = Clock { Instant.now() }
    override val settings =
        DataStoreSettings(context.applicationContext.settingsStore, AppSettings(watchlist = Watchlist(listOf(SampleData.eth.id, SampleData.eur.id, SampleData.gold.id))))
    override val markets = SampleMarketRepository(clock)
    override val portfolio = SamplePortfolioRepository(clock)
    override val analysis = SampleAnalysisRepository(clock)
}
