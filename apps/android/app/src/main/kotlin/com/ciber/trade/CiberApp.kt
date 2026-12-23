package com.ciber.trade

import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavController
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberMotion
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.CiberNavigationBar
import com.ciber.trade.core.designsystem.component.NavigationItem
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.ui.LocalAppLanguage
import com.ciber.trade.core.ui.LocalButtonVoice
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.VoiceCue
import com.ciber.trade.feature.home.HomeActions
import com.ciber.trade.feature.home.HomeRoute
import com.ciber.trade.feature.home.HomeViewModel
import com.ciber.trade.feature.intelligence.IntelligenceRoute
import com.ciber.trade.feature.intelligence.IntelligenceViewModel
import com.ciber.trade.feature.markets.AssetRoute
import com.ciber.trade.feature.markets.AssetViewModel
import com.ciber.trade.feature.markets.MarketsRoute
import com.ciber.trade.feature.markets.MarketsViewModel
import com.ciber.trade.feature.portfolio.PortfolioRoute
import com.ciber.trade.feature.portfolio.PortfolioViewModel
import com.ciber.trade.feature.settings.AboutScreen
import com.ciber.trade.feature.settings.AppearanceRoute
import com.ciber.trade.feature.settings.LanguageScreen
import com.ciber.trade.feature.settings.ProfileActions
import com.ciber.trade.feature.settings.ProfileRoute
import com.ciber.trade.feature.settings.ServerRoute
import com.ciber.trade.feature.settings.ServerViewModel
import com.ciber.trade.feature.settings.SettingsViewModel

/** Route names of the Figma handoff table. */
object Routes {
    const val HOME = "home"
    const val MARKETS = "markets"
    const val AI = "ai"
    const val PORTFOLIO = "portfolio"
    const val PROFILE = "profile"
    const val ASSET = "asset/{symbol}"
    const val SERVER = "settings/server"
    const val LANGUAGE = "settings/language"
    const val APPEARANCE = "settings/appearance"
    const val ABOUT = "about"

    val sections = listOf(HOME, MARKETS, AI, PORTFOLIO, PROFILE)

    fun asset(id: InstrumentId): String = "asset/${id.value}"
}

@Composable
fun CiberApp(
    services: AppServices,
    language: AppLanguage?,
    buttonVoice: Boolean,
    onLanguage: (AppLanguage?) -> Unit,
) {
    val navigation = rememberNavController()
    val entry by navigation.currentBackStackEntryAsState()
    val route = entry?.destination?.route ?: Routes.HOME
    // The language of the texts that are really shown, also when the app follows the phone
    val shown = AppLanguage.fromTag(LocalConfiguration.current.locales[0].language) ?: AppLanguage.ENGLISH
    val assets = LocalContext.current.assets
    val isVoiceRecorded = remember(shown) { RecordedButtonVoice.isRecorded(assets, shown) }
    val voice = rememberButtonVoice(enabled = buttonVoice && isVoiceRecorded, language = shown)
    CompositionLocalProvider(LocalAppLanguage provides shown, LocalButtonVoice provides voice) {
        val isSection = route in Routes.sections
        Column(
            Modifier
                .fillMaxSize()
                .background(CiberTheme.colors.background)
                // The camera cutout and the side buttons in landscape, and the keyboard
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))
                .imePadding(),
        ) {
            Screens(navigation, services, Choices(language, onLanguage, isVoiceRecorded), if (isSection) Modifier.weight(1f) else Modifier.weight(1f).navigationBarsPadding())
            if (isSection) {
                CiberNavigationBar(sections(), route, onSelect = {
                    voice.say(cueOf(it))
                    navigation.openSection(it)
                })
            }
        }
    }
}

@Composable
private fun sections(): List<NavigationItem> =
    listOf(
        NavigationItem(Routes.HOME, stringResource(R.string.nav_home), CiberIcons.Home),
        NavigationItem(Routes.MARKETS, stringResource(R.string.nav_markets), CiberIcons.Markets),
        NavigationItem(Routes.AI, stringResource(R.string.nav_ai), CiberIcons.Ai),
        NavigationItem(Routes.PORTFOLIO, stringResource(R.string.nav_portfolio), CiberIcons.Portfolio),
        NavigationItem(Routes.PROFILE, stringResource(R.string.nav_profile), CiberIcons.Profile),
    )

private fun cueOf(section: String): VoiceCue =
    when (section) {
        Routes.MARKETS -> VoiceCue.MARKETS
        Routes.AI -> VoiceCue.AI
        Routes.PORTFOLIO -> VoiceCue.PORTFOLIO
        Routes.PROFILE -> VoiceCue.PROFILE
        else -> VoiceCue.HOME
    }

/** What the settings pages need to know about language and voice. [language] is null while the app follows the phone. */
private class Choices(
    val language: AppLanguage?,
    val onLanguage: (AppLanguage?) -> Unit,
    val isVoiceRecorded: Boolean,
)

