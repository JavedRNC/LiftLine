"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Loading } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function Home() {
  const { ready, me } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!ready) return;
    if (!me) router.replace("/login/");
    else if (me.must_change_password) router.replace("/change-password/");
    else router.replace(me.role === "super_admin" ? "/admin/" : "/dashboard/");
  }, [ready, me, router]);
  return <Loading />;
}
