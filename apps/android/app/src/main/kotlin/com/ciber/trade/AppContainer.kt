package com.ciber.trade

import android.content.Context
import com.ciber.trade.core.data.DataStoreSettings
import com.ciber.trade.core.data.SourcedAnalysis
import com.ciber.trade.core.data.SourcedMarkets
import com.ciber.trade.core.data.SourcedPortfolio
import com.ciber.trade.core.data.settingsStore
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import com.ciber.trade.core.domain.repository.ServerGateway
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.network.HttpMarketApi
import com.ciber.trade.core.network.HttpServerGateway
import com.ciber.trade.core.network.ServerMarketRepository
import com.ciber.trade.core.network.UrlConnectionTransport
import com.ciber.trade.core.sample.SampleAnalysisRepository
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.sample.SampleMarketRepository
import com.ciber.trade.core.sample.SamplePortfolioRepository
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.map
import java.time.Instant

/**
 * Makes each shared object once and hands it to whoever needs it (ADR-013). This is the single place that decides where
 * data comes from: the server the user named, or the labelled samples.
 */
interface AppServices {
    val clock: Clock
    val settings: SettingsRepository
    val gateway: ServerGateway
    val markets: MarketRepository
    val portfolio: PortfolioRepository
    val analysis: AnalysisRepository
}

class AppContainer(
    context: Context,
) : AppServices {
    /** Lives as long as the app: the questions to the server are shared by all screens. */
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val transport = UrlConnectionTransport()

    override val clock = Clock { Instant.now() }
    override val settings =
        DataStoreSettings(context.applicationContext.settingsStore, AppSettings(watchlist = Watchlist(listOf(SampleData.eth.id, SampleData.eur.id, SampleData.gold.id))))
    override val gateway = HttpServerGateway(transport)

    private val server = settings.settings.map { it.server }
    override val markets = SourcedMarkets(server, SampleMarketRepository(clock)) { ServerMarketRepository(HttpMarketApi(it, transport), clock, scope) }
    override val portfolio = SourcedPortfolio(server, SamplePortfolioRepository(clock))
    override val analysis = SourcedAnalysis(server, SampleAnalysisRepository(clock))
}
