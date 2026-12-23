package com.ciber.trade.core.network

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URI

class HttpAnswer(
    val status: Int,
    val body: String,
)

/** Sends one GET. Throws [IOException] when there is no answer at all. */
fun interface HttpTransport {
    suspend fun get(url: String): HttpAnswer
}

/**
 * The HTTP client Android already has, so no library is added for a few small GET requests (ADR-017). Redirects are not
 * followed: the address the user typed is the only one that is ever asked.
 */
class UrlConnectionTransport(
    private val dispatcher: CoroutineDispatcher = Dispatchers.IO,
) : HttpTransport {
    override suspend fun get(url: String): HttpAnswer =
        withContext(dispatcher) {
            val connection = URI(url).toURL().openConnection() as HttpURLConnection
            try {
                connection.connectTimeout = CONNECT_MILLIS
                connection.readTimeout = READ_MILLIS
                connection.instanceFollowRedirects = false
                connection.useCaches = false
                connection.setRequestProperty("Accept", "application/json")
                val status = connection.responseCode
                val stream = if (status < FIRST_ERROR) connection.inputStream else connection.errorStream
                HttpAnswer(status, stream?.use { it.readAtMost(MAX_BYTES) }.orEmpty())
            } finally {
                connection.disconnect()
            }
        }

    /** A broken or hostile server must not be able to fill the phone's memory. */
    private fun InputStream.readAtMost(limit: Int): String {
        val buffer = ByteArray(CHUNK)
        val out = java.io.ByteArrayOutputStream()
        while (true) {
            val count = read(buffer)
            if (count < 0) return out.toString(Charsets.UTF_8.name())
            out.write(buffer, 0, count)
            if (out.size() > limit) throw IOException("The answer is larger than $limit bytes")
        }
    }

    private companion object {
        const val CONNECT_MILLIS = 8_000
        const val READ_MILLIS = 12_000
        const val FIRST_ERROR = 400
        const val CHUNK = 8_192
        const val MAX_BYTES = 4 * 1024 * 1024
    }
}
