import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Copy,
  KeyRound,
  LogOut,
  Palette,
  ScrollText,
  Server,
  Shield,
  ShieldCheck,
  ShieldOff,
  Smartphone,
  Trash2,
  UserCog,
  Users,
} from "lucide-react";
import QRCode from "qrcode";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";
import { LANGS } from "@/i18n";
import { get, logout, patch, post } from "@/lib/api";
import { resetDevice } from "@/lib/device/client";
import { cn, fmtDate, fmtTime } from "@/lib/format";
import { errorText } from "@/lib/hooks";
import {
  asset,
  isDeviceMode,
  isInsecure,
  isStandaloneUi,
  serverUrl,
} from "@/lib/server";
import { useAuth, usePrefs, useToasts } from "@/lib/store";
import type { AuditRow, Lang, Role, Tokens, User } from "@/lib/types";
import {
  Badge,
  Button,
  Field,
  Segmented,
  Skeleton,
  Toggle,
} from "@/ui/controls";
import { Card, CardHeader, PageTitle } from "@/ui/Card";
import { HoldButton } from "@/ui/HoldButton";
import { Sheet } from "@/ui/Sheet";
import { AccountCard } from "./AccountCard";
import { ExchangeKeysCard } from "./ExchangeKeysCard";
import { MarketCard } from "./MarketCard";

const toastErr = (e: unknown) =>
  useToasts.getState().push({ level: "error", title: errorText(e) });

function TwoFactor() {
  const { t } = useTranslation();
  const user = useAuth((s) => s.user);
  const [setup, setSetup] = useState<{
    secret: string;
    otpauth_uri: string;
  } | null>(null);
  const [qr, setQr] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [backup, setBackup] = useState<string[] | null>(null);
  const [disableOpen, setDisableOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (setup)
      void QRCode.toDataURL(setup.otpauth_uri, {
        margin: 1,
        width: 220,
        color: { dark: "#0b0c12", light: "#ffffff" },
      }).then(setQr);
  }, [setup]);

  const begin = async () => {
    setBusy(true);
    try {
      setSetup(
        await post<{ secret: string; otpauth_uri: string }>("/auth/2fa/setup"),
      );
    } catch (e) {
      toastErr(e);
    } finally {
      setBusy(false);
    }
  };
  const enable = async () => {
    setBusy(true);
    try {
      const r = await post<Tokens & { backup_codes: string[] }>(
        "/auth/2fa/enable",
        { code: code.trim() },
      );
      useAuth.getState().setSession(r);
      setBackup(r.backup_codes);
      setSetup(null);
      setCode("");
    } catch (e) {
      toastErr(e);
    } finally {
      setBusy(false);
    }
  };
  const disable = async () => {
    setBusy(true);
    try {
      await post("/auth/2fa/disable", { code: code.trim() });
      const me = await get<User>("/auth/me");
      useAuth.getState().setUser(me);
      setDisableOpen(false);
      setCode("");
    } catch (e) {
      toastErr(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="mb-3 flex items-center gap-2">
        {user?.totp_enabled ? (
          <ShieldCheck className="text-bull size-5" />
        ) : (
          <ShieldOff className="size-5 text-amber-400" />
        )}
        <span className="text-sm font-semibold">
          {user?.totp_enabled ? t("settings.twofaOn") : t("settings.twofaOff")}
        </span>
      </div>
      {user?.totp_enabled ? (
        <Button variant="subtle" onClick={() => setDisableOpen(true)}>
          {t("settings.disable2fa")}
        </Button>
      ) : !setup ? (
        <Button
          variant="primary"
          loading={busy}
          onClick={begin}
          icon={<Shield className="size-4" />}
        >
          {t("settings.enable2fa")}
        </Button>
      ) : (
        <div className="space-y-3">
          <p className="text-muted text-sm">{t("settings.scanQr")}</p>
          <div className="flex flex-wrap items-center gap-4">
            {qr ? (
              <img
                src={qr}
                alt="QR"
                className="size-44 rounded-2xl bg-white p-2"
              />
            ) : (
              <Skeleton className="size-44" />
            )}
            <div className="min-w-0 flex-1 space-y-2">
              <Field label={t("settings.secret")}>
                <div className="flex gap-2">
                  <code className="field truncate font-mono text-xs">
                    {setup.secret}
                  </code>
                  <Button
                    size="sm"
                    variant="subtle"
                    aria-label={t("app.copy")}
                    onClick={() =>
                      void navigator.clipboard?.writeText(setup.secret)
                    }
                  >
                    <Copy className="size-4" />
                  </Button>
                </div>
              </Field>
              <Field label={t("auth.totp")}>
                <input
                  className="field tabular text-center tracking-[0.3em]"
                  inputMode="numeric"
                  maxLength={6}
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </Field>
              <Button
                variant="primary"
                loading={busy}
                disabled={code.length !== 6}
                onClick={enable}
              >
                {t("app.confirm")}
              </Button>
            </div>
          </div>
        </div>
      )}
      <Sheet
        open={Boolean(backup)}
        onClose={() => setBackup(null)}
        title={t("settings.backupCodes")}
      >
        <div className="tabular grid grid-cols-2 gap-2 font-mono text-sm">
          {backup?.map((c) => (
            <div
              key={c}
              className="rounded-xl bg-[color-mix(in_oklab,var(--fg)_6%,transparent)] px-3 py-2 text-center"
            >
              {c}
            </div>
          ))}
        </div>
        <Button
          className="mt-4 w-full"
          icon={<Copy className="size-4" />}
          onClick={() =>
            void navigator.clipboard?.writeText((backup ?? []).join("\n"))
          }
        >
          {t("app.copy")}
        </Button>
      </Sheet>
      <Sheet
        open={disableOpen}
        onClose={() => setDisableOpen(false)}
        title={t("settings.disable2fa")}
      >
        <div className="space-y-3">
          <Field label={t("auth.totp")}>
            <input
              autoFocus
              className="field tabular text-center tracking-[0.3em]"
              inputMode="numeric"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value)}
            />
          </Field>
          <Button
            variant="danger"
            className="w-full"
            loading={busy}
            disabled={code.length !== 6}
            onClick={disable}
          >
            {t("settings.disable2fa")}
          </Button>
        </div>
      </Sheet>
    </div>
  );
}

