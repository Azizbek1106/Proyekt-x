package com.ciber.trade.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.Banner
import com.ciber.trade.core.designsystem.component.ChoiceCard
import com.ciber.trade.core.designsystem.component.CiberCard
import com.ciber.trade.core.designsystem.component.CiberDivider
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.LinkRow
import com.ciber.trade.core.designsystem.component.SectionTitle
import com.ciber.trade.core.designsystem.component.SwitchRow
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.LocalButtonVoice
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.VoiceCue

class ProfileActions(
    val openServer: () -> Unit,
    val openLanguage: () -> Unit,
    val openAppearance: () -> Unit,
    val openAbout: () -> Unit,
)

@Composable
fun ProfileRoute(
    viewModel: SettingsViewModel,
    language: AppLanguage?,
    isVoiceRecorded: Boolean,
    actions: ProfileActions,
) {
    val settings by viewModel.state.collectAsStateWithLifecycle()
    ProfileScreen(settings, language, isVoiceRecorded, actions, viewModel::hideBalance, viewModel::buttonVoice)
}

/** @param isVoiceRecorded whether the words for the buttons exist in this language; without them there is no switch */
@Composable
fun ProfileScreen(
    settings: AppSettings,
    language: AppLanguage?,
    isVoiceRecorded: Boolean,
    actions: ProfileActions,
    onHideBalance: (Boolean) -> Unit,
    onButtonVoice: (Boolean) -> Unit,
) {
    val voice = LocalButtonVoice.current
    CiberScreen(title = stringResource(R.string.nav_profile), tag = "screen-profile") {
        // There is no sign-in yet, so there is no made-up user here either
        Banner(stringResource(R.string.profile_no_account_title), stringResource(R.string.profile_no_account_text), Tone.ACCENT, icon = CiberIcons.Profile)
        Column {
            LinkRow(
                title = stringResource(R.string.settings_server),
                onClick = actions.openServer,
                icon = CiberIcons.Link,
                value = settings.server?.host ?: stringResource(R.string.settings_server_none),
            )
            CiberDivider()
            LinkRow(
                title = stringResource(R.string.settings_language),
                onClick = actions.openLanguage,
                icon = CiberIcons.Globe,
                value = language?.ownName ?: stringResource(R.string.settings_language_system),
            )
            CiberDivider()
            LinkRow(
                title = stringResource(R.string.settings_appearance),
                onClick = actions.openAppearance,
                icon = CiberIcons.Moon,
                value = stringResource(settings.theme.label),
            )
            CiberDivider()
            SwitchRow(
                title = stringResource(R.string.settings_hide_balance),
                checked = settings.hideBalance,
                onCheckedChange = {
                    voice.say(if (it) VoiceCue.AMOUNTS_HIDDEN else VoiceCue.AMOUNTS_SHOWN)
                    onHideBalance(it)
                },
                icon = CiberIcons.Eye,
                subtitle = stringResource(R.string.settings_hide_balance_text),
            )
            if (isVoiceRecorded) {
                CiberDivider()
                SwitchRow(
                    title = stringResource(R.string.settings_button_voice),
                    checked = settings.buttonVoice,
                    onCheckedChange = onButtonVoice,
                    modifier = Modifier.testTag("button-voice"),
                    icon = CiberIcons.Sound,
                    subtitle = stringResource(R.string.settings_button_voice_text),
                )
            }
            CiberDivider()
            LinkRow(title = stringResource(R.string.settings_about), onClick = actions.openAbout, icon = CiberIcons.Info)
        }
        SafetyRules()
    }
}

@Composable
private fun SafetyRules() {
    CiberCard {
        SectionTitle(stringResource(R.string.safety_title))
        for (rule in listOf(R.string.safety_no_live, R.string.safety_no_orders, R.string.safety_labels)) {
            Row(horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
                Icon(CiberIcons.Shield, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconMedium), tint = CiberTheme.colors.positive)
                CiberText(stringResource(rule), color = CiberTheme.colors.textSecondary)
            }
        }
    }
}

/** [language] is null while the app follows the phone. */
@Composable
fun LanguageScreen(
    language: AppLanguage?,
    onLanguage: (AppLanguage?) -> Unit,
    onBack: () -> Unit,
) {
    CiberScreen(stringResource(R.string.settings_language), tag = "screen-language", onBack = onBack) {
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
            for (option in AppLanguage.entries) {
                ChoiceCard(option.ownName, selected = option == language, onSelect = { onLanguage(option) }, modifier = Modifier.testTag("language-${option.tag}"))
            }
            ChoiceCard(stringResource(R.string.settings_language_system), selected = language == null, onSelect = { onLanguage(null) })
        }
    }
}

@Composable
fun AppearanceRoute(
    viewModel: SettingsViewModel,
    onBack: () -> Unit,
) {
    val settings by viewModel.state.collectAsStateWithLifecycle()
    AppearanceScreen(settings, viewModel::chooseTheme, viewModel::reduceMotion, onBack)
}

@Composable
fun AppearanceScreen(
    settings: AppSettings,
    onTheme: (ThemeChoice) -> Unit,
    onReduceMotion: (Boolean) -> Unit,
    onBack: () -> Unit,
) {
    CiberScreen(stringResource(R.string.settings_appearance), tag = "screen-appearance", onBack = onBack) {
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
            for (theme in ThemeChoice.entries) {
                ChoiceCard(stringResource(theme.label), selected = theme == settings.theme, onSelect = { onTheme(theme) }, modifier = Modifier.testTag("theme-${theme.name}"))
            }
        }
        SwitchRow(
            title = stringResource(R.string.settings_reduce_motion),
            checked = settings.reduceMotion,
            onCheckedChange = onReduceMotion,
            subtitle = stringResource(R.string.settings_reduce_motion_text),
        )
    }
}

@Composable
fun AboutScreen(
    version: String,
    isVoiceRecorded: Boolean,
    onBack: () -> Unit,
) {
    CiberScreen(stringResource(R.string.settings_about), tag = "screen-about", onBack = onBack) {
        Row(horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.m), verticalAlignment = Alignment.CenterVertically) {
            Icon(CiberIcons.Mark, contentDescription = null, modifier = Modifier.size(56.dp), tint = CiberTheme.colors.accent)
            Column {
                SectionTitle("CIBER TRADE")
                CiberText(stringResource(R.string.about_version, version), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
            }
        }
        CiberText(stringResource(R.string.about_text))
        Banner(stringResource(R.string.about_not_advice), stringResource(R.string.disclaimer), Tone.WARNING, icon = CiberIcons.Alert)
        SectionTitle(stringResource(R.string.about_licences))
        CiberText(stringResource(R.string.about_licences_text), color = CiberTheme.colors.textSecondary)
        if (isVoiceRecorded) CiberText(stringResource(R.string.about_voice), color = CiberTheme.colors.textSecondary)
    }
}

/** Each language in its own words, so it can be found by somebody who does not read the current one. */
private val AppLanguage.ownName: String
    get() =
        when (this) {
            AppLanguage.UZBEK -> "Oʻzbekcha"
            AppLanguage.RUSSIAN -> "Русский"
            AppLanguage.ENGLISH -> "English"
        }

private val ThemeChoice.label: Int
    get() =
        when (this) {
            ThemeChoice.SYSTEM -> R.string.theme_system
            ThemeChoice.DARK -> R.string.theme_dark
            ThemeChoice.LIGHT -> R.string.theme_light
        }
