"""Render machine-readable `Reason`s into Uzbek (Latin), Russian and English sentences."""

from __future__ import annotations

from typing import Any

from app.domain.types import Reason

LANGS = ("uz", "ru", "en")

TEMPLATES: dict[str, dict[str, str]] = {
    "htf_aligned": {
        "uz": "Katta taymfreym trendi bilan mos ({bias}).",
        "ru": "Совпадает с трендом старшего таймфрейма ({bias}).",
        "en": "Aligned with the higher-timeframe trend ({bias}).",
    },
    "htf_against": {
        "uz": "Diqqat: katta taymfreym trendiga qarshi ({bias}).",
        "ru": "Внимание: против тренда старшего таймфрейма ({bias}).",
        "en": "Caution: against the higher-timeframe trend ({bias}).",
    },
    "regime": {
        "uz": "Bozor holati: {regime}.",
        "ru": "Режим рынка: {regime}.",
        "en": "Market regime: {regime}.",
    },
    "regime_mismatch": {
        "uz": "Strategiya bu bozor holatiga to'liq mos emas ({regime}).",
        "ru": "Стратегия не идеально подходит для текущего режима ({regime}).",
        "en": "Strategy is not ideal for the current regime ({regime}).",
    },
    "trend_pullback": {
        "uz": "Narx trend ichida EMA{ema} ga ({price}) qaytib, undan qaytdi.",
        "ru": "Цена откатила к EMA{ema} ({price}) внутри тренда и оттолкнулась.",
        "en": "Price pulled back to EMA{ema} ({price}) within the trend and bounced.",
    },
    "breakout": {
        "uz": "{level} darajasi yorib o'tildi, hajm o'rtachadan {ratio}× yuqori.",
        "ru": "Пробит уровень {level}, объём в {ratio}× выше среднего.",
        "en": "Level {level} broken on {ratio}× average volume.",
    },
    "retest": {
        "uz": "Yorilgan daraja ({level}) qayta sinovdan o'tdi va ushlab qoldi.",
        "ru": "Пробитый уровень ({level}) ретестирован и удержан.",
        "en": "Broken level ({level}) was retested and held.",
    },
    "range_reversion": {
        "uz": "Narx Bollinger chegarasidan ({band}) diapazon ichiga qaytdi.",
        "ru": "Цена вернулась в диапазон от границы Боллинджера ({band}).",
        "en": "Price re-entered the range from the Bollinger band ({band}).",
    },
    "liquidity_sweep": {
        "uz": "{level} ostidagi/ustidagi likvidlik yig'ib olindi (sweep).",
        "ru": "Снята ликвидность за уровнем {level} (sweep).",
        "en": "Liquidity beyond {level} was swept.",
    },
    "choch": {
        "uz": "Xarakter o'zgarishi (CHoCH): {level} darajasidan yopilish.",
        "ru": "Смена характера (CHoCH): закрытие за {level}.",
        "en": "Change of character (CHoCH): close beyond {level}.",
    },
    "bos": {
        "uz": "Struktura buzilishi (BOS) trend yo'nalishida: {level}.",
        "ru": "Слом структуры (BOS) по тренду: {level}.",
        "en": "Break of structure (BOS) with the trend: {level}.",
    },
    "zone_retest": {
        "uz": "{zone} zonasi ({bottom} – {top}) qayta sinovdan o'tdi.",
        "ru": "Ретест зоны {zone} ({bottom} – {top}).",
        "en": "Retest of {zone} zone ({bottom} – {top}).",
    },
    "rsi": {
        "uz": "RSI = {value} — impuls yo'nalishni qo'llab-quvvatlaydi.",
        "ru": "RSI = {value} — импульс поддерживает направление.",
        "en": "RSI = {value} — momentum supports the direction.",
    },
    "rsi_extreme": {
        "uz": "RSI = {value} — haddan tashqari hudud.",
        "ru": "RSI = {value} — зона перекупленности/перепроданности.",
        "en": "RSI = {value} — extreme zone.",
    },
    "divergence": {
        "uz": "RSI divergensiyasi ({direction}).",
        "ru": "Дивергенция RSI ({direction}).",
        "en": "RSI divergence ({direction}).",
    },
    "macd_confirms": {
        "uz": "MACD gistogrammasi yo'nalishni tasdiqlaydi.",
        "ru": "Гистограмма MACD подтверждает направление.",
        "en": "MACD histogram confirms the direction.",
    },
    "volume_confirms": {
        "uz": "Hajm o'rtachadan {ratio}× yuqori.",
        "ru": "Объём в {ratio}× выше среднего.",
        "en": "Volume is {ratio}× the average.",
    },
    "candle_pattern": {
        "uz": "Sham patterni: {name}.",
        "ru": "Свечной паттерн: {name}.",
        "en": "Candle pattern: {name}.",
    },
    "level_confluence": {
        "uz": "Kuchli daraja yaqinida: {price} ({touches} marta tegilgan).",
        "ru": "Рядом сильный уровень: {price} ({touches} касаний).",
        "en": "Near a strong level: {price} ({touches} touches).",
    },
    "opposing_level": {
        "uz": "Diqqat: maqsad yo'lida qarshi daraja bor ({price}).",
        "ru": "Внимание: на пути к цели встречный уровень ({price}).",
        "en": "Caution: an opposing level ({price}) lies before the target.",
    },
    "sl_tp": {
        "uz": "Stop-loss {sl}, take-profit {tp}, risk/foyda nisbati 1:{rr}.",
        "ru": "Стоп-лосс {sl}, тейк-профит {tp}, риск/прибыль 1:{rr}.",
        "en": "Stop-loss {sl}, take-profit {tp}, risk/reward 1:{rr}.",
    },
    "premium_discount": {
        "uz": "Narx {zone} hududida.",
        "ru": "Цена в зоне {zone}.",
        "en": "Price is in the {zone} zone.",
    },
}

