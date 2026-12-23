package com.ciber.trade.core.common

/** The languages CIBER TRADE ships. Android falls back to English for any other phone language. */
enum class AppLanguage(val tag: String) {
    UZBEK("uz"),
    RUSSIAN("ru"),
    ENGLISH("en"),
    ;

    companion object {
        /** Accepts full tags such as "uz-Latn-UZ". Returns null for a language the app does not ship. */
        fun fromTag(tag: String?): AppLanguage? {
            val code = tag?.trim()?.lowercase()?.substringBefore('-')?.substringBefore('_') ?: return null
            return entries.firstOrNull { it.tag == code }
        }
    }
}

/** A sentence the server or the sample data sends in all three languages. */
data class LocalizedText(
    val uz: String,
    val ru: String,
    val en: String,
) {
    operator fun get(language: AppLanguage): String =
        when (language) {
            AppLanguage.UZBEK -> uz
            AppLanguage.RUSSIAN -> ru
            AppLanguage.ENGLISH -> en
        }
}