/** Back from any section leads to Home and then out of the app; each section keeps its place. */
private fun NavController.openSection(route: String) =
    navigate(route) {
        popUpTo(graph.findStartDestination().id) { saveState = true }
        launchSingleTop = true
        restoreState = true
    }

@Composable
private fun Screens(
    navigation: NavHostController,
    services: AppServices,
    choices: Choices,
    modifier: Modifier,
) {
    val motion = CiberTheme.motion
    val back: () -> Unit = { navigation.popBackStack() }
    // Which market the AI section should open with, set by the card the user tapped
    var asked by rememberSaveable { mutableStateOf<String?>(null) }
    val openAnalysis: (InstrumentId) -> Unit = {
        asked = it.value
        navigation.openSection(Routes.AI)
    }
    NavHost(
        navController = navigation,
        startDestination = Routes.HOME,
        modifier = modifier,
        enterTransition = { if (targetState.destination.route in Routes.sections) motion.fadeInQuick() else motion.slideIn() },
        exitTransition = { motion.fadeOutQuick() },
        popEnterTransition = { motion.fadeInQuick() },
        popExitTransition = { if (initialState.destination.route in Routes.sections) motion.fadeOutQuick() else motion.slideOut() },
    ) {
        mainSections(navigation, services, choices, openAnalysis)
        composable(Routes.AI) {
            val viewModel = viewModel { IntelligenceViewModel(services.analysis, services.markets) }
            LaunchedEffect(asked) {
                asked?.let { viewModel.select(InstrumentId(it)) }
                asked = null
            }
            IntelligenceRoute(viewModel)
        }
        composable(Routes.ASSET) { entry ->
            val id = InstrumentId(entry.arguments?.getString("symbol").orEmpty().filter { it.isLetterOrDigit() }.ifEmpty { "UNKNOWN" })
            AssetRoute(
                viewModel = viewModel { AssetViewModel(id, services.markets, services.analysis, services.settings, services.clock) },
                onBack = back,
                openAnalysis = { openAnalysis(id) },
            )
        }
        composable(Routes.SERVER) { ServerRoute(viewModel { ServerViewModel(services.gateway, services.settings) }, back) }
        composable(Routes.LANGUAGE) { LanguageScreen(choices.language, choices.onLanguage, back) }
        composable(Routes.APPEARANCE) { AppearanceRoute(viewModel { SettingsViewModel(services.settings) }, back) }
        composable(Routes.ABOUT) { AboutScreen(BuildConfig.VERSION_NAME, choices.isVoiceRecorded, back) }
    }
}

private fun NavGraphBuilder.mainSections(
    navigation: NavController,
    services: AppServices,
    choices: Choices,
    openAnalysis: (InstrumentId) -> Unit,
) {
    val openMarket: (InstrumentId) -> Unit = { navigation.navigate(Routes.asset(it)) }
    composable(Routes.HOME) {
        HomeRoute(
            viewModel = viewModel { HomeViewModel(services.markets, services.portfolio, services.analysis, services.settings, services.clock) },
            actions = HomeActions(openMarket, openMarkets = { navigation.openSection(Routes.MARKETS) }, openAnalysis = openAnalysis),
        )
    }
    composable(Routes.MARKETS) { MarketsRoute(viewModel { MarketsViewModel(services.markets, services.settings, services.clock) }, openMarket) }
    composable(Routes.PORTFOLIO) { PortfolioRoute(viewModel { PortfolioViewModel(services.portfolio, services.settings) }) }
    composable(Routes.PROFILE) {
        ProfileRoute(
            viewModel = viewModel { SettingsViewModel(services.settings) },
            language = choices.language,
            isVoiceRecorded = choices.isVoiceRecorded,
            actions =
                ProfileActions(
                    openServer = { navigation.navigate(Routes.SERVER) },
                    openLanguage = { navigation.navigate(Routes.LANGUAGE) },
                    openAppearance = { navigation.navigate(Routes.APPEARANCE) },
                    openAbout = { navigation.navigate(Routes.ABOUT) },
                ),
        )
    }
}

private fun CiberMotion.fadeInQuick(): EnterTransition = if (reduced) EnterTransition.None else fadeIn(tween(quick))

private fun CiberMotion.fadeOutQuick(): ExitTransition = if (reduced) ExitTransition.None else fadeOut(tween(quick))

private fun CiberMotion.slideIn(): EnterTransition = if (reduced) EnterTransition.None else slideInHorizontally(tween(screen)) { it / 4 } + fadeIn(tween(screen))

private fun CiberMotion.slideOut(): ExitTransition = if (reduced) ExitTransition.None else slideOutHorizontally(tween(screen)) { it / 4 } + fadeOut(tween(screen))
