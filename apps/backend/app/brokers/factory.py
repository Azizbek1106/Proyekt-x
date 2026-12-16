"""Pick the broker adapter from settings.BROKER."""

from __future__ import annotations

from app.brokers.base import BrokerAdapter
from app.core.config import Settings
from app.market.base import Market
from app.market.simulator import MarketSimulator


def create_broker(s: Settings, sim: MarketSimulator | None = None) -> BrokerAdapter:
    if s.BROKER == "paper":
        from app.brokers.paper import PaperBroker

        market: Market
        if sim is not None:
            market = sim
        elif s.MARKET_DATA == "binance":
            from app.market.binance import binance_market

            market = binance_market(s.symbols, stream_url=s.MARKET_STREAM_URL, api_url=s.MARKET_API_URL)
        else:
            market = MarketSimulator(s.symbols, seed=s.SIM_SEED, speed=s.SIM_SPEED)
        return PaperBroker(market, s.PAPER_START_BALANCE, s.PAPER_LEVERAGE)
    if s.BROKER == "binance" and s.BINANCE_ADAPTER == "ws":
        from app.brokers.binance_spot import BinanceSpotBroker
        from app.market.binance import binance_market

        if s.DEMO_MODE and not s.BINANCE_TESTNET:
            raise RuntimeError("DEMO_MODE=true requires the exchange testnet — set BINANCE_TESTNET=true")
        return BinanceSpotBroker(
            s.BINANCE_API_KEY,
            s.BINANCE_API_SECRET,
            s.BINANCE_TESTNET,
            s.symbols,
            market=binance_market(
                s.symbols,
                testnet=s.BINANCE_TESTNET,
                stream_url=s.MARKET_STREAM_URL,
                api_url=s.MARKET_API_URL,
            ),
            api_url=s.BINANCE_WS_API_URL,
        )
    if s.BROKER in ("binance", "bybit"):
        from app.brokers.ccxt_adapter import CcxtSpotBroker

        key, secret, testnet = (
            (s.BINANCE_API_KEY, s.BINANCE_API_SECRET, s.BINANCE_TESTNET)
            if s.BROKER == "binance"
            else (s.BYBIT_API_KEY, s.BYBIT_API_SECRET, s.BYBIT_TESTNET)
        )
        if s.DEMO_MODE and not testnet:
            raise RuntimeError("DEMO_MODE=true requires the exchange testnet — set *_TESTNET=true")
        return CcxtSpotBroker(s.BROKER, key, secret, testnet, s.symbols)
    if s.BROKER == "mt5":
        from app.brokers.mt5 import MT5Broker

        return MT5Broker(s.MT5_LOGIN, s.MT5_PASSWORD, s.MT5_SERVER, s.symbols, s.MT5_MAGIC)
    raise ValueError(f"unknown broker {s.BROKER}")
