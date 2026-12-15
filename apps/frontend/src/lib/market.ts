import type { TFunction } from "i18next";
import type { MarketInfo } from "./types";

export type Tone = "ok" | "warn" | "bad" | "idle";

/** Status of the price feed in one line: semantic colour + short text (ADR-011 colours). */
export function marketStatus(
  m: MarketInfo | undefined,
  t: TFunction,
): { tone: Tone; text: string } {
  if (!m) return { tone: "idle", text: "…" };
  if (m.simulated) return { tone: "idle", text: t("market.offline") };
  if (m.connected && m.fresh) {
    const ages = Object.values(m.age_sec ?? {}).filter(
      (x): x is number => typeof x === "number",
    );
    return {
      tone: "ok",
      text: t("market.live", {
        age: ages.length ? Math.round(Math.max(...ages)) : 0,
      }),
    };
  }
  if (m.connected) return { tone: "warn", text: t("market.stale") };
  return m.error
    ? { tone: "bad", text: t("market.failed") }
    : { tone: "warn", text: t("market.connecting") };
}

export const toneDot: Record<Tone, string> = {
  ok: "bg-bull",
  warn: "bg-amber-400",
  bad: "bg-bear",
  idle: "bg-[var(--muted)]",
};