function PasswordForm() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const user = useAuth((s) => s.user);
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    try {
      await post("/auth/password", {
        current_password: cur,
        new_password: next,
        totp_code: code || null,
      });
      useToasts.getState().push({ level: "success", title: t("app.saved") });
      await logout();
      nav("/login");
    } catch (e) {
      toastErr(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-3">
      <Field label={t("settings.currentPassword")}>
        <input
          className="field"
          type="password"
          autoComplete="current-password"
          value={cur}
          onChange={(e) => setCur(e.target.value)}
        />
      </Field>
      <Field label={t("settings.newPassword")} hint={t("auth.passwordRules")}>
        <input
          className="field"
          type="password"
          autoComplete="new-password"
          minLength={8}
          value={next}
          onChange={(e) => setNext(e.target.value)}
        />
      </Field>
      {user?.totp_enabled && (
        <Field label={t("auth.totp")}>
          <input
            className="field tabular"
            inputMode="numeric"
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </Field>
      )}
      <Button
        variant="subtle"
        loading={busy}
        disabled={!cur || next.length < 8}
        onClick={submit}
        icon={<KeyRound className="size-4" />}
      >
        {t("settings.changePassword")}
      </Button>
    </div>
  );
}

function Admin() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const me = useAuth((s) => s.user);
  const users = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => get<User[]>("/admin/users"),
  });
  const audit = useQuery({
    queryKey: ["admin-audit"],
    queryFn: () => get<AuditRow[]>("/admin/audit"),
  });
  const setRole = async (id: number, role: Role) => {
    try {
      await patch(`/admin/users/${id}`, { role });
      void qc.invalidateQueries({ queryKey: ["admin-users"] });
    } catch (e) {
      toastErr(e);
    }
  };
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader
          icon={<Users className="size-4" />}
          title={t("settings.users")}
        />
        {!users.data ? (
          <Skeleton className="h-32" />
        ) : (
          <ul className="divide-y divide-[var(--hairline)]">
            {users.data.map((u) => (
              <li key={u.id} className="flex items-center gap-3 py-2 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="truncate font-semibold">{u.email}</div>
                  <div className="text-muted text-xs">
                    {fmtDate(u.created_at)} {u.totp_enabled && "· 2FA"}
                  </div>
                </div>
                <select
                  className="field !w-auto !py-1.5 text-xs"
                  value={u.role}
                  disabled={u.id === me?.id}
                  onChange={(e) => setRole(u.id, e.target.value as Role)}
                  aria-label={t("settings.role")}
                >
                  <option value="admin">admin</option>
                  <option value="trader">trader</option>
                  <option value="viewer">viewer</option>
                </select>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Card>
        <CardHeader
          icon={<ScrollText className="size-4" />}
          title={t("settings.audit")}
        />
        {!audit.data ? (
          <Skeleton className="h-32" />
        ) : (
          <ul className="max-h-80 space-y-1.5 overflow-y-auto pr-1 text-xs">
            {audit.data.map((a) => (
              <li key={a.id} className="flex gap-2">
                <span className="text-muted tabular w-24 shrink-0">
                  {fmtTime(a.time, true)}
                </span>
                <Badge>{a.action.replace(/_/g, " ")}</Badge>
                <span className="text-muted truncate">
                  #{a.user_id ?? "—"} {a.ip ?? ""}{" "}
                  {a.details ? JSON.stringify(a.details) : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

/** Device mode: the robot runs inside the app, signed in automatically (no password, 2FA or logout here). */
function DeviceCard() {
  const { t } = useTranslation();
  const nav = useNavigate();
  return (
    <Card>
      <CardHeader
        icon={<Smartphone className="size-4" />}
        title={t("connect.server")}
      />
      <div className="flex items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-2 text-sm font-semibold">
          {t("device.here")}
        </span>
        <Button size="sm" onClick={() => nav("/connect")}>
          {t("connect.change")}
        </Button>
      </div>
      <p className="text-muted mt-2 text-sm">{t("device.settingsHint")}</p>
      <div className="border-hairline mt-4 border-t pt-4">
        <p className="text-muted mb-3 text-sm">{t("device.resetHint")}</p>
        <HoldButton
          onConfirm={async () => {
            useAuth.getState().clear();
            await resetDevice();
            window.location.replace(asset(""));
          }}
        >
          <Trash2 className="size-5" /> {t("device.resetHold")}
        </HoldButton>
      </div>
    </Card>
  );
}

export default function SettingsPage() {
  const { t, i18n } = useTranslation();
  const nav = useNavigate();
  const device = isDeviceMode();
  const user = useAuth((s) => s.user);
  const prefs = usePrefs();
  const rules = t("settings.rules", { returnObjects: true }) as string[];
  const { hash } = useLocation();
  useEffect(() => {
    if (hash)
      document
        .getElementById(hash.slice(1))
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [hash]);

  const setLang = async (l: Lang) => {
    await i18n.changeLanguage(l);
    try {
      useAuth
        .getState()
        .setUser(await patch<User>("/auth/me", { language: l }));
    } catch {
      /* offline is fine — local preference already applied */
    }
  };

  return (
    <div>
      <PageTitle title={t("settings.title")} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AccountCard />
        <MarketCard />
        {device && <ExchangeKeysCard />}
        <Card>
          <CardHeader
            icon={<UserCog className="size-4" />}
            title={t("settings.profile")}
          />
          <div className="mb-4 flex items-center gap-3">
            <div className="bg-accent/12 text-accent grid size-12 place-items-center rounded-xl text-lg font-semibold">
              {user?.email[0]?.toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="truncate font-semibold">{user?.email}</div>
              <div className="mt-0.5 flex gap-1.5">
                <Badge tone="accent">{user?.role}</Badge>
                {user?.totp_enabled && <Badge tone="bull">2FA</Badge>}
              </div>
            </div>
          </div>
          <Field label={t("settings.language")}>
            <Segmented<Lang>
              value={(i18n.language as Lang) ?? "uz"}
              onChange={setLang}
              className="w-full"
              options={LANGS.map((l) => ({ value: l.code, label: l.label }))}
            />
          </Field>
          <div
            className={cn(
              "border-hairline mt-4 flex flex-wrap gap-2 border-t pt-4",
              device && "hidden",
            )}
          >
            <Button
              variant="subtle"
              icon={<LogOut className="size-4" />}
              onClick={async () => {
                await logout();
                nav("/login");
              }}
            >
              {t("auth.logout")}
            </Button>
            <Button
              variant="ghost"
              onClick={async () => {
                try {
                  await post("/auth/logout-all");
                } catch (e) {
                  toastErr(e);
                }
                await logout();
                nav("/login");
              }}
            >
              {t("settings.logoutAll")}
            </Button>
          </div>
        </Card>

        <Card>
          <CardHeader
            icon={<Palette className="size-4" />}
            title={t("settings.appearance")}
          />
          <Field label={t("settings.theme")}>
            <Segmented
              value={prefs.theme}
              onChange={(v) => prefs.set({ theme: v })}
              className="w-full"
              options={[
                { value: "dark", label: t("settings.dark") },
                { value: "light", label: t("settings.light") },
              ]}
            />
          </Field>
          <div className="mt-3">
            <Toggle
              checked={prefs.sounds}
              onChange={(v) => prefs.set({ sounds: v })}
              label={t("settings.sounds")}
            />
          </div>
        </Card>

        {device && <DeviceCard />}

        {isStandaloneUi() && !device && (
          <Card>
            <CardHeader
              icon={<Server className="size-4" />}
              title={t("connect.server")}
            />
            <div className="flex items-center justify-between gap-3">
              <span className="min-w-0 truncate font-mono text-sm">
                {serverUrl()}
              </span>
              {isInsecure(serverUrl()) && <Badge tone="warn">http</Badge>}
              <Button size="sm" onClick={() => nav("/connect")}>
                {t("connect.change")}
              </Button>
            </div>
          </Card>
        )}

        {!device && (
          <>
            <Card>
              <CardHeader
                icon={<ShieldCheck className="size-4" />}
                title={t("settings.twofa")}
              />
              <TwoFactor />
            </Card>

            <Card>
              <CardHeader
                icon={<KeyRound className="size-4" />}
                title={t("settings.changePassword")}
              />
              <PasswordForm />
            </Card>
          </>
        )}

        <Card className="lg:col-span-2">
          <CardHeader
            icon={<Shield className="size-4" />}
            title={t("settings.about")}
            subtitle="CIBER TRADE v0.1.0"
          />
          <ul className="grid gap-2 text-sm sm:grid-cols-2">
            {rules.map((r, i) => (
              <li
                key={i}
                className="flex gap-2 rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3"
              >
                <ShieldCheck className="text-bull mt-0.5 size-4 shrink-0" />
                <span>{r}</span>
              </li>
            ))}
          </ul>
          <p className="text-muted mt-4 text-xs leading-relaxed">
            {t("app.disclaimer")}
          </p>
        </Card>
      </div>
      {user?.role === "admin" && (
        <div className="mt-6">
          <h2 className="mb-3 text-xl font-semibold">{t("settings.admin")}</h2>
          <Admin />
        </div>
      )}
    </div>
  );
}
