package com.ciber.trade.core.network

import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.ServerCheck
import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.net.InetSocketAddress

/** The real HTTP client against a small real HTTP server on this computer. */
class HttpMarketApiTest {
    private class Reply(
        val status: Int,
        val body: String,
        val location: String? = null,
    )

    private lateinit var server: HttpServer
    private val asked = mutableListOf<String>()
    private var reply = Reply(200, "{}")

    @Before fun start() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { exchange ->
            asked += exchange.requestURI.toString()
            reply.location?.let { exchange.responseHeaders.add("Location", it) }
            val bytes = reply.body.toByteArray()
            exchange.sendResponseHeaders(reply.status, bytes.size.toLong())
            exchange.responseBody.use { it.write(bytes) }
        }
        server.start()
    }

    @After fun stop() = server.stop(0)

    private val address get() = ServerAddress.orNull("http://127.0.0.1:${server.address.port}")!!
    private val api get() = HttpMarketApi(address, UrlConnectionTransport())

    private val source = """{"source":"binance","simulated":false,"connected":true,"fresh":true}"""

    @Test fun `asks the right path and reads the answer`() =
        runBlocking {
            reply = Reply(200, source)
            assertEquals(ApiResult.Success(MarketSourceDto("binance", simulated = false, connected = true, fresh = true)), api.source())
            reply = Reply(200, """{"symbol":"BTCUSDT","tf":"1h","candles":[]}""")
            api.candles("BTCUSDT", "1h", 120)
            assertEquals(listOf("/api/v1/market/source", "/api/v1/market/candles?symbol=BTCUSDT&tf=1h&limit=120"), asked)
        }

    @Test fun `every kind of trouble has its own reason`() =
        runBlocking {
            reply = Reply(500, """{"detail":{"code":"internal_error","params":{}}}""")
            assertEquals(ApiResult.Failure(FailureReason.SERVER, "internal_error"), api.source())
            reply = Reply(200, "<html>another site</html>")
            assertEquals(ApiResult.Failure(FailureReason.SERVER, "unreadable_answer"), api.source())
            reply = Reply(404, "not found")
            assertEquals(FailureReason.UNKNOWN, (api.source() as ApiResult.Failure).reason)
            val gone = api
            server.stop(0)
            assertEquals(FailureReason.OFFLINE, (gone.source() as ApiResult.Failure).reason)
        }

    @Test fun `a redirect is not followed`() =
        runBlocking {
            reply = Reply(302, "", location = "/elsewhere")
            assertTrue(api.source() is ApiResult.Failure)
            assertEquals(listOf("/api/v1/market/source"), asked)
        }

    @Test fun `an endless answer is cut off`() =
        runBlocking {
            reply = Reply(200, "x".repeat(5 * 1024 * 1024))
            assertEquals(FailureReason.OFFLINE, (api.source() as ApiResult.Failure).reason)
        }

    @Test fun `a symbol cannot change the question`() {
        assertThrows(IllegalArgumentException::class.java) { runBlocking { api.candles("BTC&limit=1", "1h", 10) } }
    }

    @Test fun `the check says whether the prices are real`() =
        runBlocking {
            reply = Reply(200, source)
            val gateway = HttpServerGateway(UrlConnectionTransport())
            assertEquals(SourceKind.LIVE, (gateway.check(address) as ServerCheck.Reachable).source.kind)
            reply = Reply(200, source.replace("binance", "simulator").replace("\"simulated\":false", "\"simulated\":true"))
            assertEquals(SourceKind.SIMULATED, (gateway.check(address) as ServerCheck.Reachable).source.kind)
        }
}
