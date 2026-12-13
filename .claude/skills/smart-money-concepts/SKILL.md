---
name: smart-money-concepts
description: Detect Smart Money Concepts (SMC) — order blocks, fair value gaps, liquidity sweeps, break of structure, change of character. Use when analyzing institutional-style setups.
---

# Smart Money Concepts (SMC) Skill

## Concepts to implement
1. **Break of Structure (BOS)** — close beyond last swing high/low in trend direction.
2. **Change of Character (CHoCH)** — first opposite BOS after trend exhaustion.
3. **Order Block (OB)** — last opposite candle before an impulsive move that breaks structure.
4. **Fair Value Gap (FVG)** — 3-candle imbalance where candle[1].high < candle[3].low (bullish) or vice versa.
5. **Liquidity Sweep** — wick beyond a prior swing that closes back inside.
6. **Premium / Discount** — 0.5 retracement of last leg = equilibrium.

## Rules
- Swing points are confirmed only N candles AFTER they form — never mark them earlier (lookahead).
- Always require BOS/CHoCH before marking an OB valid.
- FVG must be unmitigated (price has not closed back through it).
- Every zone has: `type, top, bottom, time, strength (1–3), status (fresh/tested/mitigated)`.
- A trade needs: sweep → CHoCH → OB/FVG retest → confirmation candle.

## Output
`List[Zone]` with exact prices (no approximation). Draw on chart with annotation
in selected language: "Order Block (bullish) — 3 retests — strength 2/3".

## Tests
`tests/fixtures/smc/` — 10 hand-labeled charts. Must detect zones within ±0.1%.
