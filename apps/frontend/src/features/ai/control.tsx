/* The AI is the trader: it analyses on its own and trades only with the user's permission.
 * Modes map onto the engine's modes: off = analysis only, signals = asks before every trade,
 * auto = permission given, trades by itself inside the risk limits. */
import { Check, ChevronDown, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { post } from "@/lib/api";
import { cn, fmtMoney, fmtNum } from "@/lib/format";
import { errorText, useIsTrader } from "@/lib/hooks";
import { marketStatus, toneDot } from "@/lib/market";
import { useLive, useToasts } from "@/lib/store";
import type {
  BotMode,
  BotStatus,
  Decision,
  MarketInfo,
  TraderReport,
} from "@/lib/types";
import { Card } from "@/ui/Card";
import { Button, Collapse, Skeleton } from "@/ui/controls";
import { robotState, StatusDot } from "@/ui/Shell";
import { Sheet } from "@/ui/Sheet";
import { Checks } from "@/features/chart/OrderTicket";
import { AiOrb } from "./Orb";
import {
  AutonomySlider,
  DeckStatus,
  EmergencyStop,
  SafeModeBanner,
  useDeck,
} from "./deck";
import { AiSettings } from "./settings";

/** Changes the AI's mode; "auto" first asks the user for explicit permission. */
export function useAiMode() {
  const { t } = useTranslation();
  const bot = useLive((s) => s.bot);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);

  const apply = async (mode: BotMode) => {
    setBusy(true);
    try {
      const st = await post<BotStatus>("/bot/mode", { mode });
      useLive.getState().apply("bot", st);
    } catch (e) {
      useToasts.getState().push({ level: "error", title: errorText(e) });
    } finally {
      setBusy(false);
    }
  };
  const request = (mode: BotMode) =>
    mode === "auto" ? setAsking(true) : void apply(mode);

  const risk = bot ? fmtNum(bot.config.risk_per_trade_pct, 1) : "1";
  const points = t("aiCtl.consentPoints", {
    returnObjects: true,
    risk,
  }) as string[];
  const sheet = (
    <Sheet
      open={asking}
      onClose={() => setAsking(false)}
      title={t("aiCtl.consentTitle")}
      footer={
        <div className="flex gap-2">
          <Button className="flex-1" onClick={() => setAsking(false)}>
            {t("app.cancel")}
          </Button>
          <Button
            variant="primary"
            className="flex-1"
            icon={<ShieldCheck className="size-4" />}
            loading={busy}
            onClick={async () => {
              await apply("auto");
              setAsking(false);
            }}
          >
            {t("aiCtl.allow")}
          </Button>
        </div>
      }
    >
      <p className="text-muted mb-3 text-sm">{t("aiCtl.consentBody")}</p>
      <ul className="space-y-2">
        {points.map((p) => (
          <li key={p} className="flex items-start gap-2 text-sm">
            <Check className="text-bull mt-0.5 size-4 shrink-0" /> {p}
          </li>
        ))}
      </ul>
    </Sheet>
  );
  return { bot, busy, request, sheet };
}

/** One line: where prices come from and whether they are live (green), late (amber) or down (red). */
function MarketLine({ market }: { market: MarketInfo }) {
  const { t } = useTranslation();
  const st = marketStatus(market, t);
  return (
    <Link
      to="/settings#market"
      className="text-muted mt-1 flex items-center gap-1.5 text-[11px]"
    >
      <span
        className={cn("size-1.5 shrink-0 rounded-full", toneDot[st.tone])}
      />
      <span className="truncate">
        {market.simulated ? t("market.sim") : "Binance"} · {st.text}
      </span>
    </Link>
  );
}

