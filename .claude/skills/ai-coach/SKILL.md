---
name: ai-coach
description: Analyze the user's trade journal and produce a coaching report in their language. Identifies patterns in their wins/losses and suggests improvements based on their own data.
---

# AI Coach Skill

## Input
Last N closed trades + user's manual forecasts + notes.

## Analysis
1. **Behavioral patterns** — e.g., "You lose 70% of trades opened in the first
   5 min of a session." "You close winners at 1R but hold losers to 3R."
2. **Best setups** — which strategy/tag/session has highest expectancy.
3. **Worst setups** — which combos destroy equity. Suggest disabling.
4. **Manual forecast accuracy** — % of user's manual calls that matched reality.
5. **Rule adherence** — did they follow their own SL/TP or override?

## Output format (per language)
- `summary` — 3 bullet takeaways.
- `wins` — what's working, keep doing.
- `losses` — what's hurting, stop doing.
- `action` — ONE concrete change for next week.

## Ethical rules
- Never promise recovery. Never suggest martingale to "recover".
- Never recommend increasing risk to chase losses.
- With fewer than 30 trades, say the sample is too small for firm conclusions.
- Always include: "Past performance ≠ future results."
