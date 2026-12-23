package com.ciber.trade.core.domain.model

import com.ciber.trade.core.domain.rule.PortfolioMath
import java.math.BigDecimal
import java.time.Instant

/** Which money an account or a trade belongs to. Results of different kinds are never added together. */
enum class AccountKind { SAMPLE, PAPER, LIVE }

data class Position(
    val id: String,
    val instrument: MarketInstrument,
    val side: TradeSide,
    val volume: BigDecimal,
    val entryPrice: BigDecimal,
    /** Null when no current price is known. The result is then unknown too, not zero. */
    val currentPrice: BigDecimal?,
    val stopLoss: BigDecimal,
    val takeProfit: BigDecimal?,
    val openedAt: Instant,
    val currency: String,
) {
    init {
        require(volume.signum() > 0) { "A position needs a volume" }
    }

    val result: Money? get() = currentPrice?.let { PortfolioMath.result(this, it) }
    val moneyAtRisk: Money get() = PortfolioMath.moneyAtRisk(this)
}

data class Portfolio(
    val kind: AccountKind,
    /** Cash after closed trades, without open positions. */
    val balance: Money,
    val dayStartEquity: Money,
    val positions: List<Position>,
    /** Equity over the day for the line, oldest first. */
    val performance: List<BigDecimal>,
    val updatedAt: Instant,
) {
    /** Null when the price of at least one position is unknown. */
    val openResult: Money? get() = PortfolioMath.openResult(this)
    val equity: Money? get() = openResult?.let { balance + it }
    val dayResult: Money? get() = equity?.let { it - dayStartEquity }
    val openRisk: Money get() = positions.fold(Money.zero(balance.currency)) { sum, p -> sum + p.moneyAtRisk }
}

enum class OrderStatus { DRAFT, SENT, FILLED, REJECTED, CANCELLED }

data class Order(
    val id: String,
    val kind: AccountKind,
    val instrument: InstrumentId,
    val side: TradeSide,
    val volume: BigDecimal,
    val stopLoss: BigDecimal,
    val takeProfit: BigDecimal?,
    val status: OrderStatus,
    val createdAt: Instant,
    /** Links every record about this order, on the phone and on the server. */
    val correlationId: String,
)

data class Trade(
    val id: String,
    val kind: AccountKind,
    val instrument: InstrumentId,
    val side: TradeSide,
    val volume: BigDecimal,
    val entryPrice: BigDecimal,
    val exitPrice: BigDecimal,
    val result: Money,
    val commission: Money,
    val openedAt: Instant,
    val closedAt: Instant,
)

enum class ConnectionState { CONNECTED, CONNECTING, DISCONNECTED, NOT_CONFIGURED }

data class BrokerConnection(
    val name: String,
    val kind: AccountKind,
    val state: ConnectionState,
    val checkedAt: Instant?,
    /** Must be false. A key that can withdraw money is refused. */
    val canWithdraw: Boolean = false,
)

enum class AutopilotMode { OFF, SIGNAL_ONLY, ASSISTED, PAPER, LIVE }
