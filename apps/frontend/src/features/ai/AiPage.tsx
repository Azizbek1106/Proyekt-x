import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  BookOpenText,
  ChevronDown,
  ChartColumn,
  Crosshair,
  GitBranch,
  Gauge,
  Layers,
  Repeat,
  Rocket,
  Ruler,
  Scale,
  Shapes,
  ShieldAlert,
  Split,
  TrendingUp,
  Waves,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { get } from "@/lib/api";
import { cn, fmtPrice, fmtTime } from "@/lib/format";
import { useDigits, useLangText } from "@/lib/hooks";
import { useLive } from "@/lib/store";
import type {
  Analysis,
  Council,
  ScanRow,
  Stance,
  TraderReport,
  Vote,
} from "@/lib/types";
import { Card, CardHeader } from "@/ui/Card";
import { Badge, Button, Empty, Skeleton } from "@/ui/controls";
import { Ring } from "@/ui/Ring";
import { AiControl, ApproveTrade } from "./control";
import { AuditLog, LiveChart, StrategyCardButton, useDeck } from "./deck";
import { Backtest, Forecasts } from "./parts";

const ICONS: Record<string, LucideIcon> = {
  trend: TrendingUp,
  htf: Layers,
  structure: GitBranch,
  rsi: Gauge,
  macd: Activity,
  stochastic: Waves,
  divergence: Split,
  reversion: Repeat,
  breakout: Rocket,
  levels: Ruler,
  smc: Crosshair,
  patterns: Shapes,
  volume: ChartColumn,
  vwap: Scale,
  volatility: ShieldAlert,
};

const STANCE_TONE: Record<Stance, string> = {
  buy: "text-bull",
  sell: "text-bear",
  wait: "text-muted",
};
const STANCE_BAR: Record<Stance, string> = {
  buy: "bg-bull",
  sell: "bg-bear",
  wait: "bg-slate-500",
};

function StanceLabel({
  stance,
  veto,
  className,
}: {
  stance: Stance;
  veto?: boolean;
  className?: string;
}) {
  const { t } = useTranslation();
  if (veto)
    return (
      <span className={cn("text-amber-400", className)}>{t("ai.veto")}</span>
    );
  return (
    <span className={cn(STANCE_TONE[stance], className)}>
      {t(`ai.stance.${stance}`)}
    </span>
  );
}

