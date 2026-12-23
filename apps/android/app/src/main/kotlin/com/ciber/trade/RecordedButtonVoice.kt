package com.ciber.trade

import android.content.Context
import android.content.res.AssetManager
import android.media.AudioAttributes
import android.media.SoundPool
import android.view.accessibility.AccessibilityManager
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.ui.ButtonVoice
import com.ciber.trade.core.ui.VoiceCue

/**
 * Plays the recorded words in assets/voice/<language>/. They were made once with ElevenLabs and ship inside the app: no
 * internet, no key on the phone and no cost for a press. It is a system sound, so the phone's silent mode silences it.
 */
class RecordedButtonVoice(
    context: Context,
    language: AppLanguage,
) : ButtonVoice,
    AutoCloseable {
    private val accessibility = context.getSystemService(AccessibilityManager::class.java)

    // One stream: a new word cuts off the last one, so quick presses do not talk over each other
    private val pool =
        SoundPool
            .Builder()
            .setMaxStreams(1)
            .setAudioAttributes(
                AudioAttributes
                    .Builder()
                    .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build(),
            ).build()

    private val sounds: Map<VoiceCue, Int> =
        VoiceCue.entries.associateWith { cue -> context.assets.openFd("${folder(language)}/${cue.fileName}").use { pool.load(it, 1) } }

    override fun say(cue: VoiceCue) {
        // TalkBack already reads the button aloud
        if (accessibility.isTouchExplorationEnabled) return
        pool.play(sounds.getValue(cue), 1f, 1f, 1, 0, 1f)
    }

    override fun close() = pool.release()

    companion object {
        private fun folder(language: AppLanguage) = "voice/${language.tag}"

        /** Only a complete set counts: buttons that speak and buttons that stay silent side by side would look broken. */
        fun isRecorded(
            assets: AssetManager,
            language: AppLanguage,
        ): Boolean = assets.list(folder(language)).orEmpty().toSet().containsAll(VoiceCue.entries.map { it.fileName })
    }
}

@Composable
fun rememberButtonVoice(
    enabled: Boolean,
    language: AppLanguage,
): ButtonVoice {
    val context = LocalContext.current.applicationContext
    val voice = remember(enabled, language) { if (enabled) RecordedButtonVoice(context, language) else null }
    DisposableEffect(voice) { onDispose { voice?.close() } }
    return voice ?: ButtonVoice.Silent
}
