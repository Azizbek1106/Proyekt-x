---
name: orkestratsiya
description: Orchestrated workflow for CIBER TRADE — the Opus main session plans and reviews, the `qidiruvchi` subagent (Haiku) searches, the `ijrochi` subagent (Sonnet) or a domain agent implements, then the orchestrator verifies with `make check` and commits. Use this whenever a task touches more than one or two files, needs codebase exploration first, is a ROADMAP task ("keyingi vazifani qil", "N-vazifani bajar"), or the user says "orkestratsiya", "subagentlar bilan qil", "qidiruvchi/ijrochi bilan", "rejalab bajar" — even if they don't name the skill. Skip it only for trivial one-file edits or pure questions.
---

# Orkestratsiya

You are the **orchestrator** (the main Opus session). Your value is judgement: planning, deciding,
reviewing, verifying and talking to the user in Uzbek. Delegate legwork — searching and mechanical
implementation — to cheaper, faster subagents so your context stays clean for decisions.

| Role | Agent | Model | Can edit? |
|---|---|---|---|
| Orchestrator | main session | Opus | yes (trivial edits, docs, ROADMAP, commits) |
| Searcher | `qidiruvchi` | Haiku | no — read-only |
| Executor | `ijrochi` | Sonnet | yes — no commits, no new deps |
| Domain owners | `risk-officer`, `quant-analyst`, `broker-integrator`, `ui-designer`, `security-auditor` | per agent | their area only |

## 1. Understand
- Restate the goal to yourself in one sentence. For a ROADMAP task, read its line in
  `docs/ciber-trade/ROADMAP.md` (and `DECISIONS.md` if it references an ADR).
- If the task needs a **business-logic or safety decision** (risk limits, trailing-stop order,
  real-money behaviour, anything in the NON-NEGOTIABLE rules), stop and ask the user. Never delegate
  that decision and never guess.

## 2. Search — `qidiruvchi`
Send one agent per independent question, **in parallel in a single message**. Good questions are
narrow and answerable with `file:line` evidence:

> "Where is the daily-loss limit enforced and which tests cover it? Return file:line + 3-sentence summary."

Bad: "look at the backend". If you already know the exact file, just read it yourself — a subagent for
a single lookup costs more than it saves.

## 3. Plan
Write a short plan (in your head or a TaskCreate list): each step = files to touch, intended behaviour,
how to verify (exact test file / command). Split steps so that **steps touching the same files are
sequential** and unrelated steps can run in parallel. Pick the owner for each step:
- `app/risk/`, `app/execution/` → `risk-officer`
- `app/analysis/` → `quant-analyst`
- `app/brokers/` → `broker-integrator`
- `apps/frontend/` UI work → `ui-designer` (or `ijrochi` for small mechanical changes)
- everything else well-specified → `ijrochi`
- 1 file, a few lines → do it yourself

## 4. Execute — `ijrochi` / domain agent
Each prompt must stand alone (the agent has none of your context). Include:
1. **Goal** — one sentence, why it matters.
2. **Files** — exact paths it may change.
3. **Behaviour** — what should be true afterwards; edge cases.
4. **Verify** — the exact command(s), e.g. `cd apps/backend && .venv/bin/pytest -q tests/test_guardian.py`.
5. **Limits** — no commits, no new dependencies, no skipped tests, keep DEMO defaults.

## 5. Review and verify (yourself)
Subagent reports are claims, not proof. Always:
- `git diff` — read every change; check it matches the plan and the safety rules (SL on every order,
  risk ≤ 2 %, no secrets, no martingale, DEMO default).
- Run `make check` (ruff, mypy, pytest ×2, tsc, vitest, build, roadmap check). If it fails, either fix
  a trivial issue yourself or send `ijrochi` a focused follow-up with the failing output.

## 6. Close
- ROADMAP task: update its status (✅ only with code + a test or verified run) and the log table,
  run `python3 docs/ciber-trade/roadmap.py`, then `make check` again if it changed.
- Commit small and semantic on the session branch; push and open/update the PR per session rules.
- Report to the user in Uzbek: what changed, what was verified, what is still open or needs them.