/** The AI trader card: state, the three permission levels and the settings. */
export function AiControl() {
  const { t } = useTranslation();
  const isTrader = useIsTrader();
  const { bot, busy, request, sheet } = useAiMode();
  const [settings, setSettings] = useState(false);
  const deck = useDeck();
  if (!bot) return <Skeleton className="h-72 rounded-[22px]" />;
  const state = robotState(bot);
  const locked = !isTrader || busy || Boolean(bot.kill_switch);

  return (
    <Card className="border-grad">
      <div className="flex items-center gap-4">
        <AiOrb
          size={64}
          live={bot.mode === "auto" && bot.status === "running"}
          idle={bot.mode === "off"}
        />
        <div className="min-w-0 flex-1">
          <div className="text-muted text-xs font-medium">
            {t("aiCtl.title")}
          </div>
          <div className="mt-0.5 flex items-center gap-2">
            <StatusDot tone={state.tone} />
            <span className="truncate text-xl font-bold tracking-tight">
              {t(state.key)}
            </span>
          </div>
          <div className="text-muted mt-0.5 truncate text-xs">
            {t("home.robotLine", {
              agents: 15,
              risk: fmtNum(bot.config.risk_per_trade_pct, 1),
              n: bot.config.symbols.length,
            })}
          </div>
          {bot.market && <MarketLine market={bot.market} />}
        </div>
      </div>
      {bot.status === "warming_up" && (
        <p className="text-accent mt-3 text-xs">
          {t("bot.warmup", { s: bot.warmup_left })}
        </p>
      )}

      <div className="mt-4">
        <AutonomySlider mode={bot.mode} disabled={locked} onChange={request} />
      </div>
      <div className="border-hairline mt-4 border-t pt-4">
        <DeckStatus deck={deck} />
      </div>
      {deck?.safe_mode && (
        <div className="mt-3">
          <SafeModeBanner deck={deck} />
        </div>
      )}
      {!bot.demo && (
        <p className="text-bear mt-2 text-xs font-semibold">
          {t("bot.realLocked")}
        </p>
      )}

      <button
        onClick={() => setSettings((v) => !v)}
        className="text-muted mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl py-2 text-sm font-semibold hover:text-[var(--fg)]"
        aria-expanded={settings}
      >
        {t("aiCtl.settings")}
        <ChevronDown
          className={cn(
            "size-4 transition-transform",
            settings && "rotate-180",
          )}
        />
      </button>
      <Collapse open={settings}>
        <div className="pt-2">
          <AiSettings />
        </div>
      </Collapse>
      <div className="mt-2">
        <EmergencyStop />
      </div>
      {sheet}
    </Card>
  );
}

/** "Asks first" mode: one tap shows the risk check, a second tap opens the trade. */
export function ApproveTrade({
  symbol,
  plan,
}: {
  symbol: string;
  plan: NonNullable<TraderReport["plan"]>;
}) {
  const { t } = useTranslation();
  const isTrader = useIsTrader();
  const account = useLive((s) => s.account);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [busy, setBusy] = useState(false);
  const body = {
    symbol,
    side: plan.side,
    sl: String(plan.sl),
    tp: String(plan.tp),
  };
  const fail = (e: unknown) =>
    useToasts.getState().push({ level: "error", title: errorText(e) });

  const check = async () => {
    setBusy(true);
    try {
      setDecision(await post<Decision>("/bot/preview", body));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };
  const confirm = async () => {
    setBusy(true);
    try {
      await post("/bot/order", { ...body, confirm: true });
      useToasts.getState().push({ level: "success", title: t("aiCtl.opened") });
      setDecision(null);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Button
        variant="primary"
        className="mt-3 w-full"
        icon={<ShieldCheck className="size-4" />}
        disabled={!isTrader}
        loading={busy && !decision}
        onClick={check}
      >
        {t("aiCtl.approve")}
      </Button>
      <Sheet
        open={decision !== null}
        onClose={() => setDecision(null)}
        title={t("aiCtl.approveTitle", {
          symbol,
          side: t(`ai.stance.${plan.side}`),
        })}
        footer={
          <div className="flex gap-2">
            <Button className="flex-1" onClick={() => setDecision(null)}>
              {t("app.cancel")}
            </Button>
            <Button
              variant="primary"
              className="flex-1"
              disabled={!decision?.approved}
              loading={busy}
              onClick={confirm}
            >
              {t("aiCtl.openTrade")}
            </Button>
          </div>
        }
      >
        {decision && (
          <div className="space-y-3">
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="bg-sunken rounded-xl p-2">
                <div className="text-muted text-[10px]">
                  {t("aiCtl.volume")}
                </div>
                <div className="tabular text-sm font-semibold">
                  {decision.volume}
                </div>
              </div>
              <div className="bg-sunken rounded-xl p-2">
                <div className="text-muted text-[10px]">
                  {t("aiCtl.riskAmount")}
                </div>
                <div className="tabular text-bear text-sm font-semibold">
                  {fmtMoney(decision.risk_amount, account?.currency || "USD")}
                </div>
              </div>
              <div className="bg-sunken rounded-xl p-2">
                <div className="text-muted text-[10px]">{t("analysis.rr")}</div>
                <div className="tabular text-sm font-semibold">
                  1:{fmtNum(decision.rr, 1)}
                </div>
              </div>
            </div>
            <Checks d={decision} />
          </div>
        )}
      </Sheet>
    </>
  );
}
