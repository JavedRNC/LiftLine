"use client";
import { useState } from "react";

export type ResetResult = { login_id: string; name: string; temp_password: string };

/** Shows a reset password once, with Copy and "Send on WhatsApp" (when we know a phone number). */
export function TempPasswordCard({ result, gymCode, phone, onClose }: { result: ResetResult; gymCode?: string; phone?: string | null; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const text =
    `Hi ${result.name.split(" ")[0]}, your LiftLine password has been reset.\n` +
    (gymCode ? `Gym code: ${gymCode}\n` : "") +
    `Login: ${result.login_id}\nTemporary password: ${result.temp_password}\n` +
    `You'll choose your own password when you sign in.`;
  const digits = (phone ?? (/^\+?\d{10,13}$/.test(result.login_id) ? result.login_id : "")).replace(/\D/g, "");
  const wa = digits ? `https://wa.me/${digits.length === 10 ? "91" + digits : digits}?text=${encodeURIComponent(text)}` : null;
  return (
    <div className="mb-4 rounded-card bg-green-50 p-4 ring-1 ring-green-700/30" role="status">
      <div className="mb-1 font-bold text-green-800">Password reset for {result.name}</div>
      <p className="text-sm text-gray-600">
        Login <b>{result.login_id}</b> · temporary password{" "}
        <b className="rounded bg-surface px-2 py-0.5 font-mono text-lg text-ink">{result.temp_password}</b>
      </p>
      <p className="mt-1 text-xs text-gray-500">Shown only once. They are signed out everywhere and must set a new password when they sign in.</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          className="rounded-lg bg-surface px-3 py-1.5 text-sm font-semibold ring-1 ring-gray-300 hover:bg-gray-50"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(text);
              setCopied(true);
            } catch {
              /* clipboard blocked: the password is on screen */
            }
          }}>
          {copied ? "Copied ✓" : "Copy message"}
        </button>
        {wa ? (
          <a className="rounded-lg bg-green-600 px-3 py-1.5 text-sm font-semibold text-white" href={wa} target="_blank" rel="noopener">
            Send on WhatsApp
          </a>
        ) : null}
        <button type="button" className="rounded-lg px-3 py-1.5 text-sm font-semibold text-gray-500 hover:text-ink" onClick={onClose}>
          Done
        </button>
      </div>
    </div>
  );
}
