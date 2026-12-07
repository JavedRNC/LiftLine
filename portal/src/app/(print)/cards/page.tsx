"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";

import { IdCard } from "@/components/id-card";
import { Alert, Button, Loading, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Card } from "@/lib/types";

/** Print-ready member ID cards: A4 sheets of 10 cards (2 × 5), cut along the borders,
 *  or print one card at a time on a PVC card printer (CR80 size). */
export default function CardsPage() {
  return (
    <Suspense fallback={<Loading />}>
      <Cards />
    </Suspense>
  );
}

function Cards() {
  const { ready, me } = useAuth();
  const router = useRouter();
  const ids = (useSearchParams().get("ids") ?? "").split(",").filter(Boolean).map(Number);
  const key = ids.join(",");
  const { data, error } = useLoad(() => api.post<Card[]>("/cards", { member_ids: key ? key.split(",").map(Number) : [] }), [key]);
  useEffect(() => {
    if (ready && !me) router.replace("/login/");
  }, [ready, me, router]);

  return (
    <div className="min-h-screen bg-page p-6 text-ink" data-theme="paper">
      <style>{`
        @page { size: A4; margin: 10mm; }
        @media print { .no-print { display: none !important; } body { background: #fff; } }
        .sheet { display: grid; grid-template-columns: repeat(2, 85.6mm); gap: 4mm 6mm; }
        .id-card { break-inside: avoid; }
      `}</style>
      <div className="no-print mb-6 flex flex-wrap items-center gap-3">
        <Link href="/members/" className="text-brand">← Members</Link>
        <h1 className="text-2xl font-extrabold">Member ID cards</h1>
        <span className="text-gray-500">{data ? `${data.length} card(s)` : ""}</span>
        <Button onClick={() => window.print()} disabled={!data?.length}>Print / Save as PDF</Button>
        <p className="w-full text-sm text-gray-500">
          The QR on a printed card works until you press “Reissue card” on the member&apos;s page (use that if a card is lost).
          The app shows its own QR that changes every day.
        </p>
      </div>
      <Alert error={error} />
      {!data ? (
        error ? null : <Loading />
      ) : (
        <div className="sheet">
          {data.map((c) => (
            <IdCard key={c.member_id} card={c} />
          ))}
        </div>
      )}
    </div>
  );
}
