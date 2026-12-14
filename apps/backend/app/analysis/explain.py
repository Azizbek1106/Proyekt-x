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
    "agent_trend_up": {
        "uz": "Narx EMA21 va EMA50 ustida — trend yuqoriga (ADX {adx}).",
        "ru": "Цена выше EMA21 и EMA50 — тренд вверх (ADX {adx}).",
        "en": "Price is above EMA21 and EMA50 — uptrend (ADX {adx}).",
    },
    "agent_trend_down": {
        "uz": "Narx EMA21 va EMA50 ostida — trend pastga (ADX {adx}).",
        "ru": "Цена ниже EMA21 и EMA50 — тренд вниз (ADX {adx}).",
        "en": "Price is below EMA21 and EMA50 — downtrend (ADX {adx}).",
    },
    "agent_trend_mixed": {
        "uz": "O'rtacha chiziqlar aralash — aniq trend yo'q (ADX {adx}).",
        "ru": "Скользящие средние смешаны — явного тренда нет (ADX {adx}).",
        "en": "Moving averages are mixed — no clear trend (ADX {adx}).",
    },
    "agent_htf": {
        "uz": "Katta taymfreym: {bias}.",
        "ru": "Старший таймфрейм: {bias}.",
        "en": "Higher timeframe: {bias}.",
    },
    "agent_choch": {
        "uz": "Bozor xarakteri o'zgardi (CHoCH): {direction}.",
        "ru": "Смена характера рынка (CHoCH): {direction}.",
        "en": "Change of character (CHoCH): {direction}.",
    },
    "agent_structure_bos": {
        "uz": "Struktura {direction}, oxirgi BOS buni tasdiqladi.",
        "ru": "Структура {direction}, последний BOS это подтвердил.",
        "en": "Structure is {direction}, confirmed by the last BOS.",
    },
    "agent_structure": {
        "uz": "Struktura: {direction} (cho'qqi va chuqurlar).",
        "ru": "Структура: {direction} (максимумы и минимумы).",
        "en": "Structure: {direction} (highs and lows).",
    },
    "agent_structure_range": {
        "uz": "Struktura diapazonda — yo'nalish yo'q.",
        "ru": "Структура в диапазоне — направления нет.",
        "en": "Structure is ranging — no direction.",
    },
    "agent_no_data": {
        "uz": "Ma'lumot yetarli emas.",
        "ru": "Недостаточно данных.",
        "en": "Not enough data.",
    },
    "agent_rsi_stretched": {
        "uz": "RSI {value} — haddan tashqari cho'zilgan, hozir kirish xavfli.",
        "ru": "RSI {value} — рынок перерастянут, входить сейчас рискованно.",
        "en": "RSI {value} — stretched, entering now is risky.",
    },
    "agent_rsi_bull": {
        "uz": "RSI {value} — xaridorlar kuchli.",
        "ru": "RSI {value} — покупатели сильнее.",
        "en": "RSI {value} — buyers are stronger.",
    },
    "agent_rsi_bear": {
        "uz": "RSI {value} — sotuvchilar kuchli.",
        "ru": "RSI {value} — продавцы сильнее.",
        "en": "RSI {value} — sellers are stronger.",
    },
    "agent_rsi_neutral": {
        "uz": "RSI {value} — neytral.",
        "ru": "RSI {value} — нейтрально.",
        "en": "RSI {value} — neutral.",
    },
    "agent_macd": {
        "uz": "MACD gistogrammasi: {direction}.",
        "ru": "Гистограмма MACD: {direction}.",
        "en": "MACD histogram: {direction}.",
    },
    "agent_stoch_up": {
        "uz": "Stochastic yuqoriga kesib o'tdi ({k}).",
        "ru": "Стохастик пересёк вверх ({k}).",
        "en": "Stochastic crossed up ({k}).",
    },
    "agent_stoch_down": {
        "uz": "Stochastic pastga kesib o'tdi ({k}).",
        "ru": "Стохастик пересёк вниз ({k}).",
        "en": "Stochastic crossed down ({k}).",
    },
    "agent_stoch_flat": {
        "uz": "Stochastic aniq signal bermayapti ({k}).",
        "ru": "Стохастик не даёт сигнала ({k}).",
        "en": "Stochastic gives no signal ({k}).",
    },
    "agent_no_divergence": {
        "uz": "RSI divergensiyasi yo'q.",
        "ru": "Дивергенции RSI нет.",
        "en": "No RSI divergence.",
    },
    "agent_reversion_off": {
        "uz": "Bozor holati: {regime} — diapazondan qaytish usuli bu yerda ishlamaydi.",
        "ru": "Режим: {regime} — возврат в диапазон здесь не работает.",
        "en": "Regime: {regime} — range reversion does not apply.",
    },
    "agent_reversion_mid": {
        "uz": "Narx diapazon o'rtasida — chegaradan qaytish yo'q.",
        "ru": "Цена в середине диапазона — отбоя от границы нет.",
        "en": "Price is mid-range — no bounce from a band.",
    },
    "agent_breakout_up": {
        "uz": "{level} darajasi yuqoriga yorildi, hajm {ratio}×.",
        "ru": "Уровень {level} пробит вверх, объём {ratio}×.",
        "en": "Level {level} broken upwards, volume {ratio}×.",
    },
    "agent_breakout_down": {
        "uz": "{level} darajasi pastga yorildi, hajm {ratio}×.",
        "ru": "Уровень {level} пробит вниз, объём {ratio}×.",
        "en": "Level {level} broken downwards, volume {ratio}×.",
    },
    "agent_inside_range": {
        "uz": "Narx so'nggi 20 sham diapazoni ichida.",
        "ru": "Цена внутри диапазона последних 20 свечей.",
        "en": "Price is inside the last 20-candle range.",
    },
    "agent_at_support": {
        "uz": "Narx {price} qo'llab-quvvatlash darajasi yonida ({touches} marta tegilgan).",
        "ru": "Цена у поддержки {price} ({touches} касаний).",
        "en": "Price is at support {price} ({touches} touches).",
    },
    "agent_at_resistance": {
        "uz": "Narx {price} qarshilik darajasi yonida ({touches} marta tegilgan).",
        "ru": "Цена у сопротивления {price} ({touches} касаний).",
        "en": "Price is at resistance {price} ({touches} touches).",
    },
    "agent_between_levels": {
        "uz": "Narx kuchli darajalardan uzoqda.",
        "ru": "Цена далеко от сильных уровней.",
        "en": "Price is away from strong levels.",
    },
    "agent_in_zone": {
        "uz": "Narx {direction} {zone} zonasi ichida.",
        "ru": "Цена внутри зоны {zone} ({direction}).",
        "en": "Price is inside a {direction} {zone}.",
    },
    "agent_no_zone": {
        "uz": "Faol SMC zonasi yo'q.",
        "ru": "Активных зон SMC нет.",
        "en": "No active SMC zone.",
    },
    "agent_chart_pattern": {
        "uz": "Grafik shakli tasdiqlandi: {name}.",
        "ru": "Фигура подтверждена: {name}.",
        "en": "Chart pattern confirmed: {name}.",
    },
    "agent_no_pattern": {
        "uz": "Tasdiqlovchi shakl yo'q.",
        "ru": "Подтверждающей фигуры нет.",
        "en": "No confirming pattern.",
    },
    "agent_obv": {
        "uz": "Hajm oqimi (OBV): {direction}, joriy hajm {ratio}×.",
        "ru": "Поток объёма (OBV): {direction}, текущий объём {ratio}×.",
        "en": "Volume flow (OBV): {direction}, current volume {ratio}×.",
    },
    "agent_above_vwap": {
        "uz": "Narx VWAP ({vwap}) ustida.",
        "ru": "Цена выше VWAP ({vwap}).",
        "en": "Price is above VWAP ({vwap}).",
    },
    "agent_below_vwap": {
        "uz": "Narx VWAP ({vwap}) ostida.",
        "ru": "Цена ниже VWAP ({vwap}).",
        "en": "Price is below VWAP ({vwap}).",
    },
    "agent_at_vwap": {
        "uz": "Narx VWAP ({vwap}) da.",
        "ru": "Цена на VWAP ({vwap}).",
        "en": "Price is at VWAP ({vwap}).",
    },
    "agent_vol_extreme": {
        "uz": "Volatillik juda yuqori (ATR {rank}-persentil) — yangi savdo ochilmaydi.",
        "ru": "Волатильность экстремальная (ATR {rank}-й перцентиль) — новые сделки не открываются.",
        "en": "Volatility is extreme (ATR {rank}th percentile) — no new trades.",
    },
    "agent_vol_ok": {
        "uz": "Volatillik me'yorida (ATR {rank}-persentil).",
        "ru": "Волатильность в норме (ATR {rank}-й перцентиль).",
        "en": "Volatility is normal (ATR {rank}th percentile).",
    },
    "premium_discount": {
        "uz": "Narx {zone} hududida.",
        "ru": "Цена в зоне {zone}.",
        "en": "Price is in the {zone} zone.",
    },
    "rp_headline": {
        "uz": "{symbol}: AI xulosasi — {stance} (ishonch {confidence}%).",
        "ru": "{symbol}: вывод ИИ — {stance} (уверенность {confidence}%).",
        "en": "{symbol}: AI verdict — {stance} (confidence {confidence}%).",
    },
    "rp_htf": {
        "uz": "Katta rasm: katta taymfreymda yo'nalish {bias}.",
        "ru": "Общая картина: на старшем таймфрейме направление {bias}.",
        "en": "Big picture: the higher timeframe is {bias}.",
    },
    "rp_regime": {
        "uz": "Joriy taymfreym: {regime}; trend kuchi {strength} (ADX {adx}).",
        "ru": "Текущий таймфрейм: {regime}; сила тренда {strength} (ADX {adx}).",
        "en": "Current timeframe: {regime}; trend strength {strength} (ADX {adx}).",
    },
    "rp_ema200": {
        "uz": "Narx EMA200 ({ema}) dan {pos} — uzoq muddatli fon shu tomonda.",
        "ru": "Цена {pos} EMA200 ({ema}) — долгосрочный фон на этой стороне.",
        "en": "Price is {pos} the EMA200 ({ema}) — the long-term backdrop leans that way.",
    },
    "rp_structure_up": {
        "uz": "Tuzilma: yuqoriroq cho'qqilar va tublar (HH/HL) — xaridorlar nazoratda.",
        "ru": "Структура: повышающиеся максимумы и минимумы (HH/HL) — контроль у покупателей.",
        "en": "Structure: higher highs and higher lows (HH/HL) — buyers in control.",
    },
    "rp_structure_down": {
        "uz": "Tuzilma: pastroq cho'qqilar va tublar (LH/LL) — sotuvchilar nazoratda.",
        "ru": "Структура: понижающиеся максимумы и минимумы (LH/LL) — контроль у продавцов.",
        "en": "Structure: lower highs and lower lows (LH/LL) — sellers in control.",
    },
    "rp_structure_range": {
        "uz": "Tuzilma: aniq yo'nalish yo'q, narx diapazonda.",
        "ru": "Структура: явного направления нет, цена в диапазоне.",
        "en": "Structure: no clear direction, price is ranging.",
    },
    "rp_break": {
        "uz": "Oxirgi tuzilma signali: {direction} {kind}, {level} darajasida.",
        "ru": "Последний сигнал структуры: {direction} {kind} на уровне {level}.",
        "en": "Last structure signal: {direction} {kind} at {level}.",
    },
    "rp_resistance": {
        "uz": "Yaqin qarshilik: {price} (~{atr} ATR yuqorida).",
        "ru": "Ближайшее сопротивление: {price} (~{atr} ATR выше).",
        "en": "Nearest resistance: {price} (~{atr} ATR above).",
    },
    "rp_support": {
        "uz": "Yaqin qo'llab-quvvatlash: {price} (~{atr} ATR pastda).",
        "ru": "Ближайшая поддержка: {price} (~{atr} ATR ниже).",
        "en": "Nearest support: {price} (~{atr} ATR below).",
    },
    "rp_no_levels": {
        "uz": "Yaqin atrofda kuchli darajalar topilmadi.",
        "ru": "Рядом нет сильных уровней.",
        "en": "No strong levels nearby.",
    },
    "rp_zone": {
        "uz": "Eng yaqin {direction} {type} zonasi: {bottom} – {top}.",
        "ru": "Ближайшая {direction} зона {type}: {bottom} – {top}.",
        "en": "Nearest {direction} {type} zone: {bottom} – {top}.",
    },
    "rp_rsi": {
        "uz": "RSI {rsi}: {state}.",
        "ru": "RSI {rsi}: {state}.",
        "en": "RSI {rsi}: {state}.",
    },
    "rp_macd": {
        "uz": "MACD gistogrammasi {direction} — momentum shu tomonda.",
        "ru": "Гистограмма MACD {direction} — импульс на этой стороне.",
        "en": "MACD histogram is {direction} — momentum leans that way.",
    },
    "rp_sweep_lows": {
        "uz": "Likvidlik: {level} ostidagi stoplar yig'ib olindi — pastdan qaytish ehtimoli.",
        "ru": "Ликвидность: стопы под {level} собраны — возможен разворот вверх.",
        "en": "Liquidity: stops below {level} were swept — a bounce becomes possible.",
    },
    "rp_sweep_highs": {
        "uz": "Likvidlik: {level} ustidagi stoplar yig'ib olindi — yuqoridan qaytish ehtimoli.",
        "ru": "Ликвидность: стопы над {level} собраны — возможен разворот вниз.",
        "en": "Liquidity: stops above {level} were swept — a rejection becomes possible.",
    },
    "rp_no_sweep": {
        "uz": "Yaqinda likvidlik yig'ilishi (stop-ov) bo'lmadi.",
        "ru": "Недавних сборов ликвидности (стопов) не было.",
        "en": "No recent liquidity sweep.",
    },
    "rp_bull_case": {
        "uz": "O'sish ssenariysi: {trigger} ustida yopilish → maqsad {target}. Bekor bo'ladi: {invalid} ostida.",
        "ru": "Бычий сценарий: закрытие выше {trigger} → цель {target}. Отмена: ниже {invalid}.",
        "en": "Bull case: a close above {trigger} → target {target}. Invalid below {invalid}.",
    },
    "rp_bear_case": {
        "uz": "Tushish ssenariysi: {trigger} ostida yopilish → maqsad {target}. Bekor bo'ladi: {invalid} ustida.",
        "ru": "Медвежий сценарий: закрытие ниже {trigger} → цель {target}. Отмена: выше {invalid}.",
        "en": "Bear case: a close below {trigger} → target {target}. Invalid above {invalid}.",
    },
    "rp_favoured_bull": {
        "uz": "Agentlar ko'proq o'sish ssenariysiga moyil.",
        "ru": "Агенты больше склоняются к бычьему сценарию.",
        "en": "The agents lean towards the bull case.",
    },
    "rp_favoured_bear": {
        "uz": "Agentlar ko'proq tushish ssenariysiga moyil.",
        "ru": "Агенты больше склоняются к медвежьему сценарию.",
        "en": "The agents lean towards the bear case.",
    },
    "rp_favoured_none": {
        "uz": "Agentlar hali biror ssenariyni tanlamadi — tasdiqni kutamiz.",
        "ru": "Агенты пока не выбрали сценарий — ждём подтверждения.",
        "en": "The agents have not picked a side yet — waiting for confirmation.",
    },
    "rp_plan": {
        "uz": "Reja: {side} — kirish {entry}, stop-loss {sl}, take-profit {tp}, foyda:risk 1:{rr}.",
        "ru": "План: {side} — вход {entry}, стоп-лосс {sl}, тейк-профит {tp}, прибыль:риск 1:{rr}.",
        "en": "Plan: {side} — entry {entry}, stop-loss {sl}, take-profit {tp}, reward:risk 1:{rr}.",
    },
    "rp_risk_first": {
        "uz": "Avval risk: stop-loss har doim qo'yiladi, bitimga risk kichik. Bu ehtimol, kafolat emas.",
        "ru": "Сначала риск: стоп-лосс всегда, риск на сделку небольшой. Это вероятность, а не гарантия.",
        "en": "Risk first: a stop-loss every time and a small risk per trade. This is a probability, not a guarantee.",
    },
    "rp_wait": {
        "uz": "Hozir sifatli setup yo'q. Professional treyder bunday paytda kutadi — shartlar mos kelmaguncha savdo yo'q.",
        "ru": "Качественного сетапа сейчас нет. Профессионал в такой момент ждёт — без совпадения условий сделки нет.",
        "en": "No quality setup right now. A professional waits here — no trade until the conditions line up.",
    },
    "rp_wait_volatile": {
        "uz": "Volatillik juda yuqori — kapitalni himoya qilish uchun kutamiz.",
        "ru": "Волатильность слишком высокая — ждём, чтобы защитить капитал.",
        "en": "Volatility is too high — waiting to protect the capital.",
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
    "double_top": {"uz": "Ikki cho'qqi", "ru": "Двойная вершина", "en": "Double top"},
    "double_bottom": {"uz": "Ikki tub", "ru": "Двойное дно", "en": "Double bottom"},
    "head_shoulders": {"uz": "Bosh va yelkalar", "ru": "Голова и плечи", "en": "Head and shoulders"},
    "inv_head_shoulders": {
        "uz": "Teskari bosh va yelkalar",
        "ru": "Перевёрнутая голова и плечи",
        "en": "Inverse head and shoulders",
    },
    "triangle": {"uz": "Uchburchak", "ru": "Треугольник", "en": "Triangle"},
    "bull_flag": {"uz": "O'suvchi bayroq", "ru": "Бычий флаг", "en": "Bull flag"},
    "bear_flag": {"uz": "Pasayuvchi bayroq", "ru": "Медвежий флаг", "en": "Bear flag"},
    "buy": {"uz": "sotib olish", "ru": "покупка", "en": "buy"},
    "sell": {"uz": "sotish", "ru": "продажа", "en": "sell"},
    "wait": {"uz": "kutish", "ru": "ожидание", "en": "wait"},
    "above": {"uz": "yuqorida", "ru": "выше", "en": "above"},
    "below": {"uz": "pastda", "ru": "ниже", "en": "below"},
    "strong": {"uz": "kuchli", "ru": "сильная", "en": "strong"},
    "moderate": {"uz": "o'rtacha", "ru": "умеренная", "en": "moderate"},
    "weak": {"uz": "zaif", "ru": "слабая", "en": "weak"},
    "overbought": {"uz": "haddan tashqari sotib olingan", "ru": "перекупленность", "en": "overbought"},
    "oversold": {"uz": "haddan tashqari sotilgan", "ru": "перепроданность", "en": "oversold"},
    "bos": {"uz": "BOS (tuzilma davomi)", "ru": "BOS (продолжение структуры)", "en": "BOS (continuation)"},
    "choch": {
        "uz": "CHoCH (xarakter o'zgarishi)",
        "ru": "CHoCH (смена характера)",
        "en": "CHoCH (change of character)",
    },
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
