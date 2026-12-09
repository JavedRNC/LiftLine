"use client";
import { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, useCallback, useEffect, useRef, useState } from "react";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-3xl font-black tracking-tight">{title}</h1>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

export function Card({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <section className={cx("mb-4 rounded-card bg-surface p-5 shadow-sm ring-1 ring-line", className)}>
      {title ? <h2 className="mb-3 text-lg font-bold">{title}</h2> : null}
      {children}
    </section>
  );
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  kind?: "primary" | "secondary" | "danger" | "ok";
  onClick?: () => unknown;
  small?: boolean;
};

export function Button({ kind = "primary", small, className, onClick, children, disabled, type = "button", ...rest }: BtnProps) {
  const [busy, setBusy] = useState(false);
  const styles = {
    primary: "bg-brand text-on-brand hover:bg-brand-dark",
    secondary: "bg-surface text-gray-800 ring-1 ring-gray-300 hover:bg-gray-50",
    danger: "bg-red-600 text-white hover:bg-red-700",
    ok: "bg-green-600 text-white hover:bg-green-700",
  }[kind];
  return (
    <button
      type={type}
      disabled={disabled || busy}
      onClick={
        onClick
          ? async () => {
              setBusy(true);
              try {
                await onClick();
              } finally {
                setBusy(false);
              }
            }
          : undefined
      }
      className={cx(
        "rounded-lg font-semibold transition disabled:opacity-50",
        small ? "px-3 py-1.5 text-sm" : "px-4 py-2",
        styles,
        className,
      )}
      {...rest}>
      {busy ? "…" : children}
    </button>
  );
}

export function Input({ label, className, type, ...props }: InputHTMLAttributes<HTMLInputElement> & { label?: string }) {
  const [show, setShow] = useState(false);
  const secret = type === "password";
  return (
    <label className={cx("block text-sm", className)}>
      {label ? <span className="mb-1 block font-semibold text-gray-600">{label}</span> : null}
      <span className="relative block">
        <input
          className={cx(
            "w-full rounded-lg border border-gray-300 bg-surface px-3 py-2 text-base outline-none focus:border-brand focus:ring-2 focus:ring-brand/20",
            secret && "pr-11",
          )}
          type={secret && show ? "text" : type}
          {...props}
        />
        {secret ? (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              setShow((v) => !v);
            }}
            aria-label={show ? "Hide password" : "Show password"}
            title={show ? "Hide password" : "Show password"}
            className="absolute inset-y-0 right-0 grid w-11 place-items-center text-gray-500 hover:text-brand">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
              <circle cx="12" cy="12" r="3" />
              {show ? <path d="M3 3l18 18" /> : null}
            </svg>
          </button>
        ) : null}
      </span>
    </label>
  );
}

export function Select({ label, children, className, ...props }: SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  return (
    <label className={cx("block text-sm", className)}>
      {label ? <span className="mb-1 block font-semibold text-gray-600">{label}</span> : null}
      <select className="w-full rounded-lg border border-gray-300 bg-surface px-3 py-2 text-base" {...props}>
        {children}
      </select>
    </label>
  );
}

const BADGE: Record<string, string> = {
  active: "bg-green-100 text-green-800",
  paid: "bg-green-100 text-green-800",
  booked: "bg-green-100 text-green-800",
  attended: "bg-green-100 text-green-800",
  sent: "bg-green-100 text-green-800",
  converted: "bg-green-100 text-green-800",
  present: "bg-green-100 text-green-800",
  pending_payment: "bg-amber-100 text-amber-800",
  queued: "bg-amber-100 text-amber-800",
  waitlist: "bg-amber-100 text-amber-800",
  trial: "bg-amber-100 text-amber-800",
  draft: "bg-amber-100 text-amber-800",
  half: "bg-amber-100 text-amber-800",
  frozen: "bg-blue-100 text-blue-800",
  new: "bg-blue-100 text-blue-800",
  leave: "bg-blue-100 text-blue-800",
  expired: "bg-red-100 text-red-800",
  failed: "bg-red-100 text-red-800",
  lost: "bg-red-100 text-red-800",
  absent: "bg-red-100 text-red-800",
  no_show: "bg-red-100 text-red-800",
};

export function Badge({ status, label }: { status: string; label?: string }) {
  return (
    <span className={cx("inline-block rounded-md px-2 py-0.5 text-xs font-bold", BADGE[status] ?? "bg-gray-100 text-gray-700")}>
      {label ?? status.replace("_", " ")}
    </span>
  );
}

export function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: "warn" }) {
  return (
    <div className="relative overflow-hidden rounded-card bg-surface p-5 pl-6 shadow-sm ring-1 ring-line">
      <span className={cx("absolute inset-y-0 left-0 w-1", tone === "warn" ? "bg-amber-600" : "bg-brand")} />
      <div className={cx("text-3xl font-black tracking-tight", tone === "warn" && "text-amber-600")}>{value}</div>
      <div className="mt-0.5 text-sm font-medium text-gray-500">{label}</div>
    </div>
  );
}

export function Table({ head, children, empty }: { head: string[]; children: ReactNode; empty?: boolean }) {
  return (
    <div className="overflow-x-auto rounded-card bg-surface shadow-sm ring-1 ring-line">
      <table className="w-full text-left text-sm">
        <thead className="bg-gray-50 text-gray-500">
          <tr>
            {head.map((h) => (
              <th key={h} className="px-4 py-3 font-semibold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">{children}</tbody>
      </table>
      {empty ? <p className="p-6 text-center text-gray-500">Nothing here yet</p> : null}
    </div>
  );
}

export function Td({ children, className }: { children: ReactNode; className?: string }) {
  return <td className={cx("px-4 py-3", className)}>{children}</td>;
}

export function Alert({ error, ok }: { error?: string | null; ok?: string | null }) {
  if (error) return <p className="my-3 rounded-lg bg-red-50 px-3 py-2 font-semibold text-red-700">{error}</p>;
  if (ok) return <p className="my-3 rounded-lg bg-green-50 px-3 py-2 font-semibold text-green-700">{ok}</p>;
  return null;
}

export function Loading() {
  return <p className="py-10 text-center text-gray-400">Loading…</p>;
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={onClose}>
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-card bg-surface p-6" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold">{title}</h2>
          <button onClick={onClose} className="text-2xl leading-none text-gray-400" aria-label="Close">
            ×
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Fetch on mount and whenever `deps` change. Returns {data, error, reload}. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fnRef = useRef(fn);
  useEffect(() => {
    fnRef.current = fn;
  });
  const key = JSON.stringify(deps);
  const reload = useCallback(async () => {
    try {
      const d = await fnRef.current();
      setData(d);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    }
  }, []);
  useEffect(() => {
    reload();
  }, [key, reload]);
  return { data, error, reload };
}

/** Run an action and capture a success / error message. */
export function useAction() {
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const run = useCallback(async (fn: () => Promise<unknown>, success = "Saved") => {
    setError(null);
    setOk(null);
    try {
      await fn();
      setOk(success);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
      return false;
    }
  }, []);
  return { error, ok, run, setError };
}
