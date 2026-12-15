import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, FlaskConical, RadioTower } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { get, put } from "@/lib/api";
import { cn } from "@/lib/format";
import { errorText } from "@/lib/hooks";
import { marketStatus, toneDot } from "@/lib/market";
import type { MarketInfo } from "@/lib/types";
import { Card, CardHeader } from "@/ui/Card";
import { Button, Skeleton } from "@/ui/controls";

/** Where prices come from. On the phone the user picks it; on a server it is `MARKET_DATA` in `.env`. */
export function MarketCard() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["market-source"],
    queryFn: () => get<MarketInfo>("/bot/market"),
    refetchInterval: 5_000,
  });
  const [restart, setRestart] = useState(false);
  const m = useMutation({
    mutationFn: (source: "binance" | "sim") =>
      put<{ choice: string; restart: boolean }>("/bot/market", { source }),
    onSuccess: (r) => {
      setRestart(r.restart);
      void qc.invalidateQueries({ queryKey: ["market-source"] });
    },
  });
  const d = q.data;
  const choice = d?.choice ?? (d?.simulated ? "sim" : "binance");
  const st = marketStatus(d, t);

  const tile = (
    id: "binance" | "sim",
    icon: React.ReactNode,
    title: string,
    line: string,
  ) => (
    <button
      type="button"
      disabled={!d?.can_change || m.isPending}
      onClick={() => id !== choice && m.mutate(id)}
      className={cn(
        "rounded-2xl p-3 text-left ring-1 transition-colors",
        choice === id
          ? "bg-grad-soft ring-accent/40"
          : "bg-sunken ring-transparent",
        d?.can_change && choice !== id && "hover:ring-[var(--border)]",
      )}
    >
      {icon}
      <div className="mt-2 text-sm font-semibold">{title}</div>
      <div className="text-muted text-[11px] leading-snug">{line}</div>
    </button>
  );

  return (
    <Card id="market">
      <CardHeader
        icon={<Activity className="size-4" />}
        title={t("market.title")}
      />
      {!d ? (
        <Skeleton className="h-32" />
      ) : (
        <>
          <div className="flex items-center gap-2 text-sm">
            <span
              className={cn(
                "size-2 shrink-0 rounded-full",
                toneDot[st.tone],
                st.tone === "ok" && "animate-pulse",
              )}
            />
            <span className={cn(st.tone === "bad" && "text-bear")}>
              {st.text}
            </span>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2.5">
            {tile(
              "binance",
              <RadioTower className="text-accent size-5" />,
              t("market.binance"),
              t("market.binanceLine"),
            )}
            {tile(
              "sim",
              <FlaskConical className="text-muted size-5" />,
              t("market.sim"),
              t("market.simLine"),
            )}
          </div>
          {!d.simulated && (
            <p className="text-muted mt-2 text-[11px]">{t("market.pairs")}</p>
          )}
          {!d.can_change && (
            <p className="text-muted mt-2 text-[11px]">
              {t("market.serverNote")}
            </p>
          )}
          {m.error && (
            <p className="text-bear mt-2 text-xs">{errorText(m.error)}</p>
          )}
          {restart && (
            <div className="bg-sunken mt-3 flex items-center justify-between gap-3 rounded-2xl p-3">
              <p className="text-xs">{t("market.restart")}</p>
              <Button
                size="sm"
                variant="primary"
                onClick={() => window.location.reload()}
              >
                {t("market.restartNow")}
              </Button>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
