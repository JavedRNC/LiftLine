"use client";
import { useRouter } from "next/navigation";
import { FormEvent, useState, useSyncExternalStore } from "react";

import { Alert, Button, Input } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { login, logout } = useAuth();
  const router = useRouter();
  // Remembered gym code (read after hydration so the prerendered HTML matches).
  const savedCode = useSyncExternalStore(
    () => () => {},
    () => localStorage.getItem("liftline.gym") ?? "",
    () => "",
  );
  const [typedCode, setGymCode] = useState<string | null>(null);
  const gymCode = typedCode ?? savedCode;
  const [loginId, setLoginId] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const me = await login(gymCode, loginId, password, remember);
      if (me.role === "member") {
        logout(); // don't leave a member session behind in the portal
        setError("Members use the LiftLine mobile app.");
        return;
      }
      router.replace(me.must_change_password ? "/change-password/" : me.role === "super_admin" ? "/admin/" : "/dashboard/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-card bg-surface p-8 shadow-sm ring-1 ring-line">
        <div>
          <div className="text-3xl font-black text-brand">LiftLine</div>
          <p className="text-gray-500">Gym admin portal</p>
        </div>
        <Input label="Gym code" value={gymCode} onChange={(e) => setGymCode(e.target.value)} placeholder="Leave empty for platform admin" autoCapitalize="none" />
        <Input label="Login ID" value={loginId} onChange={(e) => setLoginId(e.target.value)} required autoComplete="username" />
        <Input label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
        <details className="text-sm text-gray-500">
          <summary className="cursor-pointer font-semibold text-brand">Forgot password?</summary>
          <p className="mt-1">
            Ask your gym owner to reset it — you&apos;ll get a temporary password and choose a new one when you sign in. Gym owners: write to{" "}
            <a className="text-brand" href="mailto:javedansarirnc@gmail.com?subject=Reset%20my%20LiftLine%20owner%20password">LiftLine support</a>.
          </p>
        </details>
        <label className="flex items-center gap-2 text-sm text-gray-600">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Keep me signed in on this computer
        </label>
        <Alert error={error} />
        <Button type="submit" className="w-full" disabled={busy}>
          {busy ? "Signing in…" : "Log in"}
        </Button>
      </form>
    </main>
  );
}
