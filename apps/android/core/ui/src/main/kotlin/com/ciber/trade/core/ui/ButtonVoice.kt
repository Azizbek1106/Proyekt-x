package com.ciber.trade.core.ui

import androidx.compose.runtime.staticCompositionLocalOf

/**
 * What a button can say. Every phrase only repeats what the user has just done. A verdict, a price or a trade is never
 * spoken: a voice would make them sound like advice.
 */
enum class VoiceCue {
    HOME,
    MARKETS,
    AI,
    PORTFOLIO,
    PROFILE,
    BACK,
    WATCH_ADDED,
    WATCH_REMOVED,
    REFRESHING,
    AMOUNTS_HIDDEN,
    AMOUNTS_SHOWN,
    VOICE_ON,
    ;

    /** The recording: assets/voice/uz/watch_added.ogg */
    val fileName: String get() = "${name.lowercase()}.ogg"
}

fun interface ButtonVoice {
    fun say(cue: VoiceCue)

    companion object {
        val Silent = ButtonVoice {}
    }
}

/** Silent unless the app provides a voice, so previews and tests make no sound. */
val LocalButtonVoice = staticCompositionLocalOf { ButtonVoice.Silent }
