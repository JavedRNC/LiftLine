"use client";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Alert, Button, Input } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function ChangePasswordPage() {
  const { changePassword, logout, me } = useAuth();
  const router = useRouter();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (next.length < 8) return setError("Use at least 8 characters");
    if (next !== again) return setError("Passwords do not match");
    try {
      await changePassword(current, next);
      router.replace(me?.role === "super_admin" ? "/admin/" : "/dashboard/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password");
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-8 shadow-sm ring-1 ring-black/5">
        <h1 className="text-xl font-bold">Set a new password</h1>
        <p className="text-sm text-gray-500">Choose your own password before continuing.</p>
        <Input label="Current / temporary password" type="password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
        <Input label="New password" type="password" value={next} onChange={(e) => setNext(e.target.value)} required autoComplete="new-password" />
        <Input label="New password again" type="password" value={again} onChange={(e) => setAgain(e.target.value)} required autoComplete="new-password" />
        <Alert error={error} />
        <Button type="submit" className="w-full">Save</Button>
        <Button kind="secondary" className="w-full" onClick={logout}>Log out</Button>
      </form>
    </main>
  );
}
