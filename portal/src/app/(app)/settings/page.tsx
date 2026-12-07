"use client";
import { useState } from "react";

import { Alert, Button, Card, Input, Loading, PageTitle, useAction } from "@/components/ui";
import { api, API_URL } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { isThemeId, ThemeSwatches } from "@/lib/theme";
import type { GymSettings } from "@/lib/types";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TEMPLATE_KEYS: [string, string][] = [
  ["expiry_soon", "Expiring soon"],
  ["expired", "Expired"],
  ["dues", "Dues"],
  ["birthday", "Birthday"],
];

export default function SettingsPage() {
  const { gym, reloadGym } = useAuth();
  if (!gym) return <Loading />;
  return <SettingsForm key={gym.code + JSON.stringify(gym.settings)} gym={gym} onSaved={reloadGym} />;
}

function SettingsForm({ gym, onSaved }: { gym: GymSettings; onSaved: () => Promise<void> }) {
  const st = gym.settings as {
    activate_on_partial?: boolean;
    reminders_enabled?: boolean;
    birthday_wishes?: boolean;
    reminder_days_before?: number[];
    weekly_off?: number[];
    templates?: Record<string, string>;
    referral_reward_days?: number;
  };
  const [basic, setBasic] = useState({
    name: gym.name,
    phone: gym.phone ?? "",
    address: gym.address ?? "",
    gstin: gym.gstin ?? "",
    gst_rate: String(gym.gst_rate_bp / 100),
    upi_id: gym.upi_id ?? "",
  });
  const [rules, setRules] = useState({
    activate_on_partial: st.activate_on_partial ?? true,
    reminders_enabled: st.reminders_enabled ?? true,
    birthday_wishes: st.birthday_wishes ?? true,
    reminder_days_before: (st.reminder_days_before ?? [7, 3, 1, 0]).join(","),
    weekly_off: st.weekly_off ?? [],
    templates: st.templates ?? {},
    referral_reward_days: String(st.referral_reward_days ?? 7),
  });
  const [rzp, setRzp] = useState({ key_id: gym.razorpay_key_id ?? "", secret: "", webhook: "" });
  const act = useAction();

  const save = (body: object, msg = "Saved") =>
    act.run(async () => {
      await api.put("/gym", body);
      await onSaved();
    }, msg);

  return (
    <>
      <PageTitle title="Settings" />
      <Alert error={act.error} ok={act.ok} />
      <p className="mb-4 text-sm text-gray-500">
        Gym code <b>{gym.code}</b> · plan <b>{gym.saas_plan ?? "-"}</b> · timezone {gym.timezone}
      </p>

      <Card title="Look & feel">
        <p className="mb-3 text-sm text-gray-500">
          Default theme for everyone in your gym — the member app, trainers and this portal. Each person can still pick their own
          theme on their phone (Profile → Theme) or here in the sidebar.
        </p>
        <ThemeSwatches
          value={isThemeId(gym.branding?.theme) ? gym.branding.theme : "blaze"}
          onChange={(id) => save({ branding: { theme: id } }, "Gym theme saved")}
        />
      </Card>

      <Card title="Gym details & GST">
        <div className="grid gap-3 md:grid-cols-2">
          <Input label="Gym name" value={basic.name} onChange={(e) => setBasic({ ...basic, name: e.target.value })} />
          <Input label="Phone" value={basic.phone} onChange={(e) => setBasic({ ...basic, phone: e.target.value })} />
          <Input className="md:col-span-2" label="Address (shown on receipts)" value={basic.address} onChange={(e) => setBasic({ ...basic, address: e.target.value })} />
          <Input label="GSTIN (leave empty if not registered)" value={basic.gstin} onChange={(e) => setBasic({ ...basic, gstin: e.target.value.toUpperCase() })} />
          <Input label="GST rate %" inputMode="decimal" value={basic.gst_rate} onChange={(e) => setBasic({ ...basic, gst_rate: e.target.value })} />
          <Input
            className="md:col-span-2"
            label="UPI ID for direct payments (e.g. ironzone@okaxis) — no gateway, no fees"
            value={basic.upi_id}
            onChange={(e) => setBasic({ ...basic, upi_id: e.target.value.trim() })}
          />
        </div>
        <p className="mt-2 text-xs text-gray-500">
          With a UPI ID, members can pay from the app with Google Pay / PhonePe / Paytm and the desk can show a QR code.
          UPI payments made from the app wait for staff to confirm the money arrived (Payments → UPI to confirm).
        </p>
        <Button
          className="mt-3"
          onClick={() =>
            save({
              name: basic.name,
              phone: basic.phone || null,
              address: basic.address || null,
              gstin: basic.gstin || null,
              gst_rate_bp: Math.round(Number(basic.gst_rate) * 100),
              upi_id: basic.upi_id || null,
            })
          }>
          Save details
        </Button>
      </Card>

      <Card title="Rules & reminders">
        <div className="space-y-2 text-sm">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={rules.activate_on_partial} onChange={(e) => setRules({ ...rules, activate_on_partial: e.target.checked })} />
            Let members in after a part payment (otherwise only when fully paid)
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={rules.reminders_enabled} onChange={(e) => setRules({ ...rules, reminders_enabled: e.target.checked })} />
            Send renewal & dues reminders
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={rules.birthday_wishes} onChange={(e) => setRules({ ...rules, birthday_wishes: e.target.checked })} />
            Birthday wishes
          </label>
          <Input
            label="Referral reward — free days for the member who referred (0 = off)"
            inputMode="numeric"
            value={rules.referral_reward_days}
            onChange={(e) => setRules({ ...rules, referral_reward_days: e.target.value })}
          />
          <Input label="Remind this many days before expiry (comma separated)" value={rules.reminder_days_before} onChange={(e) => setRules({ ...rules, reminder_days_before: e.target.value })} />
          <div>
            <span className="mb-1 block font-semibold text-gray-600">Weekly off (for payroll)</span>
            <div className="flex flex-wrap gap-3">
              {DAYS.map((d, i) => (
                <label key={d} className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={rules.weekly_off.includes(i)}
                    onChange={(e) =>
                      setRules({ ...rules, weekly_off: e.target.checked ? [...rules.weekly_off, i] : rules.weekly_off.filter((x) => x !== i) })
                    }
                  />
                  {d}
                </label>
              ))}
            </div>
          </div>
          <p className="pt-2 font-semibold text-gray-600">
            Message templates — leave empty for the default. Placeholders: {"{name} {plan} {gym} {end} {link} {amount}"}
          </p>
          {TEMPLATE_KEYS.map(([k, label]) => (
            <label key={k} className="block">
              <span className="text-gray-600">{label}</span>
              <textarea
                className="mt-1 w-full rounded-lg border border-gray-300 p-2"
                rows={2}
                value={rules.templates[k] ?? ""}
                onChange={(e) => setRules({ ...rules, templates: { ...rules.templates, [k]: e.target.value } })}
              />
            </label>
          ))}
        </div>
        <Button
          className="mt-3"
          onClick={() => {
            const days = rules.reminder_days_before.split(",").map((x) => Number(x.trim())).filter((x) => Number.isInteger(x) && x >= 0 && x <= 60);
            const templates = Object.fromEntries(Object.entries(rules.templates).filter(([, v]) => v.trim()));
            return save({
              settings: {
                activate_on_partial: rules.activate_on_partial,
                reminders_enabled: rules.reminders_enabled,
                birthday_wishes: rules.birthday_wishes,
                reminder_days_before: days,
                weekly_off: rules.weekly_off,
                templates,
                referral_reward_days: Math.max(0, Math.min(90, Number(rules.referral_reward_days) || 0)),
              },
            });
          }}>
          Save rules
        </Button>
      </Card>

      <details className="mb-4 rounded-card bg-surface p-5 shadow-sm ring-1 ring-line" open={gym.razorpay_configured}>
        <summary className="cursor-pointer text-lg font-bold">
          Online payments (Razorpay) — optional{gym.razorpay_configured ? "" : ", not set up"}
        </summary>
        <p className="mb-3 mt-2 text-sm text-gray-600">
          Without it, members pay at the desk (cash / UPI / card) and reminders ask them to renew at the desk.
        </p>
        <p className="mb-3 text-sm text-gray-600">
          Status: <b>{gym.razorpay_configured ? "connected" : "not set up"}</b>
          {gym.razorpay_webhook_configured ? " · webhook secret saved" : ""}. Money goes straight to your own Razorpay account.
          Secrets are stored encrypted and never shown again.
        </p>
        <div className="grid gap-3 md:grid-cols-3">
          <Input label="Key ID" value={rzp.key_id} onChange={(e) => setRzp({ ...rzp, key_id: e.target.value })} />
          <Input label="Key secret" type="password" value={rzp.secret} onChange={(e) => setRzp({ ...rzp, secret: e.target.value })} placeholder={gym.razorpay_configured ? "•••••• (unchanged)" : ""} />
          <Input label="Webhook secret" type="password" value={rzp.webhook} onChange={(e) => setRzp({ ...rzp, webhook: e.target.value })} placeholder={gym.razorpay_webhook_configured ? "•••••• (unchanged)" : ""} />
        </div>
        <p className="mt-2 break-all text-xs text-gray-500">
          In Razorpay → Webhooks, add <code>{API_URL}/api/webhooks/razorpay/{gym.code}</code> for events payment.captured, payment.failed and order.paid.
        </p>
        <Button
          className="mt-3"
          disabled={!rzp.key_id}
          onClick={async () => {
            await save(
              {
                razorpay_key_id: rzp.key_id,
                ...(rzp.secret ? { razorpay_key_secret: rzp.secret } : {}),
                ...(rzp.webhook ? { razorpay_webhook_secret: rzp.webhook } : {}),
              },
              "Razorpay saved",
            );
            setRzp((r) => ({ ...r, secret: "", webhook: "" }));
          }}>
          Save Razorpay keys
        </Button>
      </details>
    </>
  );
}