TERMS: dict[str, dict[str, str]] = {
    "bullish": {"uz": "o'suvchi", "ru": "бычий", "en": "bullish"},
    "bearish": {"uz": "pasayuvchi", "ru": "медвежий", "en": "bearish"},
    "neutral": {"uz": "neytral", "ru": "нейтральный", "en": "neutral"},
    "trending_up": {"uz": "o'suvchi trend", "ru": "восходящий тренд", "en": "uptrend"},
    "trending_down": {"uz": "pasayuvchi trend", "ru": "нисходящий тренд", "en": "downtrend"},
    "ranging": {"uz": "diapazon (flet)", "ru": "диапазон (флэт)", "en": "range"},
    "volatile": {"uz": "yuqori volatillik", "ru": "высокая волатильность", "en": "high volatility"},
    "premium": {"uz": "premium (qimmat)", "ru": "премиум (дорого)", "en": "premium"},
    "discount": {"uz": "diskont (arzon)", "ru": "дисконт (дёшево)", "en": "discount"},
    "upper": {"uz": "yuqori", "ru": "верхняя", "en": "upper"},
    "lower": {"uz": "pastki", "ru": "нижняя", "en": "lower"},
    "fvg": {
        "uz": "FVG (adolatli qiymat bo'shlig'i)",
        "ru": "FVG (разрыв справедливой стоимости)",
        "en": "FVG",
    },
    "order_block": {"uz": "Order Block", "ru": "ордер-блок", "en": "order block"},
    "doji": {"uz": "Doji", "ru": "Доджи", "en": "Doji"},
    "hammer": {"uz": "Bolg'a", "ru": "Молот", "en": "Hammer"},
    "shooting_star": {"uz": "Tushayotgan yulduz", "ru": "Падающая звезда", "en": "Shooting star"},
    "bullish_engulfing": {"uz": "O'suvchi yutish", "ru": "Бычье поглощение", "en": "Bullish engulfing"},
    "bearish_engulfing": {"uz": "Pasayuvchi yutish", "ru": "Медвежье поглощение", "en": "Bearish engulfing"},
    "pin_bar": {"uz": "Pin bar", "ru": "Пин-бар", "en": "Pin bar"},
    "inside_bar": {"uz": "Ichki bar", "ru": "Внутренний бар", "en": "Inside bar"},
}


def term(key: str, lang: str) -> str:
    return TERMS.get(key, {}).get(lang, key)


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        a = abs(v)
        digits = 2 if a >= 100 else 4 if a >= 10 else 5
        return f"{v:.{digits}f}".rstrip("0").rstrip(".") if digits > 2 else f"{v:.2f}"
    return str(v)


def render(reason: Reason, lang: str) -> str:
    tpl = TEMPLATES.get(reason.key, {}).get(lang)
    if tpl is None:
        return reason.key
    params = {k: (term(v, lang) if isinstance(v, str) else _fmt(v)) for k, v in reason.params.items()}
    try:
        return tpl.format(**params)
    except (KeyError, IndexError):
        return tpl


def render_all(reasons: list[Reason]) -> dict[str, list[str]]:
    return {lang: [render(r, lang) for r in reasons] for lang in LANGS}
