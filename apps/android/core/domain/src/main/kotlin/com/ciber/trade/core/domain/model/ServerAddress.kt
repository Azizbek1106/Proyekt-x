package com.ciber.trade.core.domain.model

import java.net.URI
import java.net.URISyntaxException

/**
 * The address of the user's own server: scheme, host and port, nothing else. Only https, because everything the app will
 * ever send there (later: a password) must be unreadable on the way. The one exception is this same device, for tests.
 */
class ServerAddress private constructor(
    val origin: String,
) {
    /** What people recognise it by: "1-2-3-4.sslip.io" */
    val host: String get() = origin.substringAfter("://")

    override fun equals(other: Any?): Boolean = other is ServerAddress && origin == other.origin

    override fun hashCode(): Int = origin.hashCode()

    override fun toString(): String = origin

    sealed interface Parsed {
        data class Valid(
            val address: ServerAddress,
        ) : Parsed

        /** It is an address, but anybody on the way could read what is sent there. */
        data object NotSecure : Parsed

        data object NotAnAddress : Parsed
    }

    companion object {
        private val SCHEME = Regex("^[a-zA-Z][a-zA-Z0-9+.-]*://")
        private val HOST = Regex("([a-z0-9]([a-z0-9-]*[a-z0-9])?\\.)*[a-z0-9]([a-z0-9-]*[a-z0-9])?")
        private val THIS_DEVICE = setOf("localhost", "127.0.0.1")
        private const val MAX_PORT = 65_535

        /** Takes what people type: "my.server", " https://my.server/ ", "https://my.server/api/v1". */
        fun parse(text: String): Parsed {
            val typed = text.trim()
            if (typed.isEmpty() || typed.any { it.isWhitespace() }) return Parsed.NotAnAddress
            val uri =
                try {
                    URI(if (SCHEME.containsMatchIn(typed)) typed else "https://$typed")
                } catch (e: URISyntaxException) {
                    return Parsed.NotAnAddress
                }
            val scheme = uri.scheme.lowercase()
            val host = uri.host?.lowercase()
            val isAddress = host != null && HOST.matches(host) && uri.rawUserInfo == null && (uri.port == -1 || uri.port in 1..MAX_PORT)
            return when {
                !isAddress || scheme !in setOf("http", "https") -> Parsed.NotAnAddress
                scheme == "http" && host !in THIS_DEVICE -> Parsed.NotSecure
                else -> Parsed.Valid(ServerAddress(scheme + "://" + host + if (uri.port == -1) "" else ":${uri.port}"))
            }
        }

        fun orNull(text: String?): ServerAddress? = (text?.let(::parse) as? Parsed.Valid)?.address
    }
}