function Decision({ a, council }: { a: Analysis; council: Council }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const bot = useLive((s) => s.bot);
  const digits = useDigits(a.symbol);
  const plan =
    a.report?.plan ?? a.signals.find((s) => s.council_agrees) ?? null;
  const sided = council.votes.filter((v) => v.stance !== "wait");
  const agreeing = sided.filter((v) => v.stance === council.stance).length;
  const simulated = bot?.market
    ? bot.market.simulated
    : bot?.broker === "paper";
  const ringColor =
    council.stance === "buy"
      ? "#10b981"
      : council.stance === "sell"
        ? "#ef4444"
        : "#8b93ff";

  return (
    <Card className="border-grad overflow-hidden">
      <div className="bg-grad-soft pointer-events-none absolute inset-0 opacity-60" />
      <div className="relative">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-muted text-xs font-medium">
              {t("ai.decision")} · {a.symbol}
            </div>
            <StanceLabel
              stance={council.stance}
              className="mt-1 block text-[28px] leading-tight font-bold tracking-tight"
            />
            <div className="text-muted mt-1 text-xs">
              {council.stance === "wait"
                ? t("ai.agentsVoted", {
                    n: sided.length,
                    total: council.votes.length,
                  })
                : t("ai.agreement", {
                    n: agreeing,
                    total: council.votes.length,
                  })}
            </div>
          </div>
          <Ring
            value={council.confidence}
            size={84}
            stroke={7}
            color={ringColor}
          >
            <div className="text-center">
              <div className="tabular text-lg font-bold">
                {council.confidence}%
              </div>
              <div className="text-muted text-[9px] tracking-wide uppercase">
                {t("analysis.confidence")}
              </div>
            </div>
          </Ring>
        </div>

        <div className="bg-sunken mt-4 rounded-2xl p-3.5">
          {council.vetoed ? (
            <p className="text-sm text-amber-400">{t("ai.vetoed")}</p>
          ) : plan ? (
            <>
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="text-sm font-semibold">{t("ai.plan")}</span>
                <Badge tone="accent">{plan.strategy.replace(/_/g, " ")}</Badge>
              </div>
              <div className="grid grid-cols-4 gap-2 text-center">
                {[
                  [t("analysis.entry"), fmtPrice(plan.entry, digits), ""],
                  [t("analysis.sl"), fmtPrice(plan.sl, digits), "text-bear"],
                  [t("analysis.tp"), fmtPrice(plan.tp, digits), "text-bull"],
                  [t("analysis.rr"), `1:${plan.rr.toFixed(1)}`, ""],
                ].map(([k, v, c]) => (
                  <div key={k} className="min-w-0">
                    <div className="text-muted truncate text-[10px]">{k}</div>
                    <div
                      className={cn(
                        "tabular truncate text-[13px] font-semibold",
                        c,
                      )}
                    >
                      {v}
                    </div>
                  </div>
                ))}
              </div>
              {a.report?.plan && (
                <div className="mt-2 flex justify-end">
                  <StrategyCardButton a={a} plan={a.report.plan} />
                </div>
              )}
              {bot?.mode === "signals" &&
                a.report?.plan &&
                !bot.kill_switch && (
                  <ApproveTrade symbol={a.symbol} plan={a.report.plan} />
                )}
              {bot?.mode === "auto" && (
                <p className="text-accent mt-3 text-xs font-medium">
                  {t("aiCtl.autoNote")}
                </p>
              )}
            </>
          ) : (
            <p className="text-muted text-sm">
              {council.stance === "wait"
                ? t("ai.noPlanWait")
                : t("ai.noPlanSide", {
                    side: t(`ai.stance.${council.stance}`),
                  })}
            </p>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px]">
          <span className="text-muted">
            {t("ai.source")}:{" "}
            {bot?.market && !bot.market.simulated
              ? "Binance"
              : (bot?.broker ?? "—")}{" "}
            · {a.timeframe} · {fmtTime(a.time)}
          </span>
          {bot?.market && !bot.market.simulated && (
            <Badge tone="bull" className="!text-[10px]">
              {t("market.real")}
            </Badge>
          )}
          {simulated && (
            <Badge tone="warn" className="!text-[10px]">
              {t("ai.simulated")}
            </Badge>
          )}
          <div className="flex-1" />
          <Button
            size="sm"
            variant="ghost"
            onClick={() => nav(`/chart/${a.symbol}`)}
          >
            {t("ai.openChart")} <ArrowRight className="size-3.5" />
          </Button>
        </div>
        {simulated && (
          <p className="text-muted mt-1 text-[11px]">{t("ai.simulatedHint")}</p>
        )}
      </div>
    </Card>
  );
}

function AgentTile({ v }: { v: Vote }) {
  const { t } = useTranslation();
  const lang = useLangText();
  const [open, setOpen] = useState(false);
  const Icon = ICONS[v.agent] ?? Activity;
  return (
    <button
      onClick={() => setOpen((o) => !o)}
      className="bg-sunken min-w-0 rounded-2xl border border-[var(--hairline)] p-3 text-left transition-colors hover:border-[var(--border)]"
    >
      <div className="flex items-center gap-2.5">
        <span className="bg-grad-soft text-accent grid size-8 shrink-0 place-items-center rounded-xl">
          <Icon className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px] font-semibold">
            {t(`ai.agents.${v.agent}`, { defaultValue: v.agent })}
          </div>
          <StanceLabel
            stance={v.stance}
            veto={v.veto}
            className="text-[11px] font-medium"
          />
        </div>
      </div>
      <div className="mt-2.5 h-1 overflow-hidden rounded-full bg-[color-mix(in_oklab,var(--fg)_8%,transparent)]">
        <div
          className={cn("h-full rounded-full", STANCE_BAR[v.stance])}
          style={{
            width: `${Math.max(v.stance === "wait" ? 0 : 8, v.strength * 100)}%`,
          }}
        />
      </div>
      <p
        className={cn(
          "text-muted mt-2 text-[11px] leading-snug",
          !open && "line-clamp-2",
        )}
      >
        {v.reason[lang]}
      </p>
    </button>
  );
}

const SECTION_ICON: Record<string, LucideIcon> = {
  bias: Layers,
  structure: GitBranch,
  levels: Ruler,
  momentum: Gauge,
  liquidity: Waves,
  scenarios: Split,
  plan: Crosshair,
};

function ReportCard({ r, symbol }: { r: TraderReport; symbol: string }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const lang = useLangText();
  return (
    <Card>
      <CardHeader
        icon={<BookOpenText />}
        title={t("ai.report")}
        subtitle={t("ai.reportHint")}
      />
      <p className="mb-4 text-[15px] leading-snug font-semibold">
        {r.headline[lang]?.[0]}
      </p>
      <ol className="relative space-y-4 border-l border-[var(--hairline)] pl-5">
        {r.sections.map((s) => {
          const Icon = SECTION_ICON[s.key] ?? Activity;
          return (
            <li key={s.key} className="relative">
              <span className="bg-grad absolute top-0 -left-[31px] grid size-5 place-items-center rounded-full text-white ring-4 ring-[var(--surface)]">
                <Icon className="size-3" />
              </span>
              <div className="text-accent text-[11px] font-bold tracking-wider uppercase">
                {t(`ai.section.${s.key}`, { defaultValue: s.key })}
              </div>
              <ul className="mt-1 space-y-1">
                {(s.lines[lang] ?? []).map((line) => (
                  <li
                    key={line}
                    className={cn(
                      "text-[13px] leading-snug",
                      s.key === "plan"
                        ? "font-medium"
                        : "text-[color-mix(in_oklab,var(--fg)_82%,transparent)]",
                    )}
                  >
                    {line}
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
      </ol>
      <Button className="mt-5 w-full" onClick={() => nav(`/chart/${symbol}`)}>
        {t("ai.openChart")} <ArrowRight className="size-4" />
      </Button>
    </Card>
  );
}

function AgentsCard({ council }: { council: Council | undefined }) {
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  const votes = council?.votes ?? [];
  const shown = all ? votes : votes.slice(0, 6);
  return (
    <Card>
      <CardHeader
        icon={<Layers />}
        title={t("ai.agentsTitle", { n: votes.length || 15 })}
        subtitle={t("ai.agentsHint")}
      />
      {council ? (
        <>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
            {shown.map((v) => (
              <AgentTile key={v.agent} v={v} />
            ))}
          </div>
          {votes.length > 6 && (
            <button
              onClick={() => setAll((x) => !x)}
              className="text-muted mx-auto mt-3 flex items-center gap-1 text-sm font-semibold hover:text-[var(--fg)]"
            >
              {all
                ? t("ai.fewerAgents")
                : t("ai.allAgents", { n: votes.length })}
              <ChevronDown
                className={cn(
                  "size-4 transition-transform",
                  all && "rotate-180",
                )}
              />
            </button>
          )}
        </>
      ) : (
        <Skeleton className="h-72" />
      )}
    </Card>
  );
}

function Markets({
  rows,
  symbol,
  onPick,
}: {
  rows: ScanRow[] | undefined;
  symbol: string;
  onPick: (s: string) => void;
}) {
  const { t } = useTranslation();
  const lang = useLangText();
  return (
    <Card>
      <CardHeader
        icon={<Layers />}
        title={t("ai.markets")}
        subtitle={t("ai.marketsHint")}
      />
      {!rows ? (
        <Skeleton className="h-40" />
      ) : rows.length === 0 ? (
        <Empty text={t("ai.marketsEmpty")} />
      ) : (
        <ul className="-mx-1 divide-y divide-[var(--hairline)]">
          {rows.map((r) => {
            const stance = r.council?.stance ?? "wait";
            return (
              <li key={r.symbol}>
                <button
                  onClick={() => onPick(r.symbol)}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-xl px-2 py-2.5 text-left transition-colors hover:bg-[color-mix(in_oklab,var(--fg)_5%,transparent)]",
                    r.symbol === symbol && "bg-grad-soft",
                  )}
                >
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold">
                      {r.symbol}
                    </span>
                    <span className="text-muted block truncate text-[11px]">
                      {r.regime_label?.[lang] ?? r.regime}
                    </span>
                  </span>
                  <span className="text-right">
                    <StanceLabel
                      stance={stance}
                      veto={r.council?.vetoed}
                      className="block text-sm font-semibold"
                    />
                    <span className="text-muted tabular block text-[11px]">
                      {r.council ? `${r.council.confidence}%` : "—"}
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

export default function AiPage() {
  const { t } = useTranslation();
  const bot = useLive((s) => s.bot);
  const [tab, setTab] = useState<"robot" | "mine" | "test">("robot");
  const scan = useQuery({
    queryKey: ["scan"],
    queryFn: () => get<ScanRow[]>("/analysis/scan"),
    refetchInterval: 20_000,
  });
  const symbols = useMemo(
    () => bot?.config.symbols ?? scan.data?.map((r) => r.symbol) ?? [],
    [bot?.config.symbols, scan.data],
  );
  const [symbol, setSymbol] = useState("");
  useEffect(() => {
    if (!symbol && symbols.length)
      setSymbol(scan.data?.[0]?.symbol ?? symbols[0]);
  }, [symbol, symbols, scan.data]);
  const q = useQuery({
    queryKey: ["analysis", symbol],
    queryFn: () => get<Analysis>(`/analysis/${symbol}`),
    enabled: Boolean(symbol),
    refetchInterval: 15_000,
  });
  const council = q.data?.council;
  const deck = useDeck();

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,380px)_1fr] lg:items-start">
      <div className="space-y-4 lg:sticky lg:top-20">
        <AiControl />
        <div className="hidden lg:block">
          <Markets rows={scan.data} symbol={symbol} onPick={setSymbol} />
        </div>
      </div>

      <div className="min-w-0 space-y-4">
        <div className="bg-sunken flex rounded-2xl p-1" role="tablist">
          {(["robot", "mine", "test"] as const).map((k) => (
            <button
              key={k}
              role="tab"
              aria-selected={tab === k}
              onClick={() => setTab(k)}
              className={cn(
                "flex-1 rounded-xl px-2 py-2 text-[13px] font-semibold transition-colors",
                tab === k
                  ? "bg-grad text-white shadow-[0_6px_18px_-8px_rgba(124,58,237,0.8)]"
                  : "text-muted hover:text-[var(--fg)]",
              )}
            >
              {t(`ai.tab.${k}`)}
            </button>
          ))}
        </div>

        {tab === "robot" && (
          <>
            <div className="no-scrollbar -mx-3 flex gap-2 overflow-x-auto px-3 sm:mx-0 sm:px-0">
              {symbols.map((s) => (
                <button
                  key={s}
                  onClick={() => setSymbol(s)}
                  className={cn(
                    "shrink-0 rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-colors",
                    s === symbol
                      ? "bg-grad text-white"
                      : "bg-sunken text-muted hover:text-[var(--fg)]",
                  )}
                >
                  {s}
                </button>
              ))}
            </div>
            {q.data && council ? (
              <Decision a={q.data} council={council} />
            ) : q.isError ? (
              <Card>
                <Empty text={t("chart.noData")} />
              </Card>
            ) : (
              <Skeleton className="h-64" />
            )}
            {symbol && <LiveChart symbol={symbol} analysis={q.data} />}
            {q.data?.report ? (
              <ReportCard r={q.data.report} symbol={q.data.symbol} />
            ) : (
              q.isLoading && <Skeleton className="h-96" />
            )}
            <AgentsCard council={council} />
            <AuditLog deck={deck} />
            <div className="lg:hidden">
              <Markets rows={scan.data} symbol={symbol} onPick={setSymbol} />
            </div>
          </>
        )}

        {tab === "mine" && (
          <div className="space-y-4">
            <p className="text-muted text-sm">{t("ai.mineHint")}</p>
            <Forecasts />
          </div>
        )}

        {tab === "test" && (
          <div className="space-y-4">
            <p className="text-muted text-sm">{t("ai.testHint")}</p>
            <Backtest />
          </div>
        )}

        <p className="text-muted text-center text-[11px]">
          {t("ai.disclaimer")}
        </p>
      </div>
    </div>
  );
}
